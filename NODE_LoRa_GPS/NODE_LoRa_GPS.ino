#include <SPI.h>
#include <LoRa.h>
#include <TinyGPS++.h>
#include <HardwareSerial.h>

#define SCK       18
#define MISO      19
#define MOSI      23

#define LORA_CS   5
#define LORA_RST  14
#define LORA_DIO0 2


#define GPS_RX    16
#define GPS_BAUD  115200

#define SEND_INTERVAL_MS 5000

TinyGPSPlus gps;
HardwareSerial gpsSerial(2);

unsigned long lastSendTime = 0;
uint32_t packetCount = 0;

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== NODE LoRa + GPS NEO-M8U ===");

  // Khởi GPS — chỉ cần RX pin, TX pin đặt -1 (không dùng)
  gpsSerial.begin(GPS_BAUD, SERIAL_8N1, GPS_RX, -1);
  Serial.println("[GPS] Khởi tạo 115200 baud... OK");
  Serial.println("[GPS] Đang chờ lock vệ tinh (để gần cửa sổ/ngoài trời)");

  // Khởi LoRa
  SPI.begin(SCK, MISO, MOSI, LORA_CS);
  LoRa.setPins(LORA_CS, LORA_RST, LORA_DIO0);

  if (!LoRa.begin(433E6)) {
    Serial.println("[LoRa] KHỞI TẠO THẤT BẠI! Kiểm tra dây nối.");
    while (1);
  }

  // *** Thông số PHẢI giống hệt Gateway ***
  LoRa.setSpreadingFactor(9);
  LoRa.setSignalBandwidth(125E3);
  LoRa.setCodingRate4(7);
  LoRa.setSyncWord(0xF3);
  LoRa.enableCrc();

  Serial.println("[LoRa] Sẵn sàng phát");
  Serial.println("================================");
}

// ─────────────────────────────────────────────────
void loop() {
  // Đọc GPS liên tục
  while (gpsSerial.available()) {
    gps.encode(gpsSerial.read());
  }

  // Gửi LoRa định kỳ
  if (millis() - lastSendTime >= SEND_INTERVAL_MS) {
    lastSendTime = millis();
    sendPacket();
  }
}

// ─────────────────────────────────────────────────
void sendPacket() {
  packetCount++;

  bool  valid = gps.location.isValid() && gps.location.age() < 3000;
  float lat   = valid ? gps.location.lat()  : 0.0;
  float lng   = valid ? gps.location.lng()  : 0.0;
  float speed = (valid && gps.speed.isValid()) ? gps.speed.kmph() : 0.0;
  int   sats  = gps.satellites.isValid() ? (int)gps.satellites.value() : 0;

  // Định dạng: "ID,valid,lat,lng,speed,sats"
  String payload = String(packetCount)   + ","
                 + String(valid ? 1 : 0) + ","
                 + String(lat, 6)        + ","
                 + String(lng, 6)        + ","
                 + String(speed, 2)      + ","
                 + String(sats);

  LoRa.beginPacket();
  LoRa.print(payload);
  LoRa.endPacket();

  // Log
  Serial.print("[TX #" + String(packetCount) + "] ");
  if (valid) {
    Serial.println("GPS OK | " + String(lat, 6) + ", " + String(lng, 6)
                   + " | " + String(speed, 1) + " km/h"
                   + " | Sats: " + String(sats));
  } else {
    Serial.println("Chưa lock vệ tinh (sats=" + String(sats) + ") — vẫn gửi gói");
  }
}
