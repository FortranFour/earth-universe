"""What solar panels will make, learned from what they made lately.

There is nothing to fill in about the panels. For each hour of the day, the last two
weeks say how much of a clear sky's sunlight ends up as electricity. That takes in
their size, slope and direction, and the shade of trees and houses at that hour."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from .sun import cloud_factor, solar_power

HOUR = 3600.0
# Days to learn from, and which of them to go by, from the poorest to the sunniest.
LEARN_DAYS = 14
SHARE = 0.6
# Fewer days than this say too little.
FEWEST = 3


class Panels:
    """The panels as they have been lately."""

    def __init__(self, altitude: Callable[[float], float], made: Iterable[tuple[float, float]]) -> None:
        """From the energy made in past hours: when each began, and kWh."""
        self._altitude = altitude
        found: dict[int, list[float]] = {}
        for start, energy in made:
            clear = self.sunlight(start)
            if clear > 0.02:
                found.setdefault(self._hour(start), []).append(max(0.0, energy) / clear)
        # By the hour in UTC, so that a change of the clocks does not matter.
        self.share = {
            hour: sorted(shares)[int(SHARE * len(shares))] for hour, shares in found.items() if len(shares) >= FEWEST
        }
        self.days = max((len(shares) for shares in found.values()), default=0)

    @staticmethod
    def _hour(when: float) -> int:
        return int(when // HOUR) % 24

    def sunlight(self, start: float) -> float:
        """Clear-sky sunlight on flat ground in the hour from then, in kWh per square metre."""
        return sum(solar_power(self._altitude(start + (i + 0.5) * HOUR / 6)) for i in range(6)) / 6000

    def energy(self, start: float, cover: float | None) -> float:
        """kWh in the hour from then, under so much cloud."""
        clear = self.share.get(self._hour(start), 0.0) * self.sunlight(start)
        return clear if cover is None else clear * cloud_factor(cover)[1]

    def power(self, when: float, cover: float | None) -> float:
        """Watts at one moment."""
        # Between the middles of two hours, somewhere between their shares.
        before = when - HOUR / 2
        part = before % HOUR / HOUR
        first, last = self.share.get(self._hour(before), 0.0), self.share.get(self._hour(before + HOUR), 0.0)
        clear = (first + part * (last - first)) * solar_power(self._altitude(when))
        return clear if cover is None else clear * cloud_factor(cover)[1]
