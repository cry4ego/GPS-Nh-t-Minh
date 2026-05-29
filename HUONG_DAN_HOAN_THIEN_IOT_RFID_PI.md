# Hệ thống giám sát GPS LoRa - Backend & Bản đồ Offline

## 1. Tổng quan hệ thống
Hệ thống gồm:
- **Node phát (ESP32 + GPS + LoRa):** gửi tọa độ định kỳ và cảnh báo nguy hiểm qua sóng LoRa.
- **Node thu (ESP32 + LoRa + Laptop):** nhận dữ liệu LoRa, chuyển tiếp qua Serial cho laptop.
- **Backend trên laptop:** đọc Serial, lưu log, cung cấp web server hiển thị bản đồ offline.

Toàn bộ hoạt động **không cần Internet**.

## 2. Yêu cầu chức năng Backend

### 2.1. Nhận dữ liệu từ Gateway
- Kết nối với ESP32 gateway qua **cổng Serial USB** (baud 115200).
- Nhận các gói tin dạng văn bản: `<LEVEL>,<lat>,<lng>,<alt>`
  - `LEVEL = 0`: log định kỳ (bình thường)
  - `LEVEL = 2`: cảnh báo nguy hiểm (nút nhấn)
- Dữ liệu đến theo thời gian thực.

### 2.2. Ghi log lịch sử
- Mỗi gói tin được ghi ngay vào file **`log.csv`** với các cột: `timestamp, level, latitude, longitude, altitude`.
- File CSV cho phép xem lại hành trình, phân tích sau này.
- Có thể mở rộng sang SQLite nếu cần truy vấn phức tạp.

### 2.3. Hiển thị bản đồ ngoại tuyến (offline)
- Backend phục vụ giao diện web qua Flask.
- Bản đồ sử dụng thư viện **Leaflet** (đã tải về local, không dùng CDN).
- Nền bản đồ là các **tile raster (PNG)** được tải trước bằng Mobile Atlas Creator cho khu vực demo.
- Cấu trúc thư mục tile: `tiles/{z}/{x}/{y}.png`

#### Marker và màu sắc:
| Mức | Màu sắc | Ý nghĩa |
|-----|---------|---------|
| 0   | Xanh dương (#3388ff) | Log hành trình thường |
| 2   | Đỏ (#ff0000) | Cảnh báo nguy hiểm |

- Marker có popup hiển thị: thời gian, tọa độ, độ cao, mức cảnh báo.
- Các điểm log thường được nối với nhau bằng **polyline** để tạo thành đường đi.

### 2.4. Cập nhật thời gian thực
- Giao diện web gọi API `/events` mỗi 3-5 giây để lấy dữ liệu mới.
- Sử dụng AJAX polling (có thể nâng cấp lên WebSocket sau).
- Chỉ hiển thị các sự kiện mới mà không cần tải lại trang.

## 3. Thành phần Backend chi tiết

### 3.1. Python Script
- Đọc Serial bằng thư viện `pyserial`.
- Phân tích gói tin, tạo object `event`.
- Ghi vào `log.csv`, đồng thời lưu trong RAM (list) để phục vụ API.
- Chạy trong luồng riêng (thread) cùng Flask.

### 3.2. Flask Web Server
- **Route `/`**: trả về file `map.html` (giao diện bản đồ).
- **Route `/events`**: trả về JSON danh sách các event mới nhất (tối đa 100-200 bản ghi).
- Phục vụ thư mục `tiles/` và thư viện Leaflet như static files.

### 3.3. Giao diện HTML/JS (map.html)
- Sử dụng Leaflet API để khởi tạo bản đồ.
- Tile layer trỏ tới `tiles/{z}/{x}/{y}.png`.
- Hàm `fetchEvents()` gọi API, vẽ marker và polyline.
- Tự động gọi lại bằng `setInterval()`.

## 4. Cấu trúc thư mục dự kiến
project/
├── server.py # Backend chính (Python + Flask)
├── log.csv # File log (tự động tạo)
├── static/
│ ├── leaflet.js # Thư viện Leaflet (tải về)
│ ├── leaflet.css
│ └── map.html # Giao diện bản đồ
└── tiles/ # Tile bản đồ offline
└── ...

text

## 5. Luồng dữ liệu tổng thể
1. Node phát gửi `"2,21.012345,105.812345,15.0"` qua LoRa.
2. Gateway thu nhận, in ra Serial.
3. Python đọc Serial → phân tích → ghi `log.csv` + lưu vào `events[]`.
4. Trình duyệt gọi `/events` → nhận JSON → cập nhật marker đỏ trên bản đồ.
5. Bản đồ hiển thị vị trí cảnh báo, popup chi tiết, đường đi lịch sử.

## 6. Yêu cầu phi chức năng
- **Hoạt động hoàn toàn offline** (không phụ thuộc Internet).
- **Chi phí thấp**: dùng laptop thông thường, không cần server cloud.
- **Dễ triển khai**: chỉ cần Python 3 và vài thư viện (`pyserial`, `flask`).
- **Khả năng mở rộng**: có thể thêm nhiều node phát, đổi sang database SQLite, thêm WebSocket.