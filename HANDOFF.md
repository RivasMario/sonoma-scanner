# Handoff for Claude Code — Sonoma project (Dec 2, 2026)

Read this, then AGENTS.md. You're continuing work started in a claude.ai session. Owner: Mario Rivas (GitHub RivasMario), Bryn Mawr-Skyway, WA. Style: direct, casual, short. Cheapest option first. Verification steps always come before anything destructive. For any tool or app, look up the latest version and state the version number and release date at the start of the reply.

## The trucks

| | Kinger | Queenie |
|---|---|---|
| Truck | 1995 GMC Sonoma SLS ext cab | 1995 GMC Sonoma SL regular cab |
| VIN | 1GTCS19Z3S8532538 | 1GTCS14Z2S8537284 |
| Engine/trans | 4.3L VIN Z TBI, 4L60-E, 2WD | same |
| Miles | 51,255 (12/02/26) | ~80,400 (Oct 2026) |
| Status | Daily hauler, runs | Front-left frame rail bent, not drivable, at Mario's house |
| Extras | cruise, carpet, jump seats | no cruise, vinyl floor, manual mirrors |

PCM: data stream A217 (GM spec in docs/a217/A217.DS). Likely PCM 16197427 with plug-in MEMCAL ($0D mask). Not yet confirmed: read the label on the PCM behind the right side of the dash.

## State of this repo

- `pc/` scanner, A217 decoder and simulated PCM: written and tested in the cloud session (DEMO idle, drive and all 12 faults set their codes; clear codes works; ~11 reads/s with realistic 8192-baud timing).
- `arduino/aldl_bridge`: written, **never compiled** (the cloud session couldn't install arduino-cli). First job: compile for the Nano and fix any errors.
- Read only, plus Mode 10 clear codes. Mario's order: **read both trucks and learn the PCM first, control later.** Don't add other ALDL modes until he asks and a spec is found.

## Next steps, in order

1. `python -m venv .venv`, install `requirements.txt`, run `pc/sonoma_scan.py --cli DEMO --scenario drive --fast 10 --seconds 30`. Confirm it works on his machine (Windows/WSL2 Fedora; he uses both).
2. Install arduino-cli (look up the current version) and the AVR core. Compile `arduino/aldl_bridge` for `arduino:avr:nano:cpu=atmega328old`. Fix whatever breaks. Also try-compile for ESP32 and RP2040 if those cores install easily.
3. Optional zero-parts check on the truck: key off, jumper DLC pin 5 to 6, key on, count check-engine flashes (docs/connector.md). Record the codes.
4. Hookup with Kinger per `.claude/skills/hookup/SKILL.md`. Meter every DLC pin first. **Pin 16 = +12 V, nothing touches it.**
5. First real read: `--cli auto --truck kinger --codes`. Record the PROM ID. Then a 2-minute warm idle log, then a drive log. Run `tools/summarize.py` and compare against the DEMO model; retune `pc/sim_pcm.py` from the real data so the simulator becomes Kinger.
6. Same for Queenie (key-on and idle only; she's not drivable).
7. Later: ESP32 version with a BSS138 level shifter and Wi-Fi/Bluetooth to his phone. Later still: read the MEMCAL with a cheap EPROM reader to get the calibration (fuel/spark tables), TunerPro XDF for $0D. Control/actuators only after that and only on request.

## Hardware Mario has

Arduino Nano(s), Raspberry Pi Pico boards, ESP32 boards, multimeter, a clip-on test light (TikTok style; check whether it's an LED or incandescent bulb). Needs: one 1N4148/1N914 diode, jumper wires, push-in pins for the plug.

## Other open Kinger work (not this repo, for context)

Electrical faults from a cab water leak (right rear cab seam sealer cracked; carpet wet). Verified from Mitchell 1995 Sonoma wiring diagrams (Mario has them in Google Drive folders "Sonoma" and "S10"):

- **Horn dead.** Fuse #2 HORN-DIM 20A → orange wire → splice S210 (under left dash) → horn relay in the relay center behind the glove box access panel (3 Omron relays, GM 12077866 / ACDelco D1780C). Relay pins: C3 and C4 = fuse #2 feed, A3 = horn button ground (BLK through C200 pin C10 and C206 pin A11), A4 = DK GRN out to the horns. Horns ground at G108/G109 (radiator support). Plan: click test, swap relays, test light on the socket.
- **Dome, mirror and visor lights out**: also fuse #2. Dome feed goes through C208 (white 10-pin) at the left A-pillar. Bridging the visor wires lit the lights only weakly, which points to a bad feed or ground.
- **Blinker and wiper not working.** Turn flasher is in the convenience center behind the center dash, fed by fuse 16 TURN-B/U (also runs the backup lights). Wiper is fuse 17. Wiper module grounds at G117 (rear of right cylinder head), which is also the dash ground bus ground.
- **Check first:** clean G117/G112 and G108/G109. Check C200 (black 56-pin, right side of dash, in the water path). Then the flasher.
- **Jiffy Lube 12/02/26 flagged:** excessive oil leak and transmission leak. Next oil change ~56,255 mi.
- **Queenie:** Jiffy Lube 10/16/26 flagged a trans leak and an oil pan leak. Check G108 and G402/G404 when rebuilding the front left.

Full notes are in the claude.ai Project "Vehicle": `claude/kinger-leaks-electrical.md` and `claude/queenie-reference.md`.

## Sources

- A217 spec: github.com/PineapplePye/aldl-py (MIT); its `ALDL-Documentation.7z` has 270+ other GM data streams and an index.
- Inspiration: github.com/MZULALI/xj-scanner (GPLv3; layout only, no code copied).
- Also useful: github.com/dominickpastore/aldl_echo (A217/A218), techedge.com.au/vehicle/aldl8192/8192baud.htm.
- DLC pinout: Mitchell 1995 S10 4.3L "Tests w/ Codes", Fig. 1–2. 16-pin: 4 and 5 ground, 6 diag enable, 9 serial data, 16 +12 V. 12-pin: A ground, B test, M serial data.
