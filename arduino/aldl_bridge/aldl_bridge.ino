// ALDL bridge: USB serial <-> GM 8192-baud ALDL line (1995 Sonoma 4.3L VIN Z, data stream A217).
//
// The ALDL line is ONE wire. The PCM pulls it up to 5 V and anyone talking pulls it low.
// Idle = high, normal (not inverted) serial, 8 data bits, no parity, 1 stop bit.
//
// Wiring, Arduino Nano (5 V board, the easy one — see docs/wiring.md):
//   D10 (RX) ----------------------------+---- DLC pin 9 (16-pin plug) or M (12-pin plug)
//   D11 (TX) ----|<|---------------------+     diode 1N4148/1N914: band (cathode) toward D11
//   GND      -------------------------------- DLC pin 5 (signal ground) — pin 4 also works
//   NEVER connect DLC pin 16: it is battery +12 V.
// The diode lets the Nano pull the line low but never push 5 V into it.
//
// ESP32 / Raspberry Pi Pico (3.3 V boards): NOT 5 V tolerant. Put a BSS138 level-shifter
// module between the board and the line (HV side to the line + 5 V, LV side to the board),
// keep the diode on the TX side. Untested on a truck so far — prove the Nano first.
//
// USB protocol (115200 baud):
//   On reset prints "ALDLBRIDGE 1.0", then text commands:
//     PROBE -> "IDLE HIGH% <0-100>"  how often the data line reads high over 200 ms
//                                    (key ON: should be ~100; 0 = wrong pin or no ground)
//     GO    -> "OK 8192"             start bridging; every byte passes straight through
//   After GO, send whole request frames (4-5 bytes). Answers come back as they arrive.

#if defined(ARDUINO_ARCH_AVR)
  #include <SoftwareSerial.h>
  const uint8_t ALDL_RX = 10;
  const uint8_t ALDL_TX = 11;
  SoftwareSerial aldl(ALDL_RX, ALDL_TX);   // SoftwareSerial is deaf while it talks: no echo
  #define ALDL aldl
  #define ALDL_BEGIN() aldl.begin(8192)
#elif defined(ARDUINO_ARCH_ESP32)
  const uint8_t ALDL_RX = 16;
  const uint8_t ALDL_TX = 17;
  #define ALDL Serial2
  #define ALDL_BEGIN() Serial2.begin(8192, SERIAL_8N1, ALDL_RX, ALDL_TX)
#elif defined(ARDUINO_ARCH_RP2040)
  const uint8_t ALDL_RX = 1;               // GP1
  const uint8_t ALDL_TX = 0;               // GP0
  #define ALDL Serial1
  #define ALDL_BEGIN() do { Serial1.setRX(ALDL_RX); Serial1.setTX(ALDL_TX); Serial1.begin(8192); } while (0)
#else
  #error "Board not handled: Nano/Uno (AVR), ESP32 or RP2040"
#endif

const long USB_BAUD = 115200;
bool bridging = false;

void setup() {
  pinMode(ALDL_RX, INPUT);                 // the PCM supplies the pull-up
  pinMode(ALDL_TX, INPUT);                 // don't touch the line until GO
  Serial.begin(USB_BAUD);
  delay(50);
  Serial.println(F("ALDLBRIDGE 1.0"));
}

uint8_t probeIdle() {
  uint16_t high = 0;
  for (uint16_t i = 0; i < 2000; i++) {
    if (digitalRead(ALDL_RX)) high++;
    delayMicroseconds(100);
  }
  return high / 20;
}

void handleCommands() {
  static char line[16];
  static uint8_t len = 0;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') {
      if (len < sizeof(line) - 1) line[len++] = c;
      continue;
    }
    line[len] = 0;
    len = 0;
    if (!strcmp(line, "PROBE")) {
      Serial.print(F("IDLE HIGH% "));
      Serial.println(probeIdle());
    } else if (!strcmp(line, "GO")) {
      ALDL_BEGIN();
      bridging = true;
      Serial.println(F("OK 8192"));
      Serial.flush();
      return;
    } else {
      Serial.println(F("ERR"));
    }
  }
}

void loop() {
  if (!bridging) {
    handleCommands();
    return;
  }
  while (Serial.available()) ALDL.write((uint8_t)Serial.read());
  while (ALDL.available()) Serial.write((uint8_t)ALDL.read());
}
