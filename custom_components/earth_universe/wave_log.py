"""What the waves were along a stretch of shore, and what every forecast said they would be.

Scripps keeps its estimates of the past, but only the latest forecast. So that the two can be
compared, each forecast is kept here as it was when it was fetched.
"""

from __future__ import annotations

from array import array
import base64
import binascii
import sys
from threading import Lock
from typing import Any

HOUR = 3600
DAY = 24 * HOUR
KEEP = 90 * DAY
# What a card gets with every answer, and when someone looks further back.
SHORT, LONG = 14 * DAY, KEEP
# How far ahead the forecasts are compared, in days.
AHEAD = (1, 2, 3)
# The forecasts are for every third hour.
STEP = 3 * HOUR
# If none was fetched for so long before a moment, there was none for it.
STALE = 13 * HOUR
# An estimate older than this is not about now.
FRESH = 6 * HOUR
NOTHING = 65535


def _pack(values: array) -> str:
    if sys.byteorder == "big":
        values = values[:]
        values.byteswap()
    return base64.b64encode(values.tobytes()).decode()


def _unpack(text: str) -> array:
    values = array("H")
    values.frombytes(base64.b64decode(text))
    if sys.byteorder == "big":
        values.byteswap()
    return values


class WaveLog:
    """Heights in whole centimeters, a row for each hour with a column for each place."""

    def __init__(self, labels: list[str]) -> None:
        self.labels = labels
        self.wide = len(labels)
        self.start = 0
        self.seen = array("H")
        # When the estimates were last asked for.
        self.asked = 0.0
        # The period and direction of the last estimate for each place: time, seconds, degrees.
        self.last: dict[str, list[int]] = {}
        self.runs: list[dict[str, Any]] = []
        # The cards read it in another thread than the one that adds to it.
        self._lock = Lock()

    # -- kept through a restart ---------------------------------------------------------

    def keep_seen(self) -> dict[str, Any]:
        return {"labels": self.labels, "start": self.start, "seen": _pack(self.seen), "last": self.last,
                "asked": self.asked}

    def keep_runs(self) -> dict[str, Any]:
        return {"labels": self.labels, "runs": [run | {"heights": _pack(run["heights"])} for run in self.runs]}

    def load(self, seen: dict[str, Any] | None, runs: dict[str, Any] | None) -> None:
        """What was kept, if it was for the same places."""
        try:
            if seen and seen["labels"] == self.labels:
                rows = _unpack(seen["seen"])
                if len(rows) % self.wide == 0:
                    self.start, self.seen, self.last = int(seen["start"]), rows, dict(seen["last"])
                    self.asked = float(seen["asked"])
        except (KeyError, TypeError, ValueError, binascii.Error):
            pass
        try:
            if runs and runs["labels"] == self.labels:
                self.runs = [run | {"heights": _unpack(run["heights"])} for run in runs["runs"]]
        except (KeyError, TypeError, ValueError, binascii.Error):
            self.runs = []

    # -- what the waves were ------------------------------------------------------------

    @property
    def end(self) -> int:
        """The hour after the last row."""
        return self.start + HOUR * (len(self.seen) // self.wide)

    def since(self, place: int, now: float) -> int:
        """The first hour to ask for: a little before the last that is known, as it may be revised."""
        first = int((now - KEEP) // STEP * STEP)
        for row in range(len(self.seen) // self.wide - 1, -1, -1):
            if self.seen[row * self.wide + place] != NOTHING:
                return max(first, self.start + (row - 6) * HOUR)
        return first

    def add_seen(self, place: int, times: list[float], heights: list[float], period: float, course: float) -> None:
        """The estimates for one place, in meters."""
        good = [(int(t), round(h * 100)) for t, h in zip(times, heights, strict=True) if 0 <= h < 30 and t % HOUR == 0]
        if not good:
            return
        with self._lock:
            self._add_seen(place, good)
        if 0 < period < 40 and 0 <= course <= 360:
            self.last[self.labels[place]] = [good[-1][0], round(period), round(course) % 360]

    def _add_seen(self, place: int, good: list[tuple[int, int]]) -> None:
        first, last = good[0][0], good[-1][0]
        if not self.seen:
            self.start = first
        if first < self.start:
            self.seen = array("H", [NOTHING]) * ((self.start - first) // HOUR * self.wide) + self.seen
            self.start = first
        if last >= self.end:
            self.seen.extend(array("H", [NOTHING]) * ((last - self.end) // HOUR * self.wide + self.wide))
        for t, cm in good:
            self.seen[(t - self.start) // HOUR * self.wide + place] = cm

    def trim(self, now: float) -> None:
        old = max(0, int((now - KEEP - DAY - self.start) // HOUR)) if self.seen else 0
        if old:
            with self._lock:
                self.seen = self.seen[old * self.wide :]
                self.start += old * HOUR
        self.runs = [run for run in self.runs if run["at"] > now - KEEP - (AHEAD[-1] + 1) * DAY]

    def height(self, place: int | None, when: int) -> int | None:
        row = (when - self.start) // HOUR
        if place is None or not 0 <= row < len(self.seen) // self.wide:
            return None
        cm = self.seen[row * self.wide + place]
        return None if cm == NOTHING else cm

    # -- what was forecast --------------------------------------------------------------

    def add_run(self, forecast: dict[str, Any], labels: list[str]) -> bool:
        """A forecast as it was fetched. The labels are those of its places."""
        if any(run["at"] == forecast["fetched"] for run in self.runs):
            return False
        # Only what was still to come: the hours before are not a forecast.
        first = max(0, -((forecast["start"] - forecast["fetched"]) // forecast["step"]) - 1)
        rows = len(forecast["spots"][0]["height"]) - first
        if rows < 2 or forecast["step"] != STEP:
            return False
        heights = array("H", [NOTHING]) * (rows * self.wide)
        for label, spot in zip(labels, forecast["spots"], strict=True):
            if label in self.labels:
                at = self.labels.index(label)
                for i, cm in enumerate(spot["height"][first:]):
                    heights[i * self.wide + at] = cm
        self.runs.append({"at": forecast["fetched"], "start": forecast["start"] + first * STEP, "heights": heights})
        self.runs.sort(key=lambda run: run["at"])
        return True

    # -- for the card -------------------------------------------------------------------

    def recent(self, places: list[int | None], now: float) -> dict[str, Any] | None:
        """The last hours, and the last estimate for each place."""
        with self._lock:
            return self._recent(places, now)

    def _recent(self, places: list[int | None], now: float) -> dict[str, Any] | None:
        if not self.seen or self.end - HOUR < now - FRESH:
            return None
        start = max(self.start, self.end - 12 * HOUR)
        hours = range(start, self.end, HOUR)
        return {
            "start": start, "step": HOUR,
            "height": [[self.height(place, when) for when in hours] for place in places],
            "last": [None if place is None else self.last.get(self.labels[place]) for place in places],
        }

    def past(self, places: list[int | None], now: float, reach: int) -> dict[str, Any] | None:
        """Every third hour: what the waves were, and what was forecast for then some days before."""
        with self._lock:
            return self._past(places, now, reach)

    def _past(self, places: list[int | None], now: float, reach: int) -> dict[str, Any] | None:
        if not self.seen:
            return None
        end = (self.end - HOUR) // STEP * STEP
        start = max(-(-self.start // STEP) * STEP, int((now - reach) // STEP * STEP))
        count = (end - start) // STEP + 1
        if count < 2:
            return None
        none = array("H", [NOTHING]) * self.wide

        def take(row: array) -> array:
            return array("H", [NOTHING if place is None else row[place] for place in places])

        seen = array("H")
        ahead = {days: array("H") for days in AHEAD}
        for when in range(start, end + 1, STEP):
            at = (when - self.start) // HOUR * self.wide
            seen.extend(take(self.seen[at : at + self.wide]))
        for days, out in ahead.items():
            n = -1
            for when in range(start, end + 1, STEP):
                before = when - days * DAY
                while n + 1 < len(self.runs) and self.runs[n + 1]["at"] <= before:
                    n += 1
                row = none
                if n >= 0 and before - self.runs[n]["at"] <= STALE:
                    run = self.runs[n]
                    at = (when - run["start"]) // STEP * self.wide
                    if 0 <= at < len(run["heights"]) and (when - run["start"]) % STEP == 0:
                        row = run["heights"][at : at + self.wide]
                out.extend(take(row))
        return {
            "start": start, "step": STEP, "count": count, "since": self.runs[0]["at"] if self.runs else None,
            "seen": _pack(seen), "ahead": {str(days): _pack(out) for days, out in ahead.items()},
        }
