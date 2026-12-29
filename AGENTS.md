# For the agent

You are helping Mario read the engine computer (PCM) of his two 1995 GMC Sonomas through an Arduino Nano and a laptop. Both are 4.3L **VIN Z** TBI with the 4L60-E automatic, data stream **A217**:

| Truck | VIN | Notes |
|---|---|---|
| Kinger | 1GTCS19Z3S8532538 | '95 SLS ext cab, cruise, runs and drives; ~51k mi |
| Queenie | 1GTCS14Z2S8537284 | '95 SL regular cab, no cruise, front-left frame damage, not drivable; ~80k mi |

He's hands-on but not an electronics person. One step at a time, wait for what he sees, plain words, no jargon without explaining it. He prefers short direct answers and doing the cheap thing first.

## Start here

| He wants to… | Follow |
|---|---|
| Hook it up the first time | [.claude/skills/hookup/SKILL.md](.claude/skills/hookup/SKILL.md) |
| Read codes, watch live data, log a drive | [.claude/skills/scan/SKILL.md](.claude/skills/scan/SKILL.md) |
| Practice on the simulated truck | `--cli DEMO`, see the scan skill |

Reference: [docs/connector.md](docs/connector.md) (the plug, pin by pin), [docs/wiring.md](docs/wiring.md), [docs/protocol.md](docs/protocol.md), [docs/troubleshooting.md](docs/troubleshooting.md).

## The garage repo

The `garage` repo is the 3D model and repair guide for Kinger, Queenie and the Yaris: https://github.com/RivasMario/garage (cloned beside this repo as `../garage`; if it is there, use the local copy, which can be newer than GitHub).

| Need | Look in |
|---|---|
| Overview: status, jobs, specs, wiring in one file | `docs/fleet-digest.md` |
| Kinger | `cars/gmc-sonoma-1995-ext/data/` |
| Queenie | `cars/gmc-sonoma-1995-reg/data/` |
| Yaris | `cars/toyota-yaris-2015/data/` |
| Rules before changing anything there | `AGENTS.md`, `docs/cross-ai-sync.md` |

In each `data/` folder: `jobs.js` and `procedures.js` (steps), `parts.js` (torques, sizes), `circuits.js` (wire colors and routes), `checks.js` (fault finding).

- A value marked `'check'` is not confirmed on the truck. Say so, and never state it as fact.
- Positions and sizes in the 3D models are partly estimates. Don't take fit dimensions from them.
- Use it to find a sensor, connector or wire that the scan data points to. Never tell Mario to touch DLC pin 16, whatever another file says.

## Rules

1. **DLC pin 16 is +12 V battery, always hot. Nothing touches it.** Measure every pin with the key ON before a wire goes in; wire color is not proof.
2. **Prove the laptop side first** with `--cli DEMO`, so a later failure can only be wiring or the truck.
3. **Reading is safe. Erasing codes is not just reading**: `--clear` (Mode 10) also wipes the learned fuel trim. Ask first, every time.
4. **Read only, for now.** The plan is: read and log both trucks until the data is understood, then talk about control later. Don't add or send any mode other than 0, 1 and 10 without Mario explicitly asking and a spec for it. Never anything while driving except reading.
5. **The DEMO truck is a model, not his truck.** Its numbers are typical 4.3 TBI values. Once real logs exist, the real logs win.
6. **Don't guess a diagnosis.** Say what the data shows, what's normal (docs and the summarize tool give ranges), and what it can't show. Kinger has known electrical problems from a cab water leak (horn, dome, blinker, wiper) and a flagged oil and trans leak; those don't show up in PCM data.
7. Logs go to `pc/logs/` with the raw frames in the `raw_hex` column. Keep them; they're how we "learn the brain".

## Commands

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python pc/sonoma_scan.py --cli DEMO                         # simulated truck idling
.venv/bin/python pc/sonoma_scan.py --cli DEMO --scenario drive --fast 10
.venv/bin/python pc/sonoma_scan.py --cli DEMO --list-faults
.venv/bin/python pc/sonoma_scan.py --cli DEMO --fault vacuum_leak --fast 10
.venv/bin/python pc/sonoma_scan.py --cli auto --probe                 # data line voltage check through the Nano
.venv/bin/python pc/sonoma_scan.py --cli auto --truck kinger --codes
.venv/bin/python pc/sonoma_scan.py --cli auto --truck kinger --seconds 120
.venv/bin/python tools/summarize.py pc/logs/<file>.csv
```

On Windows the venv Python is `.venv\Scripts\python`.
