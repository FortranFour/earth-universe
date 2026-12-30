"""How far the sea is above the tide, and how the water temperature changes, if you like.

The tides are worked out from the Moon and the Sun alone. NOAA's STOFS-2D-Global model adds what
the wind and the air pressure do to the sea near US gauges, for a week ahead. Its West Coast
Operational Forecast System has the temperature of the water for three days. Like the waves, both
are only fetched if they were asked for.
"""

from __future__ import annotations

from datetime import UTC, datetime
import json
from pathlib import Path
import re
from statistics import fmean, median
from typing import Any

import aiohttp

from .tides import distance_km
from .waves import WavesError, get, read_dods

SURGE = "https://noaa-gestofs-pds.s3.amazonaws.com/stofs_2d_glo.{day}/stofs_2d_glo.t{hour:02d}z.points.swl.shef"
WATER = ("https://opendap.co-ops.nos.noaa.gov/thredds/dodsC/NOAA/WCOFS/MODELS/{day:%Y/%m/%d}/"
         "wcofs.t03z.{day:%Y%m%d}.stations.forecast.nc.dods?{want}")
GAUGE = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
HOUR = 3600.0
FOOT = 0.3048
# How far a gauge and a place of the models may be from the tide station, in km.
SURGE_REACH, WATER_REACH, GAUGE_REACH = 50, 30, 15
# When they are looked at again, in seconds. The surge comes four times a day, the water once.
SURGE_EVERY, WATER_EVERY = 3 * HOUR, HOUR
HALF_HOUR = 1800
# The first two hours of a run are still settling.
SETTLING = 4
# NOAA sets each gauge's forecast to what it measured lately, which fades over two days. A faulty
# gauge spoils that. It shows as a jump that neither its neighbors nor the run before have.
NEIGHBORS, NEIGHBOR_REACH = 3, 250
JUMP, FADED = 0.2, 96
# The model's water is forecast from 3:00 UTC, here for every third hour of three days.
STEP, STEPS = 3 * HOUR, 25
KEEP_RUNS = 5
# A smaller change than this, in °C, is within what the forecast is usually off by.
STEADY = 0.55


class SeaError(WavesError):
    """The answer is not a forecast."""


def near(latitude: float, longitude: float) -> dict[str, list[Any] | None]:
    """The gauge and the places of the models that serve a tide station."""
    with open(Path(__file__).parent / "data" / "sea.json", encoding="utf-8") as file:
        table = json.load(file)

    def closest(name: str, reach: float) -> list[Any] | None:
        best = min(table[name], key=lambda row: distance_km(latitude, longitude, row[1], row[2]))
        return best if distance_km(latitude, longitude, best[1], best[2]) <= reach else None

    surge = closest("surge", SURGE_REACH)
    others = sorted(
        (distance_km(surge[1], surge[2], row[1], row[2]), row[0]) for row in table["surge"] if row[0] != surge[0]
    ) if surge else []
    return {"surge": surge, "beside": [code for km, code in others[:NEIGHBORS] if km < NEIGHBOR_REACH], "water": closest("water", WATER_REACH),
            "gauge": closest("gauges", GAUGE_REACH)}


def read_shef(text: str, code: str) -> tuple[int, list[float]]:
    """One gauge's half-hourly series: when it starts, and the values in meters."""
    found = re.search(
        rf"^\.E {code} (\d{{8}}) Z DH(\d{{4}})/[^\n]*?DIN30/(.*?)(?=^\.E |^:|\Z)", text, re.MULTILINE | re.DOTALL
    )
    if not found:
        raise SeaError(f"{code} is not in the forecast")
    start = datetime.strptime(found[1] + found[2], "%Y%m%d%H%M").replace(tzinfo=UTC)
    try:
        values = [float(v) * FOOT for v in re.sub(r"\n\.E\d+", "/", found[3]).split("/") if v.strip()]
    except ValueError as err:
        raise SeaError("the forecast has gaps") from err
    if len(values) < 100 or any(abs(v) > 12 for v in values):
        raise SeaError("the forecast is damaged")
    return int(start.timestamp()), values


def _from_neighbors(text: str, code: str, beside: list[str], count: int) -> list[float] | None:
    """What the gauges beside it make of the next days, with the usual difference between them."""
    rows = []
    for other in beside:
        try:
            rows.append(read_shef(text, other)[1])
        except SeaError:
            continue
    if len(rows) < 2 or min(map(len, rows)) < count:
        return None
    own = read_shef(text, code)[1]
    around = [median(row[i] for row in rows) for i in range(count)]
    # An hour to both sides, as the values of some gauges are restless.
    around = [fmean(around[max(0, i - 2) : i + 3]) for i in range(count)]
    usual = median(own[i] - around[i] for i in range(FADED, count))
    return [v + usual for v in around]


async def _read_run(session: aiohttp.ClientSession, run: float) -> str | None:
    """The file of one run, if it is there."""
    when = datetime.fromtimestamp(run, UTC)
    try:
        return await (await get(session, SURGE.format(day=when.strftime("%Y%m%d"), hour=when.hour))).text()
    except aiohttp.ClientResponseError as err:
        if err.status in (403, 404):
            return None
        raise


async def _mend(session: aiohttp.ClientSession, text: str, code: str, beside: list[str], run: float) -> list[float]:
    """The values of a run, without the first two days of a faulty gauge."""
    values = read_shef(text, code)[1]
    expected = _from_neighbors(text, code, beside, len(values))
    first = range(SETTLING, SETTLING + 12)
    if expected is None or abs(fmean(values[i] - expected[i] for i in first)) < JUMP:
        return values
    # A storm can come to one place only, but then the run before knew of it.
    before = await _read_run(session, run - 6 * HOUR)
    if before is None:
        return values
    was = read_shef(before, code)[1]
    if abs(fmean(values[i] - was[i + 12] for i in first)) < JUMP:
        return values
    return [e if i < FADED and abs(v - e) > 0.08 else v for i, (v, e) in enumerate(zip(values, expected, strict=True))]


async def fetch_surge(
    session: aiohttp.ClientSession, code: str, beside: list[str], now: float, kept: dict[str, Any] | None
) -> dict[str, Any] | None:
    """The newest run, or None if the one that is kept is still the newest."""
    newest = now // (6 * HOUR) * 6 * HOUR
    # A run is there about five to eight hours after its hour.
    for run in (newest - i * 6 * HOUR for i in range(5)):
        if kept and kept["run"] >= run:
            return None
        if (text := await _read_run(session, run)) is None:
            continue
        start = read_shef(text, code)[0]
        values = await _mend(session, text, code, beside, run)
        series = {start + i * HALF_HOUR: round(v, 3) for i, v in enumerate(values) if i >= SETTLING}
        # What was forecast for the hours gone by stays for the start of the curve.
        first = min(series)
        if kept:
            old = {kept["start"] + i * HALF_HOUR: v for i, v in enumerate(kept["surge"])}
            series |= {t: v for t, v in old.items() if now - 36 * HOUR < t < first}
        times = sorted(series)
        if times[-1] - times[0] != (len(times) - 1) * HALF_HOUR:
            times = [t for t in times if t >= first]
        return {"run": run, "start": times[0], "surge": [series[t] for t in times]}
    raise SeaError("no run of the last day can be reached")


def surge_at(kept: dict[str, Any] | None, when: float) -> float | None:
    """Meters above the tide, or None beyond the forecast."""
    if not kept:
        return None
    x = (when - kept["start"]) / HALF_HOUR
    values = kept["surge"]
    if x > len(values) - 1 or x < -12:
        return None
    x = max(0.0, x)
    i = min(len(values) - 2, int(x))
    return values[i] + (x - i) * (values[i + 1] - values[i])


async def fetch_measured(session: aiohttp.ClientSession, gauge: int, now: float) -> list[list[float]]:
    """The water temperature at a gauge in the last day and a half, every hour: when, °C."""
    asked = {
        "product": "water_temperature", "application": "earth_universe", "station": str(gauge),
        "begin_date": datetime.fromtimestamp(now - 36 * HOUR, UTC).strftime("%Y%m%d %H:%M"), "range": "37",
        "time_zone": "gmt", "units": "metric", "interval": "h", "format": "json",
    }
    answer = await (await get(session, GAUGE, params=asked)).json(content_type=None)
    out = []
    for row in answer.get("data") or []:
        if row.get("v"):
            when = datetime.strptime(row["t"], "%Y-%m-%d %H:%M").replace(tzinfo=UTC).timestamp()
            if when <= now and -3 < float(row["v"]) < 40:
                out.append([when, float(row["v"])])
    return out


async def fetch_water(
    session: aiohttp.ClientSession, place: list[Any], now: float, newest: float, measured: list[list[float]]
) -> dict[str, Any] | None:
    """The newest run of the water's temperature, set to what the gauge measures. None if there is no newer one."""
    from yarl import URL

    index, latitude, longitude = place
    today = (now - 3 * HOUR) // (24 * HOUR) * 24 * HOUR + 3 * HOUR
    for run in (today, today - 24 * HOUR):
        if newest >= run:
            return None
        cut = f"%5B{index}:1:{index}%5D"
        want = f"lat_rho{cut},lon_rho{cut},temp%5B0:30:{(STEPS - 1) * 30}%5D{cut}%5B39:1:39%5D"
        url = WATER.format(day=datetime.fromtimestamp(run, UTC), want=want)
        try:
            found = read_dods(await (await get(session, URL(url, encoded=True))).read())
        except aiohttp.ClientResponseError as err:
            if err.status == 404:
                continue
            raise
        # The places are known by their number: make sure that it is still the same one.
        if abs(found["lat_rho"][0] - latitude) > 0.02 or abs(found["lon_rho"][0] - longitude) > 0.02:
            raise SeaError("the places of the model have changed")
        values = found["temp"]
        if len(values) != STEPS or any(not -3 < v < 40 for v in values):
            raise SeaError("the forecast is damaged")
        forecast = {"run": run, "water": values}
        recent = measured[-6:]
        shift = sum(v - water_at(forecast, max(run, when)) for when, v in recent) / len(recent) if recent else 0.0
        return {"run": run, "water": [round(v + shift, 2) for v in values]}
    raise SeaError("no run of the last day can be reached")


def water_at(forecast: dict[str, Any], when: float) -> float | None:
    """°C, or None outside the forecast."""
    x = (when - forecast["run"]) / STEP
    values = forecast["water"]
    if not 0 <= x <= len(values) - 1:
        return None
    i = min(len(values) - 2, int(x))
    return values[i] + (x - i) * (values[i + 1] - values[i])
