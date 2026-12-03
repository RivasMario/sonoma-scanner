---
name: scan
description: Read trouble codes and live data from a 1995 Sonoma (Kinger or Queenie), log a drive, practice on the simulated truck, and explain what the data shows. Use once the hookup works, or with --cli DEMO any time.
---

# Read a Sonoma

Scanner: `pc/sonoma_scan.py`, run from the repo root with the venv Python. Always pass `--truck kinger` or `--truck queenie` so logs are labeled.

## Common asks

| He asks | Run | Then |
|---|---|---|
| "Any codes?" | `--cli auto --truck X --codes` | Each code with its plain meaning (`pc/a217.py` CODE_BITS) |
| "How's it idling?" | `--cli auto --truck X --seconds 90`, warm, in park | `tools/summarize.py` on the log; explain idle rpm, MAP, INT/BLM, O2 |
| "Log my drive" | `--cli auto --truck kinger` then Ctrl+C at the end | Laptop on the seat, he drives, you read the log after |
| "Clear the codes" | `--cli auto --truck X --clear` | Ask first: it resets learned fuel. Re-read afterwards |
| "Show me what a vacuum leak looks like" | `--cli DEMO --fault vacuum_leak --fast 10 --seconds 30` | Point out MAP, INT/BLM, code 44 |
| "Practice a drive" | `--cli DEMO --scenario drive --fast 10 --seconds 60` | Shifts, TCC, closed loop |

## Reading the numbers (warm 4.3 TBI, typical)

- Coolant 190–210 F warm. Open loop until ~150 F and O2 ready.
- Warm idle ~650–750 rpm; MAP ~30–38 kPa at idle. High idle MAP points to a vacuum leak or worn engine.
- INT and BLM: 128 = no correction. Over ~138 adding fuel (lean); under ~118 pulling fuel (rich).
- O2 in closed loop should swing below ~200 mV and above ~700 mV several times per 10 s. Stuck near 450 = dead or cold sensor.
- Battery running 13.8–14.6 V.
- Knock retard should be 0 most of the time.
- TCC should apply in 4th above ~40 mph, light throttle, warm.

Report what the data shows and what it can't. The A217 stream has no misfire counter and no downstream O2.

## DEMO faults

`--list-faults` lists them. Use them to teach, never to claim his truck has that problem.
