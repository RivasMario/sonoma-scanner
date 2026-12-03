# The diagnostic plug (DLC)

Under the dash, driver side, left of or under the steering column. 1995 S-trucks came with either the **16-pin** plug (looks like a modern OBD2 plug) or the older **12-pin** ALDL plug. Look at yours.

Source: Mitchell "Tests w/ Codes 4.3L, 1995 S10" Fig. 1 and Fig. 2 (in the Google Drive S10/1995 folder).

![1995 Sonoma DLC Pinouts](images/dlc_pinout.svg)

## 16-pin (most likely on Kinger and Queenie)

```
 ___________________________
|  1  2  3  4  5  6  7  8  |
 \ 9 10 11 12 13 14 15 16 /
  ‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾
```

| Pin | What | Use it? |
|---|---|---|
| 4 | Chassis ground | ground for the Nano (5 is better) |
| 5 | Signal ground | **Nano GND** |
| 6 | Diagnostic enable / field service | jumper to 5 to flash codes, no scan tool needed |
| 9 | **Serial data, 8192 baud** | **the data wire** |
| 16 | **Battery +12 V, always hot** | **NEVER connect anything** |

## 12-pin

Top row F E D C B A, bottom row G … M.

| Pin | What |
|---|---|
| A | Ground → Nano GND |
| B | Diagnostic test terminal (jumper to A to flash codes) |
| M | **Serial data, 8192 baud** (the A217 spec says pin M) → data wire |
| E | Serial data on older 160-baud cars; not ours |

## Measure before you connect (key ON, engine off, meter black lead on bare metal)

| Pin | Expect |
|---|---|
| 16 (16-pin) | ~12 V. Hands off. |
| 4, 5 / A | ~0 V, and under 1 Ω to bare metal with the key off |
| 9 / M | ~4–5 V, flickering a little if the PCM is chatting |

If the data pin reads 0 V or 12 V, stop. Wrong pin, or something is wrong with the truck.

## Free code check, no electronics

Key OFF. Jumper 16-pin **5 to 6** (or 12-pin **A to B**). Key ON, engine OFF. The check-engine light flashes: flash-flash-pause-flash = code 21. Code 12 (one, two) means "no codes, system OK" and repeats. Each code shows 3 times. Key off, pull the jumper. Mitchell notes trucks with a VCM (manual trans) on the 16-pin plug can't flash; Kinger and Queenie are automatics with a PCM.
