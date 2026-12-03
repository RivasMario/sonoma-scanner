---
name: hookup
description: First-time setup of the Sonoma scanner — software, Nano upload, finding the right pins in the truck's diagnostic plug with a meter, and the first reading. Use when Mario is connecting a truck for the first time or after changing hardware.
---

# Hook up a Sonoma

Go in this order. Don't skip a check because the last truck was fine.

1. **Software.** Make the venv, install requirements, run `pc/sonoma_scan.py --cli DEMO --seconds 10`. It must print live lines. If it doesn't, fix that before going near the truck.
2. **Free code check first (optional, 2 minutes).** docs/connector.md, "Free code check": jumper pins 5–6 and count check-engine flashes. This proves the PCM is alive and gives codes before any electronics.
3. **Upload the sketch** (docs/wiring.md). Serial Monitor at 115200 shows `ALDLBRIDGE 1.0`. Close the monitor.
4. **Find the plug, measure it.** Which plug, 16-pin or 12-pin? Key ON, engine off. Meter black lead on bare metal. Have him read pin 16 (expect 12 V: hands off), pins 4/5 (0 V), pin 9 (4–5 V). If pin 9 isn't 4–5 V, stop and work out why.
5. **Wire it** per docs/wiring.md: data to D10, D11 through the diode (band toward D11), GND to pin 5. Nothing on 16.
6. **Probe.** `--cli auto --probe`. Expect near 100. Near 0 = data wire not on the data pin, or no ground.
7. **First read.** `--cli auto --truck kinger --codes`. Report the PROM id and the codes with their meaning. Save the PROM id to the project notes; it identifies the calibration chip.
8. **Short live read**, engine idling: `--seconds 60`. Run `tools/summarize.py` on the log and go through it with him.

If the PCM doesn't answer, use docs/troubleshooting.md top to bottom. Don't change three things at once.
