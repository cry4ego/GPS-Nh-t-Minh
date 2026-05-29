# GPS LoRa Backend — Hướng dẫn cài đặt & chạy

## Cấu trúc thư mục

```
lora_gps_backend/
├── server.py           # Backend chính (Flask + Serial reader)
├── requirements.txt    # Thư viện Python cần cài
├── log.csv             # File log (tự tạo khi chạy)
├── static/
│   ├── map.html        # Giao diện bản đồ
│   ├── leaflet.js      # ← Tải về và đặt vào đây
│   └── leaflet.css     # ← Tải về và đặt vào đây
└── tiles/              # Tile bản đồ offline (tuỳ chọn)
    └── {z}/{x}/{y}.png
```

---

## 1. Cài đặt thư viện

```bash
pip install -r requirements.txt
```

---

## 2. Tải Leaflet về local (để chạy offline hoàn toàn)

Tải 2 file từ https://leafletjs.com/download.html và đặt vào thư mục `static/`:

- `leaflet.js`
- `leaflet.css`

Nếu không tải về, backend sẽ tự động dùng CDN (cần Internet khi mở trình duyệt lần đầu).

---

## 3. Chuẩn bị tile bản đồ offline (tuỳ chọn)

Dùng **Mobile Atlas Creator (MOBAC)** hoặc **TileMill** để tải tile:
- Chọn nguồn: OpenStreetMap
- Chọn khu vực muốn dùng
- Xuất ra định dạng thư mục `{z}/{x}/{y}.png`
- Đặt vào thư mục `tiles/`

Nếu không có tile offline, bản đồ sẽ dùng OpenStreetMap online.

---

## 4. Chạy server

### Chế độ thực tế (với Gateway ESP32):

**Windows:**
```bash
python server.py --port COM3
```

**Linux / Mac:**
```bash
python server.py --port /dev/ttyUSB0
```

Kiểm tra tên cổng Serial:
- Windows: Mở Device Manager → Ports (COM & LPT)
- Linux: `ls /dev/ttyUSB*` hoặc `ls /dev/ttyACM*`

### Chế độ demo (không cần phần cứng):
```bash
python server.py --demo
```

---

## 5. Xem bản đồ

Mở trình duyệt: **http://localhost:5000**

---

## 6. API Endpoints

| Endpoint        | Mô tả                                      |
|-----------------|--------------------------------------------|
| `GET /`         | Giao diện bản đồ                           |
| `GET /events`   | JSON danh sách tất cả event (tối đa 200)   |
| `GET /stats`    | JSON thống kê nhanh                        |
| `GET /log`      | Tải file log.csv                           |
| `GET /tiles/z/x/y.png` | Phục vụ tile bản đồ offline         |

---

## 7. Định dạng dữ liệu

### Serial output từ Gateway (được parse tự động):
```
┌─── Gói #42 ───────────────────
│ RSSI : -85 dBm  |  SNR: 6.5 dB
│ GPS  : 21.028500, 105.854200
│ Speed: 12.3 km/h  |  Vệ tinh: 8
│ Maps : https://maps.google.com/?q=21.028500,105.854200
│ Link : Tốt
└───────────────────────────────────
```

### JSON event (trả về từ `/events`):
```json
{
  "timestamp": "2025-01-15 14:30:00",
  "packet_id": 42,
  "valid": 1,
  "lat": 21.028500,
  "lng": 105.854200,
  "speed": 12.3,
  "sats": 8,
  "rssi": -85,
  "snr": 6.5
}
```

---

## 8. Tùy chỉnh

Mở `server.py` và sửa các hằng số ở đầu file:
```python
BAUD_RATE  = 115200   # Tốc độ Serial (phải khớp Gateway)
MAX_EVENTS = 200      # Số event lưu trong RAM
```

---

## 9. Lỗi thường gặp

| Lỗi | Giải pháp |
|-----|-----------|
| `serial.SerialException: could not open port` | Kiểm tra tên cổng, đảm bảo ESP32 được cắm và driver đã cài |
| Bản đồ trắng | Chưa có tile offline và không có Internet; hoặc Leaflet chưa tải về |
| Không thấy dữ liệu | Kiểm tra Gateway có đang hoạt động, baud rate có khớp |
| `ModuleNotFoundError` | Chạy `pip install -r requirements.txt` |
