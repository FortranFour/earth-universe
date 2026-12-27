"""Tidal currents: how fast the water runs, and when it turns.

Speeds are in knots along the channel, positive on the flood (coming in) and negative
on the ebb (going out). As with the tides, everything is worked out from constants.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field

from .tides import Waves, distance_km, read_stations, zero

FILE = "currents.jsonl.gz"
SLACK, FLOOD, EBB = "slack", "flood", "ebb"
# Peaks weaker than this, in knots, are not worth a mark of their own.
WEAK = 0.05


@dataclass(slots=True)
class CurrentStation:
    """One place with current predictions."""

    id: str
    name: str
    place: str
    distance: float
    source: str
    credit: str
    flood: int | None
    ebb: int | None
    mean: float
    waves: list[tuple[int, float, float]] = field(repr=False)
    # A secondary station: minutes for the slack before the flood, the flood, the slack
    # before the ebb and the ebb, then the share of the flood's and the ebb's speed.
    offsets: tuple[float, float, float, float, float, float] | None = None


@dataclass(slots=True)
class Moment:
    """A slack, or the strongest flood or ebb."""

    time: float
    speed: float
    kind: str


def load_current(
    latitude: float, longitude: float, station_id: str | None = None, within: float | None = None
) -> CurrentStation | None:
    """The station asked for, or the closest one; none if that is too far away."""
    credits, rows = read_stations(FILE)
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
    h = base["h"]
    source, _, _, credit = credits[row["c"]]
    return CurrentStation(
        id=row["i"], name=row["n"], place=row["p"],
        distance=distance_km(latitude, longitude, row["y"], row["x"]),
        source=source, credit=credit, flood=row["f"], ebb=row["e"], mean=base["z"],
        waves=[(h[i], h[i + 1] / 1e4, h[i + 2] / 10) for i in range(0, len(h), 3)],
        offsets=tuple(row["o"]) if "o" in row else None,
    )


class CurrentModel:
    """The current at one station, for a span of a few days."""

    def __init__(self, station: CurrentStation, start: float, end: float) -> None:
        self.station = station
        self.start = start
        self.end = end
        self._sum = Waves(station.source, station.waves, station.mean, (start + end) / 2)
        margin = 1.6 * 86400
        reference = self._moments(start - margin, end + margin)
        if station.offsets is not None:
            # Move each slack and peak, keeping their order.
            before_flood, flood, before_ebb, ebb, flood_share, ebb_share = station.offsets
            pairs = []
            for i, moment in enumerate(reference):
                following = next((m.kind for m in reference[i + 1 :] if m.kind != SLACK), None)
                if moment.kind == FLOOD:
                    late, share = flood, flood_share
                elif moment.kind == EBB:
                    late, share = ebb, ebb_share
                else:
                    late, share = (before_flood if following == FLOOD else before_ebb), 0.0
                time = moment.time + 60 * late
                if pairs and time <= pairs[-1][1].time:
                    continue
                pairs.append((moment, Moment(time, moment.speed * share, moment.kind)))
            self._reference = [a for a, _ in pairs]
            self._moved = [b for _, b in pairs]
            self._times = [m.time for m in self._moved]
            reference = self._moved
        self.moments = [m for m in reference if start <= m.time <= end]

    def _moments(self, start: float, end: float) -> list[Moment]:
        """Peaks from the turns of the curve, and slacks where it crosses zero."""
        turns = self._sum.turns(start, end, WEAK)
        found: list[Moment] = []
        for before, turn in zip([None, *turns], turns, strict=False):
            if before is not None and before.height * turn.height < 0:
                found.append(Moment(zero(self._sum.value, before.time, turn.time), 0.0, SLACK))
            # A dip during the flood that never reaches the ebb is not a peak.
            if (turn.height > 0) == turn.high:
                found.append(Moment(turn.time, turn.height, FLOOD if turn.high else EBB))
        return found

    def speed(self, when: float) -> float:
        """Knots; the flood is positive."""
        if self.station.offsets is None:
            return self._sum.value(when)
        i = min(max(bisect_right(self._times, when) - 1, 0), len(self._moved) - 2)
        a, b = self._moved[i], self._moved[i + 1]
        ra, rb = self._reference[i], self._reference[i + 1]
        part = min(1.0, max(0.0, (when - a.time) / (b.time - a.time)))
        raw = self._sum.value(ra.time + part * (rb.time - ra.time))
        return raw * (self.station.offsets[4] if raw > 0 else self.station.offsets[5])
