"""GM data stream A217: 1994-95 PCM with 4L60-E (4.3L VIN Z TBI, 4.3L VIN W CPI, 5.0/5.7 TBI).

Source: GM data stream specification A217 (copy shipped in the aldl-py project,
github.com/PineapplePye/aldl-py, definitions/A217/A217.DS). Applies to both 1995
Sonomas in this repo: Kinger (1GTCS19Z3S8532538) and Queenie (1GTCS14Z2S8537284).

Frame format (8192 baud, 8N1, one bidirectional wire):
    ID  LEN  MODE  [data...]  SUM
    LEN = 0x55 + number of bytes after LEN, not counting SUM  (0x56 = mode only)
    SUM makes the byte total of the whole frame 0 mod 256.
"""

MSG_ID = 0xF4


def checksum(body: bytes) -> int:
    return (-sum(body)) & 0xFF


def frame(mode: int, data: bytes = b"") -> bytes:
    body = bytes([MSG_ID, 0x55 + 1 + len(data), mode]) + data
    return body + bytes([checksum(body)])


REQ_MODE0 = frame(0x00)            # F4 56 00 B6  return to normal
REQ_MODE1 = frame(0x01, b"\x00")   # F4 57 01 00 B4  send the 63-byte data list
REQ_MODE10 = frame(0x0A)           # F4 56 0A AC  clear trouble codes

MODE1_LEN = 63


def find_frame(buf: bytearray, mode: int):
    """Find and remove the first valid frame of this mode from buf. Returns data bytes or None.

    Skips echoes of our own requests and chatter from other modules."""
    i = 0
    while i + 3 < len(buf):
        if buf[i] == MSG_ID and buf[i + 1] >= 0x56 and buf[i + 2] == mode:
            n = buf[i + 1] - 0x55          # bytes from MODE to before SUM
            end = i + 2 + n + 1            # index after SUM
            if end > len(buf):
                return None                # wait for more bytes
            fr = bytes(buf[i:end])
            if sum(fr) & 0xFF == 0:
                data = fr[3:-1]
                # mode 1 request (our own echo) carries 1 byte; the answer carries 63
                if mode != 0x01 or len(data) == MODE1_LEN:
                    del buf[:end]
                    return data
        i += 1
    return None


# ---- decoding -------------------------------------------------------------

def _u16(d, i):
    return (d[i] << 8) | d[i + 1]


def _bit(d, word, bit):
    return (d[word - 1] >> bit) & 1


PRNDL = {(0, 1, 1): "1", (1, 1, 1): "2", (1, 1, 0): "3", (1, 0, 0): "D",
         (1, 0, 1): "P/N", (0, 0, 1): "R"}
SHIFT_GEAR = {(0, 0): 3, (0, 1): 4, (1, 0): 2, (1, 1): 1}  # (shift B, shift A) -> gear

# Columns written to the CSV log, in order. (name, unit)
COLUMNS = [
    ("rpm", "rpm"), ("desired_idle", "rpm"), ("coolant_f", "F"), ("mat_f", "F"),
    ("tps_v", "V"), ("tps_pct", "%"), ("map_kpa", "kPa"), ("baro_kpa", "kPa"),
    ("o2_mv", "mV"), ("closed_loop", ""), ("rich", ""), ("int", "counts"),
    ("blm", "counts"), ("blm_cell", ""), ("iac_steps", "steps"), ("iac_desired", "steps"),
    ("battery_v", "V"), ("mph", "mph"), ("range", ""), ("gear", ""), ("tcc_applied", ""),
    ("spark_deg", "deg"), ("knock_retard", "deg"), ("bpw_ms", "ms"), ("egr_dc", "%"),
    ("egr_desired", "%"), ("egr_actual", "%"), ("purge_dc", "%"), ("run_time_s", "s"),
    ("ac_request", ""), ("brake", ""), ("power_enrich", ""), ("decel_fuel_cut", ""),
    ("o2_ready", ""), ("codes", ""),
]


def decode(d: bytes) -> dict:
    """Turn the 63 Mode 1 data bytes into named values (A217 scaling)."""
    if len(d) != MODE1_LEN:
        raise ValueError(f"expected {MODE1_LEN} bytes, got {len(d)}")
    w = lambda n: d[n - 1]
    refper = _u16(d, 34)  # words 35-36
    rng = (_bit(d, 25, 2), _bit(d, 25, 3), _bit(d, 25, 4))
    shift = (_bit(d, 32, 1), _bit(d, 32, 0))
    return {
        "prom_id": _u16(d, 0),
        "rpm": round(65.536 * 20 / refper * 1000) if refper else 0,
        "desired_idle": round(12.5 * w(41)),
        "coolant_f": round(1.35 * w(15) - 40),
        "mat_f": round(1.35 * w(63) - 40),
        "tps_v": round(w(17) * 5 / 256, 2),
        "tps_pct": round(w(42) / 2.56, 1),
        "map_kpa": round((w(18) + 28.06) / 2.71, 1),
        "baro_kpa": round((w(27) + 28.06) / 2.71, 1),
        "o2_mv": round(4.42 * w(19)),
        "closed_loop": _bit(d, 29, 7),
        "rich": _bit(d, 29, 6),
        "int": w(49),
        "blm": w(55),
        "blm_cell": w(54),
        "iac_steps": w(5),
        "iac_desired": w(11),
        "battery_v": round(w(16) / 10, 1),
        "mph": w(31),
        "range": PRNDL.get(rng, "?"),
        "gear": SHIFT_GEAR[shift],
        "tcc_applied": _bit(d, 30, 6),
        "spark_deg": round(_u16(d, 44) * 90 / 256, 1),
        "knock_retard": round(45 * w(56) / 256, 1),
        "bpw_ms": round(_u16(d, 56) / 65.536, 2),
        "egr_dc": round(w(37) / 2.56, 1),
        "egr_desired": round(w(59) / 2.56, 1),
        "egr_actual": round(w(60) / 2.56, 1),
        "purge_dc": round(w(62) / 2.56, 1),
        "run_time_s": _u16(d, 38),
        "ac_request": _bit(d, 25, 0),
        "brake": _bit(d, 25, 1),
        "power_enrich": _bit(d, 20, 5),
        "decel_fuel_cut": _bit(d, 26, 3),
        "o2_ready": _bit(d, 3, 0),
        "codes": " ".join(str(c) for c in codes_from(d)),
    }


# ---- trouble codes --------------------------------------------------------
# (word, bit) -> (code, A217 name, plain-words meaning). "NOT USED" bits are left out.
CODE_BITS = {
    (6, 7): (13, "Oxygen sensor", "O2 sensor circuit open / not switching"),
    (6, 6): (14, "Coolant sensor high temperature", "coolant sensor reads too hot (shorted)"),
    (6, 5): (15, "Coolant sensor low temperature", "coolant sensor reads too cold (open)"),
    (6, 4): (16, "Vehicle speed sensor (2002 PPM)", "speed sensor signal failure"),
    (6, 0): (21, "Throttle position high", "TPS voltage too high"),
    (7, 7): (22, "Throttle position low", "TPS voltage too low"),
    (7, 6): (23, "MAT sensor low", "intake air temp sensor reads too cold (open)"),
    (7, 5): (24, "Vehicle speed sensor", "no speed signal while driving"),
    (7, 4): (25, "MAT sensor high", "intake air temp sensor reads too hot (shorted)"),
    (7, 1): (28, "Pressure switch manifold", "transmission range pressure switch"),
    (8, 7): (31, "Governor failure", "governor fault"),
    (8, 6): (32, "EGR failure", "EGR system"),
    (8, 5): (33, "MAP sensor high", "MAP signal too high (vacuum leak / sensor)"),
    (8, 4): (34, "MAP sensor low", "MAP signal too low"),
    (8, 3): (35, "IAC failure", "idle air control not holding idle"),
    (8, 2): (36, "IAC throttle kicker failure", "throttle kicker"),
    (8, 1): (37, "Brake on", "brake switch stuck on"),
    (8, 0): (38, "Brake off", "brake switch stuck off"),
    (9, 7): (39, "TCC off", "torque converter clutch not engaging"),
    (9, 6): (41, "1X cam pulse sensor", "cam reference signal"),
    (9, 5): (42, "EST monitor", "ignition timing control circuit"),
    (9, 4): (43, "ESC failure", "knock sensor / spark control"),
    (9, 3): (44, "Oxygen sensor lean", "running lean (vacuum leak, weak fuel pressure)"),
    (9, 2): (45, "Oxygen sensor rich", "running rich (leaking injector, high pressure)"),
    (9, 1): (46, "VATS failure", "anti-theft key system"),
    (10, 5): (51, "PROM error", "PCM calibration chip"),
    (10, 4): (52, "System voltage high (long test)", "charging voltage too high"),
    (10, 3): (53, "System voltage high", "charging voltage too high"),
    (10, 2): (54, "Fuel pump relay malfunction", "fuel pump relay / circuit"),
    (10, 1): (55, "ADU error", "PCM internal A/D"),
}
CODE_TO_BIT = {v[0]: k for k, v in CODE_BITS.items()}


def codes_from(d: bytes):
    return sorted(code for (word, bit), (code, _, _) in CODE_BITS.items() if (d[word - 1] >> bit) & 1)


def describe(code: int) -> str:
    for (c, name, plain) in CODE_BITS.values():
        if c == code:
            return f"Code {c}: {name} ({plain})"
    return f"Code {code}: not in the A217 list"
