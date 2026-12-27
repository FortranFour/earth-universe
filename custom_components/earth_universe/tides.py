"""Tides from harmonic constants: the station list and the prediction.

The waves and their nodal corrections follow the IHO constituent list. The list of
waves and the stations are packed by dev/build_stations.mjs from the Neaps tide
database. Nothing here talks to the network or to Home Assistant.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import UTC, datetime
import gzip
import json
from math import asin, atan2, cos, floor, hypot, radians, sin, sqrt
from pathlib import Path
from typing import Any

DATA = Path(__file__).parent / "data"
HOUR = 3600.0
SCAN = 600.0
# Two small waves for which NOAA uses another correction than the IHO list.
NOAA_PARTS = {"M1": [["O1", 1]], "L2": [["M2", 1]]}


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


def _rows() -> tuple[list[list[Any]], list[dict[str, Any]]]:
    with gzip.open(DATA / "stations.jsonl.gz", "rt", encoding="utf-8") as lines:
        credits = json.loads(next(lines))["credits"]
        return credits, [json.loads(line) for line in lines]


def nearby(latitude: float, longitude: float, limit: int = 25) -> list[dict[str, Any]]:
    """The closest stations, nearest first."""
    _, rows = _rows()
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
    credits, rows = _rows()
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


@dataclass(slots=True)
class Turn:
    """A high or a low."""

    time: float
    height: float
    high: bool


class TideModel:
    """Heights and turns at one station, for a span of a few days."""

    def __init__(self, station: Station, start: float, end: float) -> None:
        self.station = station
        self.start = start
        self.end = end
        table = json.loads((DATA / "waves.json").read_text(encoding="utf-8"))
        # The slow corrections barely move in a few days, so the middle will do. NOAA
        # holds them at their mid-year value, and its constants expect the same here.
        self._origin = (start + end) / 2
        arguments = _arguments(self._origin)
        noaa = station.source.startswith("US National Oceanic")
        middle = datetime.fromtimestamp(self._origin, UTC).year
        nodal = _nodal(datetime(middle, 7, 2, tzinfo=UTC).timestamp() if noaa else self._origin)
        self._waves: list[tuple[float, float, float]] = []
        for index, amplitude, lag in station.waves:
            wave, speed, numbers, parts = table[index]
            if noaa and wave in NOAA_PARTS:
                parts = NOAA_PARTS[wave]
            if noaa and wave == "M3":
                numbers = [*numbers[:6], 0]
            factor = 1.0
            shift = 0.0
            for name, power in parts:
                f, u = nodal[name]
                factor *= f ** abs(power)
                shift += power * u
            angle = sum(a * b for a, b in zip(numbers, arguments, strict=True)) + shift - lag
            self._waves.append((amplitude * factor, radians(speed) / HOUR, radians(angle % 360.0)))
        margin = 1.6 * 86400
        self._reference = self._turns(start - margin, end + margin)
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

    def _raw(self, when: float) -> float:
        t = when - self._origin
        return self.station.mean + sum(a * cos(w * t + p) for a, w, p in self._waves)

    def _slope(self, when: float) -> float:
        t = when - self._origin
        return -sum(a * w * sin(w * t + p) for a, w, p in self._waves)

    def _turns(self, start: float, end: float) -> list[Turn]:
        found: list[Turn] = []
        before = self._slope(start)
        at = start
        while at < end:
            after = self._slope(at + SCAN)
            if before == 0 or before * after < 0:
                a, b, fa = at, at + SCAN, before
                for _ in range(10):
                    middle = (a + b) / 2
                    fm = self._slope(middle)
                    if fa * fm <= 0:
                        b = middle
                    else:
                        a, fa = middle, fm
                when = (a + b) / 2
                found.append(Turn(when, self._raw(when), before > 0))
            before = after
            at += SCAN
        # A wiggle of under a centimetre is not a tide.
        index = 0
        while index + 1 < len(found):
            if abs(found[index].height - found[index + 1].height) < 0.01:
                del found[index : index + 2]
                index = max(0, index - 1)
            else:
                index += 1
        return [
            t for i, t in enumerate(found)
            if i == 0 or t.high != found[i - 1].high
        ]

    def height(self, when: float) -> float:
        """Metres above the station's datum."""
        if self.station.offsets is None:
            return self._raw(when)
        # Between two moved turns, keep the shape of the reference station's curve.
        i = min(max(bisect_right(self._times, when) - 1, 0), len(self._moved) - 2)
        a, b = self._moved[i], self._moved[i + 1]
        ra, rb = self._reference[i], self._reference[i + 1]
        part = min(1.0, max(0.0, (when - a.time) / (b.time - a.time))) if b.time > a.time else 0.0
        level = self._raw(ra.time + part * (rb.time - ra.time))
        span = rb.height - ra.height
        return a.height + ((level - ra.height) / span if span else part) * (b.height - a.height)
