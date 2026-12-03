# Wiring the bridge

The ALDL data line is one wire. The PCM pulls it up to 5 V; whoever talks pulls it low. So the bridge listens directly and talks through a diode that can only pull down.

## Arduino Nano (5 V) — do this one first

![Arduino Nano ALDL wiring](images/nano_aldl_wiring.svg)

```
 Nano D10 (RX) ──────────────┬──────────── DLC pin 9  (12-pin: M)
                             │
 Nano D11 (TX) ────|◄────────┘   1N4148 / 1N914, band (cathode) toward D11
                             
 Nano GND ──────────────────────────────── DLC pin 5  (12-pin: A)

 DLC pin 16 = +12 V. Nothing goes there.
```

Parts: Nano clone, USB cable, one small signal diode (1N4148/1N914, or a 1N5817 Schottky), jumper wires, and something that pushes into the plug: 0.6 mm male Dupont pins or bent paper-clip ends wrapped in tape work for a first test.

## ESP32 / Raspberry Pi Pico (3.3 V) — later

![Pico and ESP32 BSS138 wiring](images/pico_esp32_wiring.svg)

These boards are **not 5 V tolerant**: the data line will damage the RX pin. Add a BSS138 bidirectional level-shifter module (~$1):

- HV side: HV pin to a 5 V supply (Pico VBUS / ESP32 5V pin), HV channel to the data line, GND common.
- LV side: LV pin to 3.3 V, LV channel to the board's RX, and the board's TX through the same diode to that LV channel.

Pins in the sketch: ESP32 RX 16 / TX 17 (Serial2), Pico RX GP1 / TX GP0 (Serial1). The ESP32 can later send data over Wi-Fi or Bluetooth to a phone, so no laptop rides in the cab.

## Upload

```sh
arduino-cli core install arduino:avr
arduino-cli compile --upload -p <PORT> --fqbn arduino:avr:nano:cpu=atmega328old arduino/aldl_bridge
```

Most Nano clones need `cpu=atmega328old`; if upload fails try `cpu=atmega328`. The sketch prints `ALDLBRIDGE 1.0` on the Serial Monitor at 115200 when it's alive (close the monitor before running the scanner).
