# Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `No Arduino found` | Driver or port busy | Install the CH340 driver for clone Nanos; close Arduino Serial Monitor; pass the port by hand (`--cli COM5`) |
| `No answer from the bridge` | Sketch not uploaded, wrong baud | Upload `arduino/aldl_bridge`; Serial Monitor at 115200 should show `ALDLBRIDGE 1.0` |
| `--probe` says ~0 | Data wire on the wrong pin, or no ground | Re-measure: data pin ~4–5 V key on (docs/connector.md) |
| `--probe` ~100 but `PCM didn't answer` | Key off, TX diode backwards, bad ground | Key ON. Diode band toward D11. Ground on pin 5. Try the free flash-code check to prove the PCM is alive |
| Some readings, many misses | Loose pin in the plug, long wires | Shorter wires, firm push-in pins, keep away from ignition wires |
| Values look crazy (rpm 30,000, coolant −40 F with a warm engine) | Wrong data stream, not A217 | Read the PCM part number; send the `raw_hex` column and the part number to the agent |
| Coolant −40 F, code 15 | Coolant sensor open / unplugged | Check the sensor plug at the front of the intake / thermostat area |
| Codes come back right after clearing | The fault is still there | That's information, not a bug |
