"""Summarize a sonoma_scan.py CSV log: warm-up, idle, fuel control, O2 health, codes.

    python3 tools/summarize.py pc/logs/sonoma_kinger_truck_XXXX.csv
"""
import csv
import statistics as st
import sys


def num(row, k):
    try:
        return float(row[k])
    except (ValueError, KeyError):
        return None


def main(path):
    rows = list(csv.DictReader(open(path)))
    if not rows:
        sys.exit("empty log")
    t = [num(r, "time_s") for r in rows]
    print(f"{path}\n{len(rows)} readings over {t[-1]:.0f} s ({len(rows) / max(t[-1], 1):.1f} per second)\n")

    run = [r for r in rows if num(r, "rpm")]
    if not run:
        print("Engine never ran in this log (key on, engine off).")
    cool = [num(r, "coolant_f") for r in rows]
    print(f"Coolant: {min(cool):.0f} F -> {max(cool):.0f} F (normal warm 190-210 F)")
    warm_t = next((num(r, "time_s") for r in rows if num(r, "coolant_f") >= 160), None)
    if warm_t is not None:
        print(f"  reached 160 F at {warm_t:.0f} s")

    idle = [r for r in run if num(r, "mph") == 0 and num(r, "tps_pct") < 2 and num(r, "coolant_f") >= 170]
    if idle:
        rpm = [num(r, "rpm") for r in idle]
        mp = [num(r, "map_kpa") for r in idle]
        print(f"Warm idle ({len(idle)} readings): {st.mean(rpm):.0f} rpm (range {min(rpm):.0f}-{max(rpm):.0f}), "
              f"MAP {st.mean(mp):.1f} kPa (healthy ~30-38), IAC {st.mean(num(r, 'iac_steps') for r in idle):.0f} steps")

    for label, sel in (("idle", idle), ("cruise", [r for r in run if num(r, "mph") > 30 and num(r, "tps_pct") < 25])):
        cl = [r for r in sel if num(r, "closed_loop") == 1]
        if cl:
            i = st.mean(num(r, "int") for r in cl)
            b = st.mean(num(r, "blm") for r in cl)
            verdict = "lean, adding fuel" if b > 138 else "rich, pulling fuel" if b < 118 else "good"
            print(f"Fuel trim at {label} (closed loop): INT {i:.0f}, BLM {b:.0f}  (128 = no correction; {verdict})")

    cl_rows = [r for r in run if num(r, "closed_loop") == 1]
    if run:
        print(f"Closed loop {100 * len(cl_rows) / len(run):.0f}% of running time")
    if len(cl_rows) > 20:
        o2 = [num(r, "o2_mv") for r in cl_rows]
        flips = sum(1 for a, b in zip(o2, o2[1:]) if (a - 450) * (b - 450) < 0)
        span = num(cl_rows[-1], "time_s") - num(cl_rows[0], "time_s")
        print(f"O2 in closed loop: {min(o2):.0f}-{max(o2):.0f} mV, crossed 450 mV about {flips / max(span, 1) * 10:.0f} times per 10 s "
              "(healthy: under ~200 and over ~700, several crossings per 10 s; this log rate limits the count)")

    bat = [num(r, "battery_v") for r in rows]
    print(f"Battery: {min(bat):.1f}-{max(bat):.1f} V (running should be ~13.8-14.6)")
    kr = max(num(r, "knock_retard") for r in rows)
    if kr:
        print(f"Knock retard seen: up to {kr:.1f} degrees")
    tcc = sum(1 for r in run if num(r, "tcc_applied") == 1)
    if any(num(r, "mph") > 40 for r in run):
        print(f"Converter lockup (TCC) applied in {tcc} readings")
    codes = sorted({c for r in rows for c in r["codes"].split()})
    print("Codes seen:", " ".join(codes) if codes else "none")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
