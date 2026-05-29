#  Hệ thống Giám sát GPS LoRa

Hệ thống theo dõi vị trí thời gian thực sử dụng ESP32 + LoRa + GPS, hiển thị trên bản đồ qua trình duyệt web. Hoạt động hoàn toàn không cần Internet (nếu có tile offline).

---

##  Kiến trúc hệ thống
[Node ESP32 + GPS NEO-M8U]
│  LoRa 433MHz (SF9, BW125, CR4/7)
▼
[Gateway ESP32 + LoRa]
│  USB Serial (115200 baud)
▼
[Laptop — Python Backend]
│  Flask Web Server
▼
[Trình duyệt — Bản đồ Leaflet]

---

## Cấu trúc thư mục
lora_gps_backend/
├── server.py              # Backend chính (Flask + Serial reader)
├── requirements.txt       # Thư viện Python cần cài
├── log.csv                # File log tự động tạo khi chạy
├── static/
│   ├── map.html           # Giao diện bản đồ
│   ├── leaflet.js         # ← Tải về đặt vào đây (offline)
│   └── leaflet.css        # ← Tải về đặt vào đây (offline)
└── tiles/                 # Tile bản đồ offline (tuỳ chọn)
└── {z}/{x}/{y}.png

---

## ⚙️ Yêu cầu phần mềm

- Python 3.8 trở lên
- Thư viện: `flask`, `pyserial`
- Trình duyệt: Chrome, Firefox, Edge (bất kỳ)

---

## 🚀 Hướng dẫn cài đặt & chạy

### Bước 1 — Cài thư viện Python

```bash
pip install flask pyserial
```

### Bước 2 — Nạp firmware lên phần cứng

Dùng **Arduino IDE** nạp:
- `NODE_LoRa_GPS.ino` → ESP32 Node (gắn GPS NEO-M8U)
- `GATEWAY_LoRa.ino` → ESP32 Gateway (cắm USB vào laptop)

>  Cả Node và Gateway phải dùng **cùng thông số LoRa**: SF9, BW 125kHz, CR 4/7, SyncWord 0xF3

### Bước 3 — Xác định cổng COM của Gateway

- **Windows**: Mở `Device Manager` → `Ports (COM & LPT)` → tìm cổng của ESP32 (ví dụ: `COM11`)
- **Linux/Mac**: Chạy `ls /dev/ttyUSB*` hoặc `ls /dev/ttyACM*`

>  **Đóng Serial Monitor của Arduino IDE trước khi chạy Python** — hai chương trình không thể dùng cùng một cổng COM.

### Bước 4 — Chạy backend

**Windows (thay COM11 bằng cổng của bạn):**
```bash
python server.py --port COM11
```

**Linux / Mac:**
```bash
python server.py --port /dev/ttyUSB0
```

**Chế độ demo (không cần phần cứng, để test giao diện):**
```bash
python server.py --demo
```

### Bước 5 — Mở bản đồ

Mở trình duyệt và truy cập:
http://localhost:5000

---

## 🗺️ Hướng dẫn sử dụng giao diện

### Thanh sidebar trái

| Khu vực | Chức năng |
|---------|-----------|
| **Tổng gói** | Tổng số gói LoRa đã nhận |
| **GPS lock** | Số gói có tọa độ hợp lệ |
| **Mất tín hiệu** | Số gói GPS chưa lock vệ tinh |
| **Vệ tinh TB** | Số vệ tinh trung bình |
| **Gói mới nhất** | Chi tiết gói vừa nhận: tọa độ, tốc độ, RSSI, SNR |
| **Lịch sử** | Danh sách tất cả gói, nhấn để zoom tới vị trí đó |

### Nút điều khiển

| Nút | Chức năng |
|-----|-----------|
| 📍 **Theo dõi** | Bản đồ tự động pan theo vị trí mới nhất |
| 〰 **Đường đi** | Hiện/ẩn đường nối các điểm GPS |
| 🗑 **Xóa** | Xóa tất cả điểm trên bản đồ (không xóa log.csv) |

### Marker trên bản đồ

| Màu | Ý nghĩa |
|-----|---------|
| 🔵 Xanh (nhỏ) | Điểm GPS hợp lệ — lịch sử |
| 🔵 Xanh (lớn, có chấm trắng) | Điểm mới nhất |
| 🔴 Đỏ | GPS chưa lock vệ tinh |

Nhấn vào bất kỳ marker để xem popup chi tiết: thời gian, tọa độ, tốc độ, RSSI, SNR, số vệ tinh.

### Overlay góc phải bản đồ

Hiển thị thời gian thực: RSSI (dBm), SNR (dB), tốc độ di chuyển (km/h) của gói mới nhất.

---

## Dữ liệu & Log

### File log.csv

Mỗi gói nhận được ghi tự động vào `log.csv`:
timestamp,packet_id,valid,latitude,longitude,speed_kmh,satellites,rssi,snr
2025-01-15 14:30:00,42,1,21.028500,105.854200,12.3,8,-85,6.5

Tải file log tại: `http://localhost:5000/log`

### Định dạng gói tin từ Gateway

Backend tự động parse output Serial của Gateway:
┌─── Gói #42 ───────────────────
│ RSSI : -85 dBm  |  SNR: 6.5 dB
│ GPS  : 21.028500, 105.854200
│ Speed: 12.3 km/h  |  Vệ tinh: 8
│ Link : Tốt
└───────────────────────────────────

---

## 🔌 API Endpoints

| Endpoint | Mô tả |
|----------|-------|
| `GET /` | Giao diện bản đồ |
| `GET /events` | JSON danh sách event (tối đa 200 bản ghi) |
| `GET /stats` | JSON thống kê nhanh |
| `GET /log` | Tải file log.csv |
| `GET /tiles/{z}/{x}/{y}.png` | Phục vụ tile bản đồ offline |

---

## Cấu hình bản đồ

Mặc định dùng **Google Maps tile** (tiếng Việt, tên địa danh Việt Nam):
```javascript
"https://mt1.google.com/vt/lyrs=m&x={x}&y={y}&z={z}&hl=vi"
```

### Dùng tile offline (không cần Internet)

1. Tải tile bằng **Mobile Atlas Creator (MOBAC)**
2. Chọn nguồn OpenStreetMap, chọn khu vực, xuất định dạng thư mục
3. Đặt vào thư mục `tiles/` theo cấu trúc `tiles/{z}/{x}/{y}.png`

---

##  Xử lý lỗi thường gặp

| Lỗi | Nguyên nhân | Giải pháp |
|-----|------------|-----------|
| `PermissionError: Access is denied` | Arduino IDE đang chiếm cổng COM | Đóng Serial Monitor của Arduino IDE rồi chạy lại |
| `could not open port 'COMx'` | Sai cổng hoặc ESP32 chưa cắm | Kiểm tra lại Device Manager |
| Bản đồ trắng / không hiện | Không có Internet và chưa có tile offline | Kiểm tra kết nối mạng hoặc chuẩn bị tile offline |
| Không thấy dữ liệu trên bản đồ | Gateway chưa nhận được gói LoRa | Kiểm tra Node có đang phát, khoảng cách, anten |
| `ModuleNotFoundError` | Chưa cài thư viện | Chạy `pip install flask pyserial` |
| GPS mãi không lock | Node đặt trong nhà | Đưa Node ra gần cửa sổ hoặc ngoài trời |

---

##  Thông số LoRa (bắt buộc khớp giữa Node và Gateway)

| Thông số | Giá trị |
|----------|---------|
| Tần số | 433 MHz |
| Spreading Factor | SF9 |
| Bandwidth | 125 kHz |
| Coding Rate | 4/7 |
| Sync Word | 0xF3 |
| CRC | Bật |
| Baud Serial | 115200 |
