"""
server.py — Backend hệ thống giám sát GPS LoRa
================================================
Đọc dữ liệu từ Gateway ESP32 qua Serial USB,
lưu log CSV, và phục vụ giao diện bản đồ offline.

Định dạng gói tin từ Gateway (Serial output):
  Gateway in ra nhiều dòng debug, backend lọc dòng chứa:
    "│ GPS  : <lat>, <lng>"   → tọa độ hợp lệ
    "│ Speed: <speed> km/h  |  Vệ tinh: <sats>"
    "│ GPS  : Chưa lock vệ tinh"  → GPS chưa lock

  Ngoài ra, backend cũng có thể nhận gói raw từ Node nếu
  Gateway được sửa để forward: "ID,valid,lat,lng,speed,sats"

Cài đặt:
  pip install flask pyserial

Chạy:
  python server.py --port COM3        (Windows)
  python server.py --port /dev/ttyUSB0  (Linux/Mac)
  python server.py --demo             (chạy demo không cần phần cứng)
"""

import argparse
import csv
import json
import os
import re
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import serial
from flask import Flask, jsonify, render_template_string, send_from_directory

# ─── Cấu hình ────────────────────────────────────────────────────────────────
BAUD_RATE    = 115200
MAX_EVENTS   = 200   # Số event tối đa lưu trong RAM
LOG_FILE     = Path(__file__).parent / "log.csv"
TILES_DIR    = Path(__file__).parent / "tiles"
STATIC_DIR   = Path(__file__).parent / "static"

# ─── State ────────────────────────────────────────────────────────────────────
events       = []          # list các event dict
events_lock  = threading.Lock()
serial_thread = None

app = Flask(__name__, static_folder=str(STATIC_DIR))

# ─── CSV Log ──────────────────────────────────────────────────────────────────
def init_log():
    if not LOG_FILE.exists():
        with open(LOG_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "packet_id", "valid", "latitude",
                             "longitude", "speed_kmh", "satellites", "rssi", "snr"])


def write_log(event: dict):
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            event["timestamp"],
            event.get("packet_id", ""),
            event.get("valid", 1),
            event["lat"],
            event["lng"],
            event.get("speed", 0),
            event.get("sats", 0),
            event.get("rssi", ""),
            event.get("snr", ""),
        ])


def push_event(event: dict):
    """Thêm event vào RAM và ghi CSV."""
    with events_lock:
        events.append(event)
        if len(events) > MAX_EVENTS:
            events.pop(0)
    write_log(event)
    ts = event["timestamp"]
    lat, lng = event["lat"], event["lng"]
    print(f"  ✔ Event lưu: [{ts}]  lat={lat}  lng={lng}  valid={event.get('valid',1)}")


# ─── Parser Serial ────────────────────────────────────────────────────────────
# Gateway in nhiều dòng mỗi gói. Chúng ta dùng state machine nhỏ.
class GatewayParser:
    """
    Phân tích output debug của Gateway.
    Gói hợp lệ gồm nhiều dòng bắt đầu bằng "┌───":
        ┌─── Gói #<ID> ───
        │ RSSI : <rssi> dBm  |  SNR: <snr> dB
        │ GPS  : <lat>, <lng>
        │ Speed: <speed> km/h  |  Vệ tinh: <sats>
        │ Maps : ...
        │ Link : ...
        └───
    Hoặc dòng GPS lock thất bại:
        │ GPS  : Chưa lock vệ tinh (sats=<n>)
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.in_packet = False
        self.current   = {}

    def feed(self, line: str) -> dict | None:
        """Trả về event dict khi parse xong 1 gói, ngược lại trả None."""
        line = line.strip()

        # Bắt đầu gói mới
        m = re.match(r"┌─+\s*Gói #(\d+)", line)
        if m:
            self.reset()
            self.in_packet = True
            self.current["packet_id"] = int(m.group(1))
            self.current["valid"]     = 0
            return None

        if not self.in_packet:
            # Thử parse raw payload "ID,valid,lat,lng,speed,sats" (fallback)
            m2 = re.match(r"^(\d+),(0|1),([-\d.]+),([-\d.]+),([\d.]+),(\d+)$", line)
            if m2:
                pid, valid, lat, lng, spd, sats = m2.groups()
                return self._make_event(
                    packet_id=int(pid), valid=int(valid),
                    lat=float(lat), lng=float(lng),
                    speed=float(spd), sats=int(sats),
                )
            return None

        # RSSI / SNR
        m = re.search(r"RSSI\s*:\s*([-\d]+)\s*dBm.*SNR:\s*([-\d.]+)", line)
        if m:
            self.current["rssi"] = int(m.group(1))
            self.current["snr"]  = float(m.group(2))
            return None

        # GPS hợp lệ
        m = re.match(r"│\s*GPS\s*:\s*([-\d.]+),\s*([-\d.]+)", line)
        if m:
            self.current["lat"]   = float(m.group(1))
            self.current["lng"]   = float(m.group(2))
            self.current["valid"] = 1
            return None

        # GPS chưa lock
        m = re.match(r"│\s*GPS\s*:\s*Chưa lock", line)
        if m:
            self.current["valid"] = 0
            m2 = re.search(r"sats=(\d+)", line)
            if m2:
                self.current["sats"] = int(m2.group(1))
            return None

        # Speed / Satellites
        m = re.search(r"Speed:\s*([\d.]+)\s*km/h.*Vệ tinh:\s*(\d+)", line)
        if m:
            self.current["speed"] = float(m.group(1))
            self.current["sats"]  = int(m.group(2))
            return None

        # Kết thúc gói
        if line.startswith("└"):
            c = self.current.copy()
            self.reset()
            # Chỉ tạo event nếu có tọa độ
            if "lat" in c and "lng" in c:
                return self._make_event(
                    packet_id=c.get("packet_id", 0),
                    valid=c.get("valid", 1),
                    lat=c["lat"], lng=c["lng"],
                    speed=c.get("speed", 0),
                    sats=c.get("sats", 0),
                    rssi=c.get("rssi"),
                    snr=c.get("snr"),
                )
            elif c.get("valid") == 0:
                # GPS chưa lock — vẫn ghi log (lat/lng = 0)
                return self._make_event(
                    packet_id=c.get("packet_id", 0),
                    valid=0, lat=0.0, lng=0.0,
                    speed=0, sats=c.get("sats", 0),
                    rssi=c.get("rssi"), snr=c.get("snr"),
                )
        return None

    @staticmethod
    def _make_event(packet_id, valid, lat, lng, speed, sats,
                    rssi=None, snr=None) -> dict:
        return {
            "timestamp":  datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "packet_id":  packet_id,
            "valid":      valid,
            "lat":        lat,
            "lng":        lng,
            "speed":      speed,
            "sats":       sats,
            "rssi":       rssi,
            "snr":        snr,
        }


# ─── Thread đọc Serial ────────────────────────────────────────────────────────
def serial_reader(port: str):
    parser = GatewayParser()
    print(f"\n[Serial] Đang kết nối {port} @ {BAUD_RATE} baud...")
    while True:
        try:
            with serial.Serial(port, BAUD_RATE, timeout=2) as ser:
                print(f"[Serial] Kết nối thành công ✓  ({port})")
                while True:
                    try:
                        raw = ser.readline()
                        line = raw.decode("utf-8", errors="replace").rstrip()
                        if line:
                            event = parser.feed(line)
                            if event:
                                push_event(event)
                    except serial.SerialException as e:
                        print(f"[Serial] Lỗi đọc: {e}")
                        break
        except serial.SerialException as e:
            print(f"[Serial] Không thể mở cổng {port}: {e}")
            print("[Serial] Thử lại sau 5 giây...")
            time.sleep(5)


# ─── Demo mode (không cần phần cứng) ─────────────────────────────────────────
def demo_reader():
    """Tạo dữ liệu giả để test giao diện."""
    import math, random
    print("\n[Demo] Chạy chế độ demo — không cần phần cứng.")
    print("[Demo] Dữ liệu GPS giả sẽ xuất hiện mỗi 3 giây.")
    # Tọa độ mặc định: Hà Nội
    base_lat, base_lng = 21.0285, 105.8542
    packet_id = 0
    angle = 0.0
    while True:
        packet_id += 1
        angle += 0.05
        lat = base_lat + 0.005 * math.sin(angle)
        lng = base_lng + 0.005 * math.cos(angle)
        spd = random.uniform(0, 30)
        sats = random.randint(4, 12)
        rssi = random.randint(-110, -60)
        snr  = round(random.uniform(-5, 10), 1)
        event = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "packet_id": packet_id,
            "valid":     1,
            "lat":       round(lat, 6),
            "lng":       round(lng, 6),
            "speed":     round(spd, 2),
            "sats":      sats,
            "rssi":      rssi,
            "snr":       snr,
        }
        push_event(event)
        time.sleep(3)


# ─── Flask Routes ─────────────────────────────────────────────────────────────
@app.route("/")
def index():
    map_file = STATIC_DIR / "map.html"
    with open(map_file, encoding="utf-8") as f:
        return f.read()


@app.route("/events")
def get_events():
    with events_lock:
        data = list(events)
    return jsonify(data)


@app.route("/tiles/<int:z>/<int:x>/<int:y>.png")
def serve_tile(z, x, y):
    tile_path = TILES_DIR / str(z) / str(x)
    filename  = f"{y}.png"
    if (tile_path / filename).exists():
        return send_from_directory(str(tile_path), filename)
    # Trả tile trống nếu không tìm thấy
    return app.response_class(status=204)


@app.route("/static/<path:filename>")
def serve_static(filename):
    return send_from_directory(str(STATIC_DIR), filename)


@app.route("/log")
def download_log():
    if LOG_FILE.exists():
        return send_from_directory(str(LOG_FILE.parent), LOG_FILE.name,
                                   mimetype="text/csv",
                                   as_attachment=True)
    return jsonify({"error": "Log file không tồn tại"}), 404


@app.route("/stats")
def stats():
    with events_lock:
        total  = len(events)
        valid  = sum(1 for e in events if e.get("valid"))
        locked = sum(1 for e in events if not e.get("valid"))
    return jsonify({"total": total, "gps_valid": valid, "gps_no_lock": locked})


# ─── Entry Point ──────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Backend giám sát GPS LoRa — Flask + Serial")
    parser.add_argument("--port",  "-p", default=None,
                        help="Cổng Serial của Gateway (vd: COM3 hoặc /dev/ttyUSB0)")
    parser.add_argument("--host",        default="0.0.0.0",
                        help="Host Flask lắng nghe (mặc định: 0.0.0.0)")
    parser.add_argument("--web-port",    default=5000, type=int,
                        help="Port web server (mặc định: 5000)")
    parser.add_argument("--demo",        action="store_true",
                        help="Chạy chế độ demo (không cần phần cứng)")
    args = parser.parse_args()

    # Khởi tạo log
    init_log()

    # Khởi thread đọc dữ liệu
    if args.demo:
        t = threading.Thread(target=demo_reader, daemon=True)
    elif args.port:
        t = threading.Thread(target=serial_reader, args=(args.port,), daemon=True)
    else:
        print("[!] Chưa chỉ định cổng Serial.")
        print("    Dùng --port COM3  hoặc  --demo để chạy không có phần cứng.")
        print("    Ví dụ: python server.py --port COM3")
        print("           python server.py --demo")
        sys.exit(1)

    t.start()

    print(f"\n{'='*50}")
    print(f"  🗺  GPS LoRa Backend đang chạy")
    print(f"  🌐  Mở trình duyệt: http://localhost:{args.web_port}")
    print(f"  📄  Log CSV: {LOG_FILE}")
    print(f"{'='*50}\n")

    app.run(host=args.host, port=args.web_port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
