"""Stand-ins for NOAA's answers about the sea, in their own formats."""
import struct
from datetime import UTC, datetime

# Feet above the tide at La Jolla every half hour for 180 hours, as forecast at noon UTC on December 29, 2026.
ABOVE = """0.05 0.48 0.90 0.87 0.84
0.87 0.91 0.95 0.99 1.07 1.12 1.15 1.18 1.17 1.20 1.18 1.18
1.20 1.19 1.11 1.05 1.00 0.97 0.93 0.91 0.89 0.84 0.78 0.76
0.80 0.84 0.86 0.90 0.95 1.04 1.10 1.14 1.20 1.20 1.18 1.20
1.20 1.18 1.13 1.03 0.98 0.88 0.79 0.75 0.72 0.76 0.75 0.69
0.71 0.76 0.79 0.85 0.88 0.94 0.96 1.01 1.02 1.02 1.06 1.01
1.01 1.00 0.92 0.85 0.78 0.77 0.80 0.78 0.77 0.73 0.70 0.71
0.75 0.79 0.84 0.93 0.94 1.03 1.06 1.10 1.16 1.17 1.20 1.16
1.13 1.11 1.08 1.02 0.95 0.87 0.85 0.81 0.81 0.79 0.76 0.77
0.80 0.85 0.90 0.95 1.02 1.05 1.12 1.12 1.17 1.19 1.19 1.20
1.19 1.17 1.15 1.12 1.07 1.03 0.97 1.00 0.95 0.95 0.95 0.93
0.95 1.00 1.05 1.12 1.14 1.18 1.23 1.27 1.30 1.33 1.38 1.36
1.33 1.32 1.32 1.25 1.16 1.14 1.13 1.13 1.11 1.09 1.12 1.16
1.17 1.19 1.26 1.33 1.39 1.40 1.44 1.51 1.60 1.67 1.63 1.64
1.71 1.75 1.67 1.53 1.52 1.53 1.53 1.54 1.47 1.41 1.38 1.37
1.40 1.46 1.50 1.50 1.57 1.59 1.64 1.66 1.65 1.72 1.71 1.75
1.71 1.67 1.68 1.56 1.45 1.33 1.30 1.30 1.27 1.24 1.18 1.14
1.14 1.15 1.15 1.16 1.22 1.27 1.27 1.28 1.26 1.26 1.27 1.27
1.25 1.23 1.19 1.05 0.95 0.93 0.93 0.94 0.90 0.84 0.80 0.78
0.79 0.82 0.86 0.93 0.97 1.00 1.03 1.03 1.07 1.10 1.11 1.12
1.12 1.12 1.09 1.00 0.95 0.86 0.81 0.82 0.81 0.80 0.73 0.73
0.75 0.76 0.77 0.82 0.89 0.91 0.91 0.89 0.91 0.95 1.00 1.02
1.04 1.05 1.02 1.00 0.90 0.83 0.82 0.82 0.82 0.74 0.68 0.69
0.72 0.75 0.78 0.84 0.94 1.01 1.03 1.05 1.08 1.07 1.12 1.12
1.13 1.12 1.05 1.01 0.93 0.88 0.85 0.82 0.80 0.81 0.81 0.80
0.78 0.78 0.84 0.89 0.95 0.98 0.98 0.99 1.00 1.03 1.05 1.06
1.06 1.07 1.07 1.03 0.98 0.93 0.90 0.85 0.83 0.79 0.77 0.77
0.78 0.80 0.82 0.88 0.95 1.01 1.07 1.09 1.10 1.10 1.11 1.12
1.10 1.06 1.00 0.95 0.93 0.89 0.84 0.81 0.78 0.77 0.75 0.73
0.74 0.76 0.78 0.81 0.82 0.85 0.86 0.92 0.96 0.98 1.01 1.01
1.01 1.01 0.99 0.96 0.91 0.87 0.83 0.75"""
ROWS = [row.split() for row in ABOVE.split("\n")]


def shef(run, faulty=False, storm=False):
    """The file for all gauges, here three. The one at La Jolla may be faulty, or alone in a storm."""
    when = datetime.fromtimestamp(run, UTC)
    out = [":SHEF ENCODED 30 MINUTE WATER LEVEL MODEL GUIDANCE", ":TIME ZONE IS UTC"]
    for code, more in (("SDBC1", 1), ("LJAC1", 0), ("OHBC1", 2)):
        head = f".E {code} {when:%Y%m%d} Z DH{when:%H}00/DC{when:%m%d%H}00/HMIFC/DIN30/"
        for i, row in enumerate(ROWS):
            start = head if not i else f".E{i}  "
            hours = [0 if not i else (5 + (i - 1) * 12 + j) / 2 for j in range(len(row))]
            extra = [2.0 * max(0.0, 1 - h / 36) if code == "LJAC1" and (faulty or storm) else 0.0 for h in hours]
            out.append(start + "/".join(f"{float(v) + more + e:9.2f}" for v, e in zip(row, extra, strict=True)))
    return "\n".join(out) + "\n"


def water(latitude=32.874, longitude=-117.273, drop=2.0):
    """The temperature at one place: three days that end colder."""
    arrays = [("Float64 lat_rho[station = 1]", "d", [latitude]), ("Float64 lon_rho[station = 1]", "d", [longitude]),
              ("Float32 temp[ocean_time = 25][station = 1][s_rho = 1]", "f", [20.0 - drop * i / 24 for i in range(25)])]
    head = "Dataset {\n" + "".join(f"    {name};\n" for name, _, _ in arrays) + "} NOAA/WCOFS/x.nc;\n"
    body = b"".join(struct.pack(f">II{len(v)}{kind}", len(v), len(v), *v) for _, kind, v in arrays)
    return head.encode() + b"\nData:\n" + body
