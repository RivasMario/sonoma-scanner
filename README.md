# sonoma-scanner

Read the engine computer of a 1995 GMC Sonoma / Chevy S10 4.3L (VIN Z, TBI, 4L60-E) from a laptop with a ~$5 Arduino Nano, and let an AI agent do the reading. Built for two trucks: **Kinger** and **Queenie**.

Modeled on [xj-scanner](https://github.com/MZULALI/xj-scanner) (same idea for a '94 Jeep), but GM talks a different language: the 8192-baud ALDL line, data stream **A217**.

## The easy way

Open this folder in Claude Code and say **"Help me hook this up to Kinger."** The agent follows [AGENTS.md](AGENTS.md).

## By hand

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python pc/sonoma_scan.py --cli DEMO --scenario drive --fast 10   # simulated truck
arduino-cli compile --upload -p <PORT> --fqbn arduino:avr:nano:cpu=atmega328old arduino/aldl_bridge
.venv/bin/python pc/sonoma_scan.py --cli auto --truck kinger --codes       # key ON
.venv/bin/python pc/sonoma_scan.py --cli auto --truck kinger --seconds 120 # live data -> pc/logs/
.venv/bin/python tools/summarize.py pc/logs/<file>.csv
```

## Wiring (Nano)

![Arduino Nano ALDL wiring](docs/images/nano_aldl_wiring.svg)

```
Nano D10 ─────────┬──── DLC pin 9 (data)      12-pin plug: M
Nano D11 ──|◄─────┘     1N4148, band toward D11
Nano GND ────────────── DLC pin 5 (ground)    12-pin plug: A
DLC pin 16 = +12 V battery. Never connect it.
```

ESP32 and Pico are supported in the sketch but need a level shifter (docs/wiring.md).

## What's here

| Path | What |
|---|---|
| `pc/sonoma_scan.py` | Scanner: codes, live data, CSV logging (raw frames kept), clear codes |
| `pc/a217.py` | The A217 data stream: framing, checksum, all 63 words, trouble-code bits |
| `pc/sim_pcm.py` | Simulated PCM + engine (warm-up, idle control, closed loop, shifts, TCC) with 12 injectable faults |
| `arduino/aldl_bridge` | USB ⇄ ALDL bridge (Nano; ESP32 and Pico via #ifdef) |
| `tools/summarize.py` | Plain-English summary of a log |
| `docs/` | Plug pinout, wiring, protocol, troubleshooting |
| `.claude/skills/` | Playbooks the agent follows |

## Status

- Laptop side and simulator: tested.
- Arduino sketch: written, **not yet compiled or tested on a truck**.
- Read only, plus clear codes. Controlling the PCM comes later, once real logs from both trucks are understood.

## Credits and license

A217 spec text from [aldl-py](https://github.com/PineapplePye/aldl-py) (MIT). Layout and the agent-guided approach from [xj-scanner](https://github.com/MZULALI/xj-scanner) (GPLv3; no code copied). DLC pinout from the Mitchell 1995 S10 4.3L manual. MIT license. It talks to your engine computer; use at your own risk.
