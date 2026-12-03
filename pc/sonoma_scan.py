"""Read a 1995 GMC Sonoma 4.3L (VIN Z) PCM over the 8192-baud ALDL line.

    python3 sonoma_scan.py --cli DEMO                    simulated truck, idling
    python3 sonoma_scan.py --cli DEMO --scenario drive --fast 10
    python3 sonoma_scan.py --cli DEMO --fault vacuum_leak --fast 10
    python3 sonoma_scan.py --cli auto --codes            real truck: trouble codes only
    python3 sonoma_scan.py --cli auto --seconds 60       real truck: live data, logged to pc/logs/
    python3 sonoma_scan.py --cli auto --clear            erase codes (asks first)
"""
import argparse
import csv
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a217  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
USB_BAUD = 115200


def find_port():
    try:
        from serial.tools import list_ports
    except ImportError:
        sys.exit("pyserial missing: pip install -r pc/requirements.txt")
    hits = [p.device for p in list_ports.comports()
            if any(k in (p.description or "") + (p.manufacturer or "") for k in ("CH340", "CH341", "FTDI", "FT232", "Arduino", "USB Serial", "USB-SERIAL"))]
    if not hits:
        sys.exit("No Arduino found. Plug it in, close the Arduino Serial Monitor, or pass the port (e.g. --cli COM5).")
    return hits[0]


def open_link(port, args):
    if port.upper().startswith("DEMO"):
        from sim_pcm import FakeBridge
        link = FakeBridge(scenario=args.scenario, faults=args.fault, speedup=args.fast, truck=args.truck, seed=args.seed)
    else:
        import serial
        if port == "auto":
            port = find_port()
        link = serial.Serial(port, USB_BAUD, timeout=0.05)
        time.sleep(2.0)                                   # Nano resets when the port opens
    greet = b""
    t0 = time.time()
    while b"ALDLBRIDGE" not in greet and time.time() - t0 < 4:
        greet += link.read(64)
    if b"ALDLBRIDGE" not in greet:
        sys.exit(f"No answer from the bridge on {port}. Is aldl_bridge uploaded to the Nano?")
    print(greet.decode(errors="replace").strip())
    if args.probe:
        link.write(b"PROBE\n")
        time.sleep(0.4)
        print(link.readline().decode(errors="replace").strip(),
              "  (key ON should read near 100: the PCM holds the data line at 5 V)")
        sys.exit(0)
    link.write(b"GO\n")
    time.sleep(0.2)
    link.readline()
    return link


def request(link, mode, req, timeout=0.6):
    buf = bytearray()
    link.reset_input_buffer()
    link.write(req)
    t0 = time.time()
    while time.time() - t0 < timeout:
        buf += link.read(128)
        data = a217.find_frame(buf, mode)   # mode 1: skips our own 1-byte echo by length
        if data is not None:
            return data
    return None


def read_mode1(link, tries=3):
    for _ in range(tries):
        d = request(link, 0x01, a217.REQ_MODE1)
        if d is not None and len(d) == a217.MODE1_LEN:
            return d
    return None


def line(v):
    return (f"{v['rpm']:5d} rpm  {v['coolant_f']:4d}F  TPS {v['tps_pct']:4.1f}%  MAP {v['map_kpa']:5.1f}  "
            f"O2 {v['o2_mv']:4d}mV  {'CL' if v['closed_loop'] else 'OL'}  INT {v['int']:3d} BLM {v['blm']:3d}  "
            f"IAC {v['iac_steps']:3d}  {v['battery_v']:4.1f}V  {v['mph']:3d}mph {v['range']:>3} g{v['gear']}"
            f"{' TCC' if v['tcc_applied'] else '    '}  spk {v['spark_deg']:4.1f}  KR {v['knock_retard']:4.1f}"
            f"{'  codes: ' + v['codes'] if v['codes'] else ''}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cli", required=True, metavar="PORT", help="auto, a port like COM5 or /dev/ttyUSB0, or DEMO")
    ap.add_argument("--truck", choices=["kinger", "queenie"], default="kinger", help="labels the log file (and picks the DEMO truck)")
    ap.add_argument("--codes", action="store_true", help="read trouble codes and stop")
    ap.add_argument("--clear", action="store_true", help="erase trouble codes (also resets learned fuel)")
    ap.add_argument("--yes", action="store_true", help="don't ask before --clear")
    ap.add_argument("--seconds", type=float, default=0, help="stop after this long (0 = until Ctrl+C)")
    ap.add_argument("--every", type=float, default=0.5, help="seconds between screen lines")
    ap.add_argument("--raw", action="store_true", help="print raw hex frames too")
    ap.add_argument("--probe", action="store_true", help="check the data line voltage through the Nano and stop")
    ap.add_argument("--nolog", action="store_true", help="don't write a CSV")
    g = ap.add_argument_group("DEMO only")
    g.add_argument("--scenario", choices=["koeo", "idle", "drive"], default="idle")
    g.add_argument("--fault", action="append", default=[], help="break something on purpose (repeatable); see --list-faults")
    g.add_argument("--fast", type=float, default=1.0, help="run the simulated clock this many times faster")
    g.add_argument("--seed", type=int, default=None)
    g.add_argument("--list-faults", action="store_true")
    args = ap.parse_args()

    if args.list_faults:
        from sim_pcm import FAULTS
        for k, (code, what) in FAULTS.items():
            print(f"{k:12s} code {code}: {what}")
        return
    if args.fault and not args.cli.upper().startswith("DEMO"):
        sys.exit("--fault only works with --cli DEMO")

    link = open_link(args.cli, args)

    first = read_mode1(link)
    if first is None:
        sys.exit("Bridge is up but the PCM didn't answer. Key ON? Data wire on pin 9 (16-pin) or M (12-pin)? See docs/troubleshooting.md")
    v = a217.decode(first)
    print(f"PCM answered. PROM id {v['prom_id']:04X}. Truck: {args.truck}.")
    codes = a217.codes_from(first)
    print("Trouble codes:", "none" if not codes else "")
    for c in codes:
        print("  " + a217.describe(c))

    if args.clear:
        if not args.yes:
            ok = input("Erase codes? This also resets learned fuel trim (BLM). Type yes: ")
            if ok.strip().lower() != "yes":
                print("Left them alone.")
                return
        request(link, 0x0A, a217.REQ_MODE10)   # its answer looks the same as our echo,
        time.sleep(0.3)                         # so check by reading the codes again
        after = read_mode1(link)
        left = a217.codes_from(after) if after else None
        if left is None:
            print("Couldn't re-read the PCM. Run --codes to check.")
        elif left:
            print("Still set after erase (fault is still present):", " ".join(map(str, left)))
        else:
            print("Codes erased. Drive normally so the PCM relearns fuel trim.")
        return
    if args.codes:
        return

    writer = f = None
    if not args.nolog:
        os.makedirs(os.path.join(HERE, "logs"), exist_ok=True)
        tag = "demo" if args.cli.upper().startswith("DEMO") else "truck"
        path = os.path.join(HERE, "logs", f"sonoma_{args.truck}_{tag}_{datetime.now():%Y%m%d_%H%M%S}.csv")
        f = open(path, "w", newline="")
        writer = csv.writer(f)
        writer.writerow(["time_s"] + [c for c, _ in a217.COLUMNS] + ["raw_hex"])
        print("Logging to", path)

    t0 = time.time()
    last_print = 0
    misses = 0
    try:
        while not args.seconds or time.time() - t0 < args.seconds:
            d = read_mode1(link, tries=1)
            if d is None:
                misses += 1
                if misses % 10 == 0:
                    print(f"  ({misses} missed reads)")
                continue
            v = a217.decode(d)
            now = time.time() - t0
            if writer:
                writer.writerow([f"{now:.2f}"] + [v[c] for c, _ in a217.COLUMNS] + [d.hex()])  # raw kept: re-decode later
            if now - last_print >= args.every:
                last_print = now
                print(f"{now:6.1f}s " + line(v))
                if args.raw:
                    print("        " + d.hex(" "))
    except KeyboardInterrupt:
        pass
    finally:
        if f:
            f.close()
        link.close()


if __name__ == "__main__":
    main()
