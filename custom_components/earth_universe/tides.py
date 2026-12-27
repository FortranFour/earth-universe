"""Tides from harmonic constants: the station list and the prediction.

The waves and their nodal corrections follow the IHO constituent list. The list of
waves and the stations are packed by dev/build_stations.mjs from the Neaps tide
database. Nothing here talks to the network or to Home Assistant.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
import gzip
import json
from math import acos, asin, atan, atan2, cos, floor, hypot, radians, sin, sqrt, tan
from pathlib import Path
from typing import Any

DATA = Path(__file__).parent / "data"
HOUR = 3600.0
SCAN = 600.0
# Where NOAA's constants expect something else than the IHO list: the corrections of the
# wave (none: as listed) and quarter turns to add. Found by fitting NOAA's own hourly
# predictions for 2027 at Anchorage, which uses 120 waves.
NOAA_RULES: dict[str, tuple[list[list[Any]] | None, int]] = {
    "M3": (None, 2),
    "ML4": (None, 2),
    "3KM5": (None, 2),
    "MP1": (None, -1),
    "MSK5": (None, -1),
    "3MS2": ([["M2", 2], ["L2", 1]], 2),
    "4MS6": ([["M2", 3], ["L2", 1]], 2),
    "2Mnu6": ([["M2", 2], ["L2", 1]], 2),
    "3MNS6": ([["M2", 3], ["L2", 1]], 2),
    "3Mnu8": ([["M2", 3], ["L2", 1]], 2),
}


@dataclass(slots=True)
class Station:
    """One place with tide predictions. Heights are in metres."""

    id: str
    name: str
    place: str
    latitude: float
    longitude: float
    datum: str
    source: str
    license: str
    free: bool
    credit: str
    distance: float
    # Height of mean sea level above the datum, then (wave, amplitude, phase).
    mean: float
    waves: list[tuple[int, float, float]] = field(repr=False)
    # A secondary station: minutes and heights to apply to the highs and lows of
    # its reference station.
    offsets: tuple[float, float, float, float, bool] | None = None


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Along the ground."""
    a = radians(lat1)
    b = radians(lat2)
    h = sin((b - a) / 2) ** 2 + cos(a) * cos(b) * sin(radians(lon2 - lon1) / 2) ** 2
    return 12742.0 * asin(min(1.0, sqrt(h)))


def read_stations(file: str = "stations.jsonl.gz") -> tuple[list[list[Any]], list[dict[str, Any]]]:
    """Who the data comes from, and the stations as they were packed."""
    with gzip.open(DATA / file, "rt", encoding="utf-8") as lines:
        credits = json.loads(next(lines))["credits"]
        return credits, [json.loads(line) for line in lines]


def nearby(
    latitude: float, longitude: float, limit: int = 25, file: str = "stations.jsonl.gz"
) -> list[dict[str, Any]]:
    """The closest stations, nearest first."""
    _, rows = read_stations(file)
    found = [
        {"id": r["i"], "name": r["n"], "place": r["p"], "km": distance_km(latitude, longitude, r["y"], r["x"])}
        for r in rows
    ]
    found.sort(key=lambda item: item["km"])
    return found[:limit]


def load_station(
    latitude: float, longitude: float, station_id: str | None = None, within: float | None = None
) -> Station | None:
    """The station asked for, or the closest one; none if that is too far away."""
    credits, rows = read_stations()
    by_id = {r["i"]: r for r in rows}
    if station_id:
        row = by_id.get(station_id)
    else:
        row = min(rows, key=lambda r: distance_km(latitude, longitude, r["y"], r["x"]))
        if within is not None and distance_km(latitude, longitude, row["y"], row["x"]) > within:
            row = None
    if row is None:
        return None
    base = by_id[row["r"]] if "r" in row else row
    source, terms, free, credit = credits[row["c"]]
    h = base["h"]
    return Station(
        id=row["i"], name=row["n"], place=row["p"], latitude=row["y"], longitude=row["x"],
        datum=row["d"], source=source, license=terms, free=free, credit=credit,
        distance=distance_km(latitude, longitude, row["y"], row["x"]), mean=base["z"],
        waves=[(h[i], h[i + 1] / 1e4, h[i + 2] / 10) for i in range(0, len(h), 3)],
        offsets=(*row["o"][:4], bool(row["o"][4])) if "o" in row else None,
    )


# -- the astronomy behind the waves -------------------------------------------------


def _polynomial(t: float, *terms: float) -> float:
    total = 0.0
    for term in reversed(terms):
        total = total * t + term
    return total


def _arguments(when: float) -> tuple[float, ...]:
    """Mean longitudes, in degrees: tau (hour angle), s, h, p, -N, p', 90."""
    days = when / 86400.0 + 2440587.5
    t = (days - 2451545.0) / 36525.0
    s = _polynomial(t, 218.3164591, 481267.88134236, -0.0013268, 1 / 538841 - 1 / 65194e3)
    h = _polynomial(t, 280.46645, 36000.76983, 3032e-7)
    p = _polynomial(t, 83.353243, 4069.0137111, -0.0103238, -1 / 80053, 1 / 18999e3)
    n = _polynomial(t, 125.044555, -1934.1361849, 0.0020762, 1 / 467410, -1 / 60616e3)
    pp = _polynomial(t, 282.93735, 1.71946, 459.1e-6, 48e-8)
    hour = (days - floor(days)) * 360.0
    return (hour + h - s, s, h, p, -n, pp, 90.0)


def _nodal(when: float) -> dict[str, tuple[float, float]]:
    """Slow changes in height (f) and timing (u, degrees) of the basic waves."""
    _, _, _, p, minus_n, pp, _ = (radians(x % 360.0) for x in _arguments(when))
    n = -minus_n

    def split(sines: float, cosines: float) -> tuple[float, float]:
        return hypot(sines, cosines), atan2(sines, cosines) * 57.29577951308232

    m2 = 1.0007 - 0.0373 * cos(n) + 0.0002 * cos(2 * n)
    xi = split(-0.439 * sin(n), 1 + 0.439 * cos(n))
    m1 = split(sin(p) + 0.2 * sin(p - n), 2 * (cos(p) + 0.2 * cos(p - n)))
    return {
        "Mm": (1 - 0.1311 * cos(n) + 0.0538 * cos(2 * p) + 0.0205 * cos(2 * p - n), 0.0),
        "Mf": (1.084 + 0.415 * cos(n) + 0.039 * cos(2 * n), -23.7 * sin(n) + 2.7 * sin(2 * n) - 0.4 * sin(3 * n)),
        "O1": (1.0176 + 0.1871 * cos(n) - 0.0147 * cos(2 * n), 10.8 * sin(n) - 1.34 * sin(2 * n) + 0.19 * sin(3 * n)),
        "K1": (1.006 + 0.115 * cos(n) - 0.0088 * cos(2 * n) + 0.0006 * cos(3 * n),
               -8.86 * sin(n) + 0.68 * sin(2 * n) - 0.07 * sin(3 * n)),
        "J1": (1.1029 + 0.1676 * cos(n) - 0.017 * cos(2 * n) + 0.0016 * cos(3 * n),
               -12.94 * sin(n) + 1.34 * sin(2 * n) - 0.19 * sin(3 * n)),
        "M2": (m2, -2.14 * sin(n)),
        "K2": (1.0246 + 0.2863 * cos(n) + 0.0083 * cos(2 * n) - 0.0015 * cos(3 * n),
               -17.74 * sin(n) + 0.68 * sin(2 * n) - 0.04 * sin(3 * n)),
        "M3": (m2**1.5, -3.21 * sin(n)),
        "M1B": split(2.783 * sin(2 * p) + 0.558 * sin(2 * p - n) + 0.184 * sin(n),
                     1 + 2.783 * cos(2 * p) + 0.558 * cos(2 * p - n) + 0.184 * cos(n)),
        "M1": m1,
        "M1C": m1,
        "M1A": split(-0.3593 * sin(2 * p) - 0.2 * sin(n) - 0.066 * sin(2 * p - n),
                     1 + 0.3593 * cos(2 * p) + 0.2 * cos(n) + 0.066 * cos(2 * p - n)),
        "L2": split(
            -0.2505 * sin(2 * p) - 0.1102 * sin(2 * p - n) - 0.0156 * sin(2 * p - 2 * n) - 0.037 * sin(n),
            1 - 0.2505 * cos(2 * p) - 0.1102 * cos(2 * p - n) - 0.0156 * cos(2 * p - 2 * n) - 0.037 * cos(n)),
        "gamma2": split(0.147 * sin(2 * (n - p)), 1 + 0.147 * cos(2 * (n - p))),
        "alpha2": split(-0.0446 * sin(p - pp), 1 - 0.0446 * cos(p - pp)),
        "delta2": split(0.477 * sin(n), 1 - 0.477 * cos(n)),
        "xi2": xi,
        "eta2": xi,
    }


def _noaa_m1(year: int) -> tuple[float, float]:
    """NOAA's M1, after Schureman: its lunar perigee stays where it was on 1 January, and
    the rest of the correction where it is in mid-year."""
    _, _, _, perigee, minus_n, _, _ = _arguments(datetime(year, 7, 2, tzinfo=UTC).timestamp())
    n = radians((-minus_n + 180) % 360 - 180)
    tilt, orbit = radians(23.452), radians(5.145)
    angle = acos(cos(orbit) * cos(tilt) - sin(orbit) * sin(tilt) * cos(n))
    one = atan(cos((tilt - orbit) / 2) / cos((tilt + orbit) / 2) * tan(n / 2))
    two = atan(sin((tilt - orbit) / 2) / sin((tilt + orbit) / 2) * tan(n / 2))
    xi = n - one - two
    nu = one - two
    p = radians(perigee) - xi
    half = cos(angle / 2) ** 2
    size = sin(angle) * half / 0.3800
    size *= sqrt(0.25 + 1.5 * cos(angle) * cos(2 * p) / half + 2.25 * cos(angle) ** 2 / half**2)
    q = atan2((5 * cos(angle) - 1) * sin(p), (7 * cos(angle) + 1) * cos(p))
    start = _arguments(datetime(year, 1, 1, tzinfo=UTC).timestamp())[3]
    return size, (xi - nu + q) * 57.29577951308232 - start


@dataclass(slots=True)
class Turn:
    """A high or a low."""

    time: float
    height: float
    high: bool


class Waves:
    """The sum of a station's waves around one moment, for a span of a few days."""

    def __init__(self, source: str, waves: list[tuple[int, float, float]], mean: float, origin: float) -> None:
        self.mean = mean
        self.origin = origin
        table = json.loads((DATA / "waves.json").read_text(encoding="utf-8"))
        # The slow corrections barely move in a few days, so the middle will do. NOAA
        # holds them at their mid-year value, and its constants expect the same here.
        arguments = _arguments(origin)
        noaa = source.startswith("US National Oceanic")
        middle = datetime.fromtimestamp(origin, UTC).year
        nodal = _nodal(datetime(middle, 7, 2, tzinfo=UTC).timestamp() if noaa else origin)
        self._waves: list[tuple[float, float, float]] = []
        for index, amplitude, lag in waves:
            wave, speed, numbers, parts = table[index]
            factor = 1.0
            shift = 0.0
            if noaa and wave == "M1":
                factor, shift = _noaa_m1(middle)
                parts = []
            elif noaa and wave in NOAA_RULES:
                other, quarters = NOAA_RULES[wave]
                parts = parts if other is None else other
                shift = 90.0 * quarters
            for name, power in parts:
                f, u = nodal[name]
                factor *= f ** abs(power)
                shift += power * u
            angle = sum(a * b for a, b in zip(numbers, arguments, strict=True)) + shift - lag
            self._waves.append((amplitude * factor, radians(speed) / HOUR, radians(angle % 360.0)))

    def value(self, when: float) -> float:
        """The sum itself."""
        t = when - self.origin
        return self.mean + sum(a * cos(w * t + p) for a, w, p in self._waves)

    def slope(self, when: float) -> float:
        """How fast it changes, per second."""
        t = when - self.origin
        return -sum(a * w * sin(w * t + p) for a, w, p in self._waves)

    def turns(self, start: float, end: float, least: float) -> list[Turn]:
        """Highs and lows, leaving out wiggles smaller than the least."""
        found: list[Turn] = []
        before = self.slope(start)
        at = start
        while at < end:
            after = self.slope(at + SCAN)
            if before == 0 or before * after < 0:
                when = zero(self.slope, at, at + SCAN)
                found.append(Turn(when, self.value(when), before > 0))
            before = after
            at += SCAN
        index = 0
        while index + 1 < len(found):
            if abs(found[index].height - found[index + 1].height) < least:
                del found[index : index + 2]
                index = max(0, index - 1)
            else:
                index += 1
        return [t for i, t in enumerate(found) if i == 0 or t.high != found[i - 1].high]


def zero(f: Callable[[float], float], a: float, b: float) -> float:
    """Where f crosses zero between a and b, to within a second or so."""
    fa = f(a)
    for _ in range(12):
        middle = (a + b) / 2
        fm = f(middle)
        if fa * fm <= 0:
            b = middle
        else:
            a, fa = middle, fm
    return (a + b) / 2


class TideModel:
    """Heights and turns at one station, for a span of a few days."""

    def __init__(self, station: Station, start: float, end: float) -> None:
        self.station = station
        self.start = start
        self.end = end
        self._sum = Waves(station.source, station.waves, station.mean, (start + end) / 2)
        margin = 1.6 * 86400
        # A wiggle of under a centimetre is not a tide.
        self._reference = self._sum.turns(start - margin, end + margin, 0.01)
        if station.offsets is None:
            self.turns = [t for t in self._reference if start <= t.time <= end]
            return
        late_high, late_low, high, low, fixed = station.offsets
        moved = [
            Turn(
                t.time + 60 * (late_high if t.high else late_low),
                t.height + (high if t.high else low) if fixed else t.height * (high if t.high else low),
                t.high,
            )
            for t in self._reference
        ]
        self._moved = moved
        self._times = [t.time for t in moved]
        self.turns = [t for t in moved if start <= t.time <= end]

    def lowest_lows(self, share: float = 0.15) -> list[Turn]:
        """The lowest lows of the span; none where the tide hardly moves."""
        lows = sorted((t for t in self.turns if not t.high), key=lambda t: t.height)
        if not lows or max(t.height for t in self.turns) - lows[0].height < 1.0:
            return []
        limit = lows[max(0, int(len(lows) * share) - 1)].height
        return [t for t in self.turns if not t.high and t.height <= limit]

    def height(self, when: float) -> float:
        """Metres above the station's datum."""
        if self.station.offsets is None:
            return self._sum.value(when)
        # Between two moved turns, keep the shape of the reference station's curve.
        i = min(max(bisect_right(self._times, when) - 1, 0), len(self._moved) - 2)
        a, b = self._moved[i], self._moved[i + 1]
        ra, rb = self._reference[i], self._reference[i + 1]
        part = min(1.0, max(0.0, (when - a.time) / (b.time - a.time))) if b.time > a.time else 0.0
        level = self._sum.value(ra.time + part * (rb.time - ra.time))
        span = rb.height - ra.height
        return a.height + ((level - ra.height) / span if span else part) * (b.height - a.height)
