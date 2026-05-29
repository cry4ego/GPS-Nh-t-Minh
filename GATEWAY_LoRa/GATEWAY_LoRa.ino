#include <SPI.h>
#include <LoRa.h>

// ── Chân SPI (cố định, không đổi) ─────────────────
#define SCK       18
#define MISO      19
#define MOSI      23

// ── Chân LoRa ─────────────────────────────────────
#define LORA_CS   5
#define LORA_RST  14
#define LORA_DIO0 2

// ── Còi báo ───────────────────────────────────────
#define BUZZER_PIN 32

// ── Quản lý còi không blocking ────────────────────
bool          buzzerActive = false;
unsigned long buzzerStart  = 0;
const unsigned long BUZZER_MS = 500;

// ─────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== GATEWAY LoRa ===");


  SPI.begin(SCK, MISO, MOSI, LORA_CS);
  LoRa.setPins(LORA_CS, LORA_RST, LORA_DIO0);

  if (!LoRa.begin(433E6)) {
    Serial.println("[LoRa] KHỞI TẠO THẤT BẠI! Kiểm tra dây nối.");
    while (1);
  }

  // *** PHẢI giống hệt Node ***
  LoRa.setSpreadingFactor(9);      // SF9
  LoRa.setSignalBandwidth(125E3);  // 125 kHz
  LoRa.setCodingRate4(7);          // 4/7
  LoRa.setSyncWord(0xF3);          // Sync word riêng
  LoRa.enableCrc();                // Bật CRC

  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);

  Serial.println("[LoRa] Sẵn sàng — đang lắng nghe...");
  Serial.println("================================");
}

// ─────────────────────────────────────────────────
void loop() {
  // Tắt còi sau BUZZER_MS (không blocking)
  if (buzzerActive && millis() - buzzerStart >= BUZZER_MS) {
    digitalWrite(BUZZER_PIN, LOW);
    buzzerActive = false;
  }

  // Kiểm tra gói LoRa
  int packetSize = LoRa.parsePacket();
  if (packetSize == 0) return;

  // Đọc toàn bộ gói
  String received = "";
  while (LoRa.available()) {
    received += (char)LoRa.read();
  }

  int   rssi = LoRa.packetRssi();
  float snr  = LoRa.packetSnr();

  // ── Parse gói tin: "ID,valid,lat,lng,speed,sats" ─
  int idx[5];
  idx[0] = received.indexOf(',');
  idx[1] = received.indexOf(',', idx[0] + 1);
  idx[2] = received.indexOf(',', idx[1] + 1);
  idx[3] = received.indexOf(',', idx[2] + 1);
  idx[4] = received.indexOf(',', idx[3] + 1);

  // Kiểm tra đủ trường
  if (idx[0] < 0 || idx[1] < 0 || idx[2] < 0 || idx[3] < 0) {
    Serial.println("[!] Gói không hợp lệ: " + received);
    return;
  }

  uint32_t packetID = received.substring(0, idx[0]).toInt();
  int      valid    = received.substring(idx[0] + 1, idx[1]).toInt();
  float    lat      = received.substring(idx[1] + 1, idx[2]).toFloat();
  float    lng      = received.substring(idx[2] + 1, idx[3]).toFloat();
  float    speed    = received.substring(idx[3] + 1, idx[4]).toFloat();
  int      sats     = received.substring(idx[4] + 1).toInt();

  // ── In log ────────────────────────────────────────
  Serial.println("┌─── Gói #" + String(packetID) + " ───────────────────");
  Serial.println("│ RSSI : " + String(rssi) + " dBm  |  SNR: " + String(snr, 1) + " dB");

  if (valid) {
    Serial.println("│ GPS  : " + String(lat, 6) + ", " + String(lng, 6));
    Serial.println("│ Speed: " + String(speed, 1) + " km/h  |  Vệ tinh: " + String(sats));
    Serial.println("│ Maps : https://maps.google.com/?q=" + String(lat, 6) + "," + String(lng, 6));
  } else {
    Serial.println("│ GPS  : Chưa lock vệ tinh (sats=" + String(sats) + ")");
  }

  // Đánh giá chất lượng tín hiệu
  Serial.print("│ Link : ");
  if      (rssi > -70)  Serial.println("Xuất sắc");
  else if (rssi > -100) Serial.println("Tốt");
  else if (rssi > -120) Serial.println("Yếu");
  else                  Serial.println("Rất yếu");

  Serial.println("└───────────────────────────────────");

  // Kích còi nếu GPS mất tín hiệu
  if (!valid && !buzzerActive) {
    digitalWrite(BUZZER_PIN, HIGH);
    buzzerActive = true;
    buzzerStart  = millis();
  }
}
