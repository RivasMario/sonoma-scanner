"""A simulated 1995 Sonoma PCM (A217 data stream) behind a simulated Arduino bridge.

`--cli DEMO` in sonoma_scan.py talks to this instead of a serial port, so the whole
laptop side (framing, checksums, decoding, logging) can be proven before the truck.

The engine model is simple on purpose. It reproduces what a healthy 4.3L TBI with a
4L60-E looks like on a scan tool (warm-up, idle-speed control, open/closed loop, O2
switching, fuel trims, shifts, converter lockup) and lets you break things on purpose
with faults, so you learn what each failure looks like in the data before you see it
on the real truck. Numbers are typical values, not measurements from Kinger or Queenie.
"""
import math
import random
import time

import a217

TRUCKS = {
    # PROM id is a placeholder: read the real one off the truck's first scan.
    "kinger": {"vin": "1GTCS19Z3S8532538", "body": "SLS ext cab", "miles": 51255, "prom": 0x5301},
    "queenie": {"vin": "1GTCS14Z2S8537284", "body": "SL regular cab", "miles": 80400, "prom": 0x5302},
}

# fault name -> (code it sets, what it does to the engine)
FAULTS = {
    "ect_open": (15, "coolant sensor unplugged/open: reads -40 F, runs rich, never closed loop"),
    "ect_short": (14, "coolant sensor shorted: reads ~300 F, cold engine runs lean"),
    "tps_low": (22, "TPS signal lost: 0 V, throttle reads closed while driving"),
    "vacuum_leak": (44, "vacuum leak: high idle MAP, INT/BLM pinned high, lean"),
    "rich": (45, "leaking injector / high fuel pressure: INT/BLM low, O2 stuck rich"),
    "o2_dead": (13, "O2 sensor dead: stuck near 450 mV, stays open loop"),
    "vss": (24, "speed sensor dead: 0 mph while driving, no TCC lockup"),
    "iac": (35, "IAC stuck: idle wanders, steps don't match desired"),
    "knock": (43, "knock sensor circuit: knock retard pinned, timing pulled"),
    "overcharge": (53, "alternator overcharging: 16+ V"),
    "tcc": (39, "converter clutch won't apply: rpm stays high at cruise"),
    "map_high": (33, "MAP sensor reads high: like a vacuum leak to the PCM, rich"),
}

RATIOS = {1: 3.06, 2: 1.63, 3: 1.00, 4: 0.70}
RPM_PER_MPH = 3.42 * 336 / 27  # 3.42 axle, 27" tire: engine rpm per mph per 1.0 ratio


def _clip(v, lo=0, hi=255):
    return max(lo, min(hi, int(round(v))))


class Engine:
    def __init__(self, scenario="idle", faults=(), speedup=1.0, ambient_f=50.0, truck="kinger", seed=None):
        self.rng = random.Random(seed)
        self.truck = TRUCKS[truck]
        self.scenario = scenario
        self.faults = set(faults)
        self.speedup = speedup
        self.t = 0.0                 # simulated seconds since key on
        self.last_wall = time.monotonic()
        self.coolant = ambient_f
        self.mat = ambient_f
        self.running = False
        self.run_time = 0.0
        self.rpm = 0.0
        self.mph = 0.0
        self.gear = 1
        self.range = "P/N"
        self.tps = 0.0               # %
        self.iac = 40.0
        self.integ = 128.0
        self.blm = 128.0
        self.o2 = 450.0
        self.o2_phase = 0.0
        self.cl_time = 0.0
        self.tcc = False
        self.stored = set()          # trouble codes latched this key cycle
        self.fault_timer = {}

    # ---- driver input -------------------------------------------------------
    def _driver(self):
        """What the driver does at time t: (running, range, throttle %)."""
        t = self.t
        if self.scenario == "koeo":
            return False, "P/N", 0.0
        if t < 3:
            return False, "P/N", 0.0         # key on, engine off
        if self.scenario == "idle" or t < 3 + 90:
            return True, "P/N", 0.0          # start, idle in park
        # drive: a repeating 120 s loop of pull away, cruise, slow down, stop
        c = (t - 93) % 120
        if c < 5:
            return True, "D", 0.0            # in gear at a light
        if c < 25:
            return True, "D", 35.0           # accelerate
        if c < 75:
            return True, "D", 14.0           # cruise ~45 mph
        if c < 95:
            return True, "D", 0.0            # coast down
        return True, "D", 0.0                # stopped

    # ---- physics ------------------------------------------------------------
    def step(self):
        now = time.monotonic()
        total = max(1e-3, min(0.5, now - self.last_wall) * self.speedup)
        self.last_wall = now
        while total > 1e-9:
            d = min(total, 0.05)
            self._tick(d)
            total -= d

    def _tick(self, dt):
        self.t += dt
        r = self.rng
        running, rng_, throttle = self._driver()
        self.range = rng_

        if running and not self.running:
            self.run_time = 0.0
        self.running = running
        if running:
            self.run_time += dt
            warm_rate = 0.9 if self.coolant < 195 else 0.0
            self.coolant = min(197.0, self.coolant + warm_rate * dt)
            self.mat += (min(self.coolant, 120) - self.mat) * 0.004 * dt
        else:
            self.rpm = 0.0

        # vehicle speed
        if running and rng_ == "D":
            if throttle:
                target = 12 + throttle * 2.4                       # 14 % holds ~45 mph
                self.mph += max(-1.0 * dt, min(2.2 * dt, target - self.mph))
            else:
                braking = (self.t - 93) % 120 >= 95
                self.mph = max(0.0, self.mph - (3.0 if braking else 1.5) * dt)
        else:
            self.mph = 0.0
        self.tps = throttle if "tps_low" not in self.faults else 0.0

        # gear and converter
        m = self.mph
        self.gear = 1 if m < 15 else 2 if m < 25 else 3 if m < 38 else 4
        self.tcc = (self.gear == 4 and m > 40 and throttle < 20 and self.coolant > 150
                    and "tcc" not in self.faults and "vss" not in self.faults)

        # engine speed
        warm = self.coolant >= 160
        if running:
            desired = 700 if rng_ == "P/N" else 650
            if not warm:
                desired += (160 - self.coolant) * 4.5
            self.desired = desired
            if rng_ == "D" and m > 3:
                slip = 0 if self.tcc else 180 + throttle * 6
                target_rpm = max(desired, m * RATIOS[self.gear] * RPM_PER_MPH + slip)
            else:
                target_rpm = desired + (throttle * 40 if rng_ == "P/N" else 0)
            if self.run_time < 1.5:
                target_rpm = 1400                      # start-up flare
            wander = 60 * math.sin(self.t * 0.7) if "iac" in self.faults else 0
            self.rpm += (target_rpm + wander - self.rpm) * min(1.0, 3 * dt) + r.uniform(-3, 3)
            # idle air control
            if "iac" in self.faults:
                pass
            else:
                want_iac = 22 + (160 - min(self.coolant, 160)) * 0.25 + (8 if rng_ == "D" else 0)
                self.iac += (want_iac - self.iac) * min(1.0, dt)
        else:
            self.desired = 0

        # loads
        baro = 100.0
        if not running:
            self.map = baro
        else:
            self.map = 31 + throttle * 1.6 + (12 if "vacuum_leak" in self.faults else 0) + r.uniform(-0.7, 0.7)
            if throttle == 0 and m > 5:
                self.map = 22                            # decel vacuum
        self.baro = baro

        # sensors the PCM sees
        self.coolant_seen = -40 if "ect_open" in self.faults else 302 if "ect_short" in self.faults else self.coolant
        self.battery = (16.4 if "overcharge" in self.faults else 14.1) if running else 12.4
        self.battery += r.uniform(-0.05, 0.05)

        # fuel control
        o2_ready = running and self.run_time > 40
        self.pe = running and throttle > 30
        self.dfco = running and throttle == 0 and m > 15
        cl_ok = (o2_ready and self.coolant_seen > 150 and self.coolant_seen < 290
                 and "o2_dead" not in self.faults and not self.pe and not self.dfco)
        self.closed_loop = cl_ok
        self.o2_ready = o2_ready
        lean_bias = 25 if self.faults & {"vacuum_leak"} else -25 if self.faults & {"rich", "map_high"} else 0
        if not running:
            self.o2 = 0
        elif "o2_dead" in self.faults:
            self.o2 = 450 + r.uniform(-10, 10)
        elif self.dfco:
            self.o2 = 60 + r.uniform(0, 30)
        elif self.pe:
            self.o2 = 880 + r.uniform(-20, 20)
        elif cl_ok:
            self.cl_time += dt
            # O2 switches; a lean/rich bias shifts how long it sits on each side
            self.o2_phase += dt * 2 * math.pi * 1.3
            duty = 0.5 + (-0.18 if lean_bias > 0 else 0.18 if lean_bias < 0 else 0)
            rich = (self.o2_phase / (2 * math.pi)) % 1.0 < duty
            target = 780 if rich else 140
            self.o2 += (target - self.o2) * min(1.0, 8 * dt) + r.uniform(-15, 15)
            # INT reacts fast to each O2 swing; BLM slowly learns whatever INT keeps asking for
            want_int = 128 + lean_bias * 0.6 + (-5 if rich else 5)
            self.integ += (want_int - self.integ) * min(1.0, 3 * dt) + r.uniform(-0.3, 0.3)
            self.blm += ((128 + lean_bias * 1.2) - self.blm) * min(1.0, 0.04 * dt)
        else:
            self.integ += (128 - self.integ) * min(1.0, dt)
            if self.coolant_seen < 0:
                self.o2 = 850 + r.uniform(-20, 20)     # PCM thinks it's freezing: runs rich
            elif self.run_time < 25:
                self.o2 = 450 + r.uniform(-15, 15)     # sensor not hot yet
            else:
                self.o2 = 600 + r.uniform(-120, 120)
        self.rich_flag = self.o2 > 450

        # spark
        self.knock = 18.0 if "knock" in self.faults and running else 0.0
        base_spark = 0 if not running else (14 if m < 3 else 30 - throttle * 0.25)
        self.spark = max(0, base_spark - self.knock)

        # pulse width
        if running:
            fuel = (self.map / 100) * (self.blm / 128) * (self.integ / 128)
            self.bpw = 1.2 + 4.5 * fuel + (1.5 if self.coolant_seen < 100 else 0)
            if self.dfco:
                self.bpw = 0
        else:
            self.bpw = 0

        self._set_codes(dt, running, m)

    def _set_codes(self, dt, running, m):
        def after(name, cond, secs):
            self.fault_timer[name] = self.fault_timer.get(name, 0) + dt if cond else 0
            return self.fault_timer[name] >= secs
        f = self.faults
        if "ect_open" in f and self.t > 5:
            self.stored.add(15)
        if "ect_short" in f and self.t > 5:
            self.stored.add(14)
        if "tps_low" in f and running:
            self.stored.add(22)
        if "overcharge" in f and after("v", running, 10):
            self.stored.add(53)
        if "vacuum_leak" in f and after("lean", self.closed_loop and self.blm > 150, 20):
            self.stored.add(44)
        if f & {"rich", "map_high"} and after("rich", self.closed_loop and self.blm < 106, 20):
            self.stored.add(45)
        if "map_high" in f and running and self.t > 20:
            self.stored.add(33)
        if "o2_dead" in f and after("o2", running and self.coolant > 160 and self.run_time > 60, 30):
            self.stored.add(13)
        if "vss" in f and after("vss", running and self.range == "D" and self.rpm > 1200, 5):
            self.stored.add(24)
        if "iac" in f and after("iac", running and self.run_time > 30, 30):
            self.stored.add(35)
        if "knock" in f and after("k", running, 15):
            self.stored.add(43)
        if "tcc" in f and after("tcc", running and m > 45, 20):
            self.stored.add(39)

    # ---- A217 encoding ------------------------------------------------------
    def mode1(self) -> bytes:
        self.step()
        w = [0] * 64                                   # 1-based word index
        prom = self.truck["prom"]
        w[1], w[2] = prom >> 8, prom & 0xFF
        w[3] = (1 if self.o2_ready else 0) | (2 if self.closed_loop else 0)
        drive = self.range not in ("P/N",)
        w[4] = (2 if drive else 0)
        w[5] = _clip(self.iac)
        for code in self.stored:
            word, bit = a217.CODE_TO_BIT[code]
            w[word] |= 1 << bit
        w[11] = _clip(self.iac + (25 if "iac" in self.faults else 0))
        w[15] = _clip((self.coolant_seen + 40) / 1.35)
        w[16] = _clip(self.battery * 10)
        tps_v = 0.0 if "tps_low" in self.faults else 0.48 + self.tps * 0.041
        w[17] = _clip(tps_v * 256 / 5)
        map_reported = self.map + (25 if "map_high" in self.faults and self.running else 0)
        w[18] = _clip(map_reported * 2.71 - 28.06)
        w[19] = _clip(self.o2 / 4.42)
        w[20] = (0x20 if self.pe else 0)
        w[23] = (0x90 if self.running else 0)
        rng_bits = {"P/N": (1, 0, 1), "D": (1, 0, 0), "R": (0, 0, 1)}[self.range]
        w[25] = (rng_bits[0] << 2) | (rng_bits[1] << 3) | (rng_bits[2] << 4)
        w[26] = (0x08 if self.dfco else 0) | (0x80 if self.cl_time > 0 else 0)
        w[27] = _clip(self.baro * 2.71 - 28.06)
        w[29] = (0x80 if self.closed_loop else 0) | (0x40 if self.rich_flag else 0) | (0x02 if self.closed_loop else 0)
        w[30] = 0x40 if self.tcc else 0
        w[31] = 0 if "vss" in self.faults else _clip(self.mph)
        sb, sa = {1: (1, 1), 2: (1, 0), 3: (0, 0), 4: (0, 1)}[self.gear]
        w[32] = sa | (sb << 1) | (0x10 if self.running else 0)
        w[33] = w[16]
        w[34] = _clip(self.rpm / 25)
        refper = int(1310720 / self.rpm) if self.rpm > 25 else 0
        w[35], w[36] = (refper >> 8) & 0xFF, refper & 0xFF
        egr = 0 if not self.running or self.mph < 20 else 35
        w[37] = _clip(egr * 2.56)
        rt = int(self.run_time) if self.running else 0
        w[39], w[40] = (rt >> 8) & 0xFF, rt & 0xFF
        w[41] = _clip(self.desired / 12.5)
        w[42] = _clip(self.tps * 2.56)
        sa_ = int(self.spark * 256 / 90)
        w[45], w[46] = (sa_ >> 8) & 0xFF, sa_ & 0xFF
        w[49] = _clip(self.integ)
        w[51] = int(self.t * 2.6) & 0xFF
        w[54] = 0 if self.mph < 3 else (5 if self.map < 40 else 9)
        w[55] = _clip(self.blm)
        w[56] = _clip(self.knock * 256 / 45)
        bp = int(self.bpw * 65.536)
        w[57], w[58] = (bp >> 8) & 0xFF, bp & 0xFF
        w[59] = w[37]
        w[60] = _clip(egr * 2.56 * (0.95 if egr else 0))
        w[61] = _clip(20 + egr * 1.5)
        w[62] = _clip((30 if self.closed_loop and self.mph > 10 else 0) * 2.56)
        w[63] = _clip((self.mat + 40) / 1.35)
        return bytes(w[1:])

    def clear_codes(self):
        self.stored.clear()
        self.fault_timer.clear()
        self.blm = 128.0                                # clearing also wipes learned fuel


class FakeBridge:
    """Looks like a pyserial port with the Arduino bridge and the truck behind it."""

    def __init__(self, **engine_kw):
        self.engine = Engine(**engine_kw)
        self.rx = bytearray(b"ALDLBRIDGE 1.0 (DEMO)\r\n")
        self.bridging = False
        self.line = b""
        self.host = bytearray()
        self.timeout = 1.0
        self.pending = []                               # (release time, bytes): 8192 baud pacing
        self.busy_until = 0.0

    def _send(self, data, latency=0.008):
        # a byte is 10 bits at 8192 baud = 1.22 ms; the PCM takes a few ms to start answering
        start = max(time.monotonic() + latency, self.busy_until)
        self.busy_until = start + len(data) * 10 / 8192
        self.pending.append((self.busy_until, bytes(data)))

    def _release(self):
        now = time.monotonic()
        while self.pending and self.pending[0][0] <= now:
            self.rx += self.pending.pop(0)[1]

    @property
    def in_waiting(self):
        self._release()
        return len(self.rx)

    def reset_input_buffer(self):
        self._release()
        self.rx.clear()

    def write(self, data: bytes):
        if not self.bridging:
            self.line += data
            while b"\n" in self.line:
                cmd, self.line = self.line.split(b"\n", 1)
                cmd = cmd.strip()
                if cmd == b"PROBE":
                    hi = 100 if self.engine.scenario else 0
                    self.rx += f"IDLE HIGH% {hi}\r\n".encode()
                elif cmd == b"GO":
                    self.bridging = True
                    self.rx += b"OK 8192\r\n"
                else:
                    self.rx += b"ERR\r\n"
            return len(data)
        self.host += data
        self._send(data, latency=0)                     # single-wire line: we hear our own bytes
        while len(self.host) >= 4:
            if self.host[0] != a217.MSG_ID:
                del self.host[0]
                continue
            n = self.host[1] - 0x55
            end = 2 + n + 1
            if len(self.host) < end:
                break
            fr = bytes(self.host[:end])
            del self.host[:end]
            if sum(fr) & 0xFF:
                continue                                # bad checksum: real PCM ignores it
            mode = fr[2]
            if mode == 0x01:
                self._send(a217.frame(0x01, self.engine.mode1()))
            elif mode == 0x0A:
                self.engine.clear_codes()
                self._send(a217.frame(0x0A))
            elif mode == 0x00:
                self._send(a217.frame(0x00))
        return len(data)

    def read(self, n=1):
        self._release()
        out = bytes(self.rx[:n])
        del self.rx[:n]
        if not out:
            time.sleep(0.01)
        return out

    def readline(self):
        if b"\n" in self.rx:
            i = self.rx.index(b"\n") + 1
            out = bytes(self.rx[:i])
            del self.rx[:i]
            return out
        return self.read(len(self.rx))

    def close(self):
        pass
