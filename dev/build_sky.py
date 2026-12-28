"""Packs the stars and constellation lines into the cards. Run from the repository root.

mkdir -p /tmp/cel && (cd /tmp/cel && npm pack d3-celestial@0.7.35 && tar xzf *.tgz)
python dev/build_sky.py /tmp/cel/package/data

Places are turned from the year 2000 to 2030 and kept to a tenth of a degree, three characters
in base 36 each. Stars are down to magnitude 4.5, in groups by brightness.
"""
import json
import pathlib
import re
import sys
from math import degrees, radians

import ephem

data = pathlib.Path(sys.argv[1])
CARD = pathlib.Path("custom_components/earth_universe/www/earth-universe-cards.js")
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"
SIZES = (0.5, 1.5, 2.5, 3.5, 4.5)


def read(name):
    return json.loads((data / name).read_text())["features"]


def digits(number):
    out = ""
    for _ in range(3):
        number, last = divmod(number, 36)
        out = DIGITS[last] + out
    return out


def pack(ra, dec):
    then = ephem.Equatorial(radians(ra % 360), radians(dec), epoch="2000")
    now = ephem.Equatorial(then, epoch="2030")
    return digits(round(degrees(now.ra) * 10) % 3600) + digits(round((degrees(now.dec) + 90) * 10))


stars = [""] * len(SIZES)
for star in sorted(read("stars.6.json"), key=lambda s: s["properties"]["mag"]):
    size = next((i for i, m in enumerate(SIZES) if star["properties"]["mag"] <= m), None)
    if size is not None:
        stars[size] += pack(*star["geometry"]["coordinates"])

names = read("constellations.json")
shapes = []
# Two parts of Serpens: in the same order in both files.
used = set()
for shape in read("constellations.lines.json"):
    i = next(i for i, c in enumerate(names) if c["id"] == shape["id"] and i not in used)
    used.add(i)
    label = names[i]
    shapes.append((int(shape["properties"]["rank"]), label["properties"]["la"], pack(*label["geometry"]["coordinates"]),
                   " ".join("".join(pack(*p) for p in part) for part in shape["geometry"]["coordinates"])))
shapes.sort(key=lambda s: s[0])
assert len({s[1] for s in shapes}) == 88, len({s[1] for s in shapes})

block = "// Packed by dev/build_sky.py from d3-celestial, (c) 2015 Olaf Frohn, BSD 3-Clause: see data/LICENSES.md.\n"
block += "const STARS = [\n" + "".join(f"  '{s}',\n" for s in stars) + "];\n"
block += "const CONSTELLATIONS = [\n" + "".join(f"  '{n}|{at}|{lines}',\n" for _, n, at, lines in shapes) + "];\n"
card = CARD.read_text()
new, count = re.subn(r"(// <sky data>\n).*(// </sky data>)", lambda m: m[1] + block + m[2], card, flags=re.S)
assert count == 1
CARD.write_text(new)
print([len(s) // 6 for s in stars], len(shapes), "constellations,", len(block), "bytes")
