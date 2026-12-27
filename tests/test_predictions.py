"""Against NOAA's own published predictions for 1 and 2 March 2027 (GMT)."""

from datetime import UTC, datetime

import pytest

from custom_components.earth_universe.currents import CurrentModel, load_current
from custom_components.earth_universe.tides import TideModel, load_station

START = datetime(2027, 3, 1, tzinfo=UTC).timestamp()
FEET = 3.28084

TIDES = {
    "9447130": "01 00:49 L 0.978,01 09:41 H 9.837,01 14:49 L 8.223,01 18:28 H 9.168,02 01:55 L 1.12,02 10:46 H 10.331",
    "8443970": "01 04:11 L 1.88,01 10:30 H 8.835,01 17:01 L 1.384,01 23:17 H 7.605,02 05:09 L 2.099,02 11:31 H 8.698",
    "8761724": "01 09:48 L -0.494,01 22:33 H 0.827,02 10:36 L -0.485",
    "1612340": "01 01:17 L 0.13,01 10:01 H 1.564,01 18:34 L 0.239,01 22:11 H 0.364,02 02:50 L 0.132,02 10:55 H 1.632",
    "9455920": "01 04:05 L 4.18,01 10:35 H 22.608,01 22:31 H 23.002,02 05:11 L 5.196",
    "8723843": "01 03:05 L -0.07,01 10:48 H 0.625,01 13:40 L 0.311,01 20:19 H 1.565,02 04:21 L -0.067,02 11:42 H 0.732",
}
CURRENTS = {
    "SFB1203": "01 01:13 f 1.96,01 04:30 s 0,01 06:25 e -0.75,01 08:51 s 0,01 11:45 f 1.52,01 14:52 s 0,01 18:11 e -1.43",
    "PCT0061": "01 02:07 s 0,01 06:31 s 0,01 10:17 f 0.15,01 12:04 s 0,01 16:58 e -0.38,01 21:23 s 0,02 00:01 f 0.27",
    "ACT1616": "01 02:21 s 0,01 05:54 f 1.54,01 08:47 s 0,01 11:37 e -1.4,01 14:46 s 0.01,01 18:31 f 1.78,01 21:34 s 0.01",
    "PCT0286": "01 04:06 s 0,01 05:15 e -0.54,01 07:50 s 0,01 09:14 f 0.31,01 14:21 s 0,01 16:52 e -0.9,01 22:00 s 0",
}


def published(text):
    for item in text.split(","):
        day, clock, kind, value = item.split()
        when = datetime(2027, 3, int(day), int(clock[:2]), int(clock[3:]), tzinfo=UTC).timestamp()
        yield when, kind, float(value)


@pytest.mark.parametrize("station", TIDES)
def test_tides(station):
    model = TideModel(load_station(0, 0, f"noaa/{station}"), START, START + 2 * 86400)
    for when, kind, feet in published(TIDES[station]):
        near = min((t for t in model.turns if t.high == (kind == "H")), key=lambda t: abs(t.time - when))
        # Anchorage's flat, shallow-water highs are harder to time than to measure.
        assert abs(near.time - when) <= (450 if station == "9455920" else 150)
        assert near.height * FEET == pytest.approx(feet, abs=0.1)


@pytest.mark.parametrize("station", CURRENTS)
def test_currents(station):
    model = CurrentModel(load_current(0, 0, f"noaa/{station}"), START, START + 2 * 86400)
    for when, kind, knots in published(CURRENTS[station]):
        near = min((m for m in model.moments if m.kind[0] == kind), key=lambda m: abs(m.time - when))
        assert abs(near.time - when) <= 180
        assert near.speed == pytest.approx(knots, abs=0.03)
        assert model.speed(near.time) == pytest.approx(near.speed, abs=0.02)
