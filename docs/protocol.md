# Protocol: GM 8192-baud ALDL, data stream A217

A217 covers the 1994–95 PCM with the 4L60-E: LB4 4.3L TBI **VIN Z** in S/T trucks (Kinger and Queenie), plus L35 4.3L CPI VIN W and 5.0/5.7 TBI. The likely PCM is GM **16197427** with a plug-in MEMCAL ("$0D" mask in TunerPro circles). Confirm by reading the label on the PCM behind the right side of the dash.

## Line

8192 baud, 8 data bits, no parity, 1 stop. Idle high (5 V). Bidirectional on one wire, so a board with a hardware UART hears its own bytes; the scanner skips them.

## Frames

```
F4  LEN  MODE  [data]  SUM
LEN = 0x55 + bytes from MODE up to (not including) SUM
SUM = makes all bytes add up to 0x00 (mod 256)
```

| Request | Bytes | Answer |
|---|---|---|
| Mode 0, back to normal | `F4 56 00 B6` | `F4 56 00 B6` |
| Mode 1, send data list | `F4 57 01 00 B4` | `F4 95 01` + 63 data bytes + SUM |
| Mode 10, clear codes | `F4 56 0A AC` | `F4 56 0A AC` |

One Mode 1 answer is 67 bytes, about 82 ms on the wire, so expect roughly 8–11 full readings a second.

Mode 10 is the only command here that changes anything in the PCM: it clears codes and the learned fuel trim (BLM). Other modes (actuator control, PROM reads) exist on GM PCMs of this era but are **not in the A217 spec we have**, so this repo doesn't send them.

## The 63 data words

Full table with scaling: `pc/a217.py` (`decode()` and `CODE_BITS`), straight from the A217 spec. The ones you'll use:

| Word | Name | Scaling |
|---|---|---|
| 1–2 | PROM ID | identifies the calibration chip |
| 5 / 11 | IAC actual / desired | steps |
| 6–10 | Malfunction flags | one bit per trouble code |
| 15 | Coolant | °F = 1.35N − 40 |
| 16 | Battery | V = N/10 |
| 17 | TPS | V = N × 5/256 |
| 18 | MAP | kPa = (N + 28.06)/2.71 |
| 19 | O2 | mV = 4.42N |
| 25 | Brake, A/C request, PRNDL | bits |
| 29 | Closed loop (bit 7), rich (bit 6) | bits |
| 30 | TCC applied (bit 6) | bit |
| 31 | Vehicle speed | mph = N |
| 32 | Shift solenoids A/B | gear |
| 35–36 | Reference period | rpm = 1,310,720 / N |
| 39–40 | Engine run time | seconds |
| 41 | Desired idle | rpm = 12.5N |
| 45–46 | Spark advance | ° = N × 90/256 |
| 49 | Closed-loop integrator (INT) | 128 = no correction |
| 55 | Block learn (BLM) | 128 = no correction |
| 56 | Knock retard | ° = 45N/256 |
| 57–58 | Injector base pulse width | ms = N/65.536 |
| 63 | Intake air temp (MAT) | °F = 1.35N − 40 |

## Credits

A217 text: GM data stream spec, from the aldl-py project (github.com/PineapplePye/aldl-py, MIT), which also ships an archive of 270+ other GM data streams. Repo layout and the agent-guided idea: xj-scanner by MZULALI (github.com/MZULALI/xj-scanner). Frame details cross-checked with techedge.com.au's 8192-baud ALDL page.
