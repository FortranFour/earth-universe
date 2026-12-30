"""The waves, now and to come: they are fetched, not worked out here. Off unless chosen.

On the coast of California it comes from Scripps Institution of Oceanography (CDIP), every
200 m along the shore, in 10 to 15 m of water. There is also an estimate of what the waves were
until an hour or two ago, from the same model with what buoys measured. Elsewhere there is only a
forecast, Open-Meteo's, for the open sea.
"""

from __future__ import annotations

import asyncio
import base64
from dataclasses import dataclass
import gzip
import json
import math
from pathlib import Path
import re
import struct
from typing import Any
import zlib

import aiohttp

from .const import VERSION
from .wave_log import WaveLog

DATA = Path(__file__).parent / "data"
MODEL = "https://thredds.cdip.ucsd.edu/thredds/dodsC/cdip/model/MOP_alongshore/{site}_{kind}.nc.{form}?{want}"
OPEN_SEA = "https://marine-api.open-meteo.com/v1/marine"
HEADERS = {"User-Agent": f"EarthUniverse/{VERSION} (Home Assistant; +https://github.com/FortranFour/earth-universe)"}

HOUR = 3600
# How long a forecast is used before the next is asked for, and after a failure.
EVERY = 6 * HOUR
RETRY = HOUR / 2
# Scripps makes a new estimate every hour.
SEEN_EVERY = 2 * HOUR
# Kept before now, and shown ahead.
BEHIND = 9 * HOUR
AHEAD = 126 * HOUR
# A home farther inland than this has no shore of its own.
SHORE_REACH_KM = 40
OPEN_SEA_REACH_KM = 60
# Prediction sites are 100 m apart. The stretch shown is 12 km, with every second site. It starts
# at a round number, so that it does not tell exactly where along the shore the home is.
STRETCH, ROUND, STEP = 120, 20, 2
AT_ONCE = 4
# Waves longer than this many seconds come from far away: swell.
SWELL_HERTZ = 0.1
# The map under the shore: how far out and inland, and how far apart its points are, in meters. It
# is kept in blocks of 200 rows of 0.001 degree, with columns of 0.00125 degree.
RELIEF_REACH, RELIEF_STEP, BLOCK = 6200, 100, 200
SCALARS = "waveTime waveHs waveTp waveDp".split()


class WavesError(Exception):
    """The forecast could not be read."""


@dataclass(frozen=True)
class Site:
    """A place on the shore with a forecast in front of it."""

    label: str
    latitude: float
    longitude: float
    name: str | None = None


def _km(latitude: float, longitude: float, other_latitude: float, other_longitude: float) -> float:
    east = (other_longitude - longitude + 180) % 360 - 180
    return math.hypot(other_latitude - latitude, east * math.cos(math.radians(latitude))) * 111.2


def load_stretch(latitude: float, longitude: float) -> tuple[list[Site], int] | None:
    """The shore nearest home, from south to north, and which site home is about at."""
    if not (31 < latitude < 43 and -126 < longitude < -116):
        return None
    with gzip.open(DATA / "shore.csv.gz", "rt", encoding="utf-8") as file:
        rows = [line.rstrip().split(",") for line in file]
    # Names for the shore, by the site in front of them.
    lines = (DATA / "shore-names.csv").read_text(encoding="utf-8").splitlines()
    names = dict(line.split(",", 1) for line in lines)
    sites = [Site(label, float(north), float(east), names.get(label)) for label, north, east in rows]
    near = min(range(len(sites)), key=lambda i: _km(latitude, longitude, sites[i].latitude, sites[i].longitude))
    if _km(latitude, longitude, sites[near].latitude, sites[near].longitude) > SHORE_REACH_KM:
        return None
    # Counted within the county, as the labels are.
    number = int(re.sub(r"\D", "", sites[near].label))
    start = near + round((number - STRETCH / 2) / ROUND) * ROUND - number
    start = min(max(0, start), len(sites) - STRETCH - 1)
    return sites[start : start + STRETCH + 1], near - start


def _heights(south: float, north: float) -> dict[int, tuple[int, int, bytes]]:
    """The rows of the map between two latitudes: first column, how many, and a byte for each."""
    raw = (DATA / "relief.bin").read_bytes()
    size = struct.unpack_from("<I", raw)[0]
    at = 4 + size
    rows = {}
    for first, west, wide, length in json.loads(raw[4:at]):
        if first < north * 1000 + 1 and first + BLOCK > south * 1000 - 1:
            steps = zlib.decompress(raw[at : at + length])
            for i in range(BLOCK):
                value, row = 0, bytearray(wide)
                for j, step in enumerate(steps[i * wide : (i + 1) * wide]):
                    value = row[j] = (value + step) & 255
                rows[first + i] = (west, wide, bytes(row))
        at += length
    return rows


def relief(stretch: list[Site]) -> dict[str, Any]:
    """The height of the land and the depth of the sea around a stretch, turned as the card draws it.

    Each byte is 128 + 3 times the square root of the meters above the sea, less below it, or 0
    for nothing. Rows go from the open sea to the land, in meters from the middle of the stretch.
    """
    middle = stretch[len(stretch) // 2]
    across = 111200 * math.cos(math.radians(middle.latitude))
    flat = [((s.longitude - middle.longitude) * across, (s.latitude - middle.latitude) * 111200) for s in stretch]
    turn = -math.atan2(flat[-1][1] - flat[0][1], flat[-1][0] - flat[0][0])
    cos, sin = math.cos(turn), math.sin(turn)
    xs = [e * cos - n * sin for e, n in flat]
    ys = [-(e * sin + n * cos) for e, n in flat]
    # A stretch that bends a lot is drawn smaller, with more on both sides.
    side = max(900, (3.4 * (max(ys) - min(ys)) - (max(xs) - min(xs))) / 2)
    x0, y0 = min(xs) - side, min(ys) - RELIEF_REACH
    wide = round((max(xs) + side - x0) / RELIEF_STEP) + 1
    high = round((max(ys) + RELIEF_REACH - y0) / RELIEF_STEP) + 1
    corners = [
        middle.latitude + (-x * sin - y * cos) / 111200
        for x in (x0, x0 + wide * RELIEF_STEP) for y in (y0, y0 + high * RELIEF_STEP)
    ]
    rows = _heights(min(corners), max(corners))
    out = bytearray(wide * high)
    for j in range(high):
        y = y0 + j * RELIEF_STEP
        for i in range(wide):
            x = x0 + i * RELIEF_STEP
            up = (middle.latitude + (-x * sin - y * cos) / 111200) * 1000 - 0.5
            along = (middle.longitude + (x * cos - y * sin) / across) * 800 - 0.5
            r, c = math.floor(up), math.floor(along)
            low, top = rows.get(r), rows.get(r + 1)
            if not low or not top or not (0 <= c - low[0] < low[1] - 1 and 0 <= c - top[0] < top[1] - 1):
                continue
            a, b = low[2][c - low[0] : c - low[0] + 2]
            d, e = top[2][c - top[0] : c - top[0] + 2]
            if a and b and d and e:
                f, g = along - c, up - r
                out[j * wide + i] = round((a * (1 - f) + b * f) * (1 - g) + (d * (1 - f) + e * f) * g)
    return {"x": round(x0), "y": round(y0), "step": RELIEF_STEP, "wide": wide, "heights": base64.b64encode(out).decode()}


def read_dods(raw: bytes) -> dict[str, list[float]]:
    """The arrays in an OPeNDAP (DAP2) answer, flattened."""
    head, mark, body = raw.partition(b"\nData:\n")
    if not mark:
        raise WavesError("not a data answer")
    out: dict[str, list[float]] = {}
    at = 0
    for kind, name in re.findall(r"(Int32|Float32|Float64) (\w+)\[", head.decode("ascii", "replace")):
        try:
            count, again = struct.unpack_from(">II", body, at)
            if count != again:
                raise WavesError("the answer is damaged")
            letter, size = {"Int32": ("i", 4), "Float32": ("f", 4), "Float64": ("d", 8)}[kind]
            out[name] = list(struct.unpack_from(f">{count}{letter}", body, at + 8))
        except struct.error as err:
            raise WavesError("the answer is cut short") from err
        at += 8 + size * count
    return out


async def get(session: aiohttp.ClientSession, url: str, **more: Any) -> aiohttp.ClientResponse:
    answer = await session.get(url, headers=HEADERS, timeout=aiohttp.ClientTimeout(total=40), **more)
    answer.raise_for_status()
    return answer


async def _ask(session: aiohttp.ClientSession, site: str, want: str, kind: str, form: str) -> bytes:
    from yarl import URL

    # The brackets have to arrive as they are.
    url = URL(MODEL.format(site=site, want=want, kind=kind, form=form), encoded=True)
    return await (await get(session, url)).read()


async def _dods(session: aiohttp.ClientSession, site: str, want: str, kind: str = "forecast") -> dict[str, list[float]]:
    return read_dods(await _ask(session, site, want, kind, "dods"))


def places(stretch: list[Site]) -> list[int]:
    """The sites that are shown: every second one, and those with a name."""
    return sorted({*range(0, len(stretch), STEP), *(i for i, site in enumerate(stretch) if site.name)})


def _spot(found: dict[str, list[float]]) -> dict[str, Any]:
    """One place's forecast, in whole centimeters, seconds and degrees."""
    count = len(found["waveHs"])
    width = found["waveBandwidth"]
    long = [i for i, hertz in enumerate(found["waveFrequency"]) if hertz < SWELL_HERTZ]
    energy = found["waveEnergyDensity"]
    if any(not 0 <= v < 30 for v in found["waveHs"]) or len(energy) != count * len(width):
        raise WavesError("the forecast has gaps")
    swell = []
    for i in range(count):
        row = energy[i * len(width) : (i + 1) * len(width)]
        swell.append(round(400 * math.sqrt(sum(max(0.0, row[j]) * width[j] for j in long))))
    height = [round(v * 100) for v in found["waveHs"]]
    return {
        "height": height,
        "swell": [min(pair) for pair in zip(swell, height, strict=True)],
        "period": [round(v) for v in found["waveTp"]],
        "from": [round(v) % 360 for v in found["waveDp"]],
    }


async def fetch_shore(
    session: aiohttp.ClientSession, stretch: list[Site], home: int, now: float
) -> dict[str, Any]:
    """The forecast along one stretch of the shore of California."""
    chosen = places(stretch)
    # The sites share their hours. A site can be missing for a while, so a few are tried.
    order = sorted(chosen, key=lambda i: abs(i - home))
    times: list[float] = []
    for i in order[:3]:
        try:
            times = (await _dods(session, stretch[i].label, "waveTime"))["waveTime"]
            break
        except (aiohttp.ClientError, TimeoutError, WavesError, KeyError):
            continue
    if len(times) < 2:
        raise WavesError("Scripps' forecast cannot be reached")
    first = max((i for i, t in enumerate(times) if t <= now - BEHIND), default=0)
    last = next((i for i, t in enumerate(times) if t >= now + AHEAD), len(times) - 1)
    if times[last] < now + 24 * HOUR:
        raise WavesError("Scripps' forecast is out of date")
    part = f"[{first}:1:{last}]"
    want = ",".join([*(name + part for name in SCALARS), "waveFrequency", "waveBandwidth",
                     f"waveEnergyDensity.waveEnergyDensity{part}[0:1:27]"])
    gate = asyncio.Semaphore(AT_ONCE)

    async def one(i: int) -> dict[str, Any] | None:
        async with gate:
            for attempt in range(2):
                try:
                    found = await _dods(session, stretch[i].label, want)
                    if found["waveTime"] != times[first : last + 1]:
                        return None
                    return {"site": i, **_spot(found)}
                except (aiohttp.ClientError, TimeoutError) as err:
                    # Only a stumble is worth a second try, not a site that is not there.
                    if attempt or getattr(err, "status", 500) < 500:
                        return None
                    await asyncio.sleep(2)
                except (WavesError, KeyError):
                    return None
        return None

    spots = [spot for spot in await asyncio.gather(*(one(i) for i in chosen)) if spot]
    if len(spots) < len(chosen) / 2:
        raise WavesError(f"only {len(spots)} of {len(chosen)} places could be read")
    # In meters from the middle: the shape of the shore, without its position.
    middle = stretch[len(stretch) // 2]
    across = 111200 * math.cos(math.radians(middle.latitude))

    def flat(site: Site) -> list[int]:
        return [round((site.longitude - middle.longitude) * across), round((site.latitude - middle.latitude) * 111200)]

    for spot in spots:
        site = stretch[spot["site"]]
        spot["name"] = site.name
        spot["at"] = flat(site)
    names = [i for i, spot in enumerate(spots) if spot["name"]]
    # The named place closest to home if there is one within 3 km, or else about where home is.
    here = min(names, key=lambda i: abs(spots[i]["site"] - home), default=None)
    if here is None or abs(spots[here]["site"] - home) > 30:
        here = min(range(len(spots)), key=lambda i: abs(spots[i]["site"] - round(home / ROUND) * ROUND))
    return {
        "source": "scripps", "fetched": round(now), "start": round(times[first]),
        "step": round(times[1] - times[0]), "spots": spots, "here": here,
        "shore": [flat(site) for site in stretch],
    }


async def fetch_seen(session: aiohttp.ClientSession, log: WaveLog, home: str, now: float) -> int:
    """What the waves were, from the last that is known until now. Returns for how many places."""
    # The estimates since the spring of 2025 are in one file for each site, that grows by the hour.
    order = [home, *log.labels] if home in log.labels else log.labels
    for label in order[:4]:
        try:
            shape = (await _ask(session, label, "waveTime", "nowcast", "dds")).decode("ascii", "replace")
            count = int(re.search(r"waveTime = (\d+)", shape)[1])
            end = int((await _dods(session, label, f"waveTime[{count - 1}:1:{count - 1}]", "nowcast"))["waveTime"][0])
            break
        except (aiohttp.ClientError, TimeoutError, WavesError, KeyError, IndexError, TypeError):
            continue
    else:
        raise WavesError("Scripps' estimates cannot be reached")
    if end < now - 90 * 24 * HOUR or end > now + HOUR:
        raise WavesError("Scripps' estimates are out of date")
    gate = asyncio.Semaphore(AT_ONCE)

    async def one(place: int, label: str) -> bool:
        async with gate:
            first = min(count - 1, max(0, count - 1 - (end - log.since(place, now)) // HOUR))
            # A site can be a few hours behind the others.
            for late in (0, 3):
                last = count - 1 - late
                part = f"[{min(first, last)}:1:{last}]"
                want = f"waveTime{part},waveHs{part},waveTp[{last}:1:{last}],waveDp[{last}:1:{last}]"
                try:
                    found = await _dods(session, label, want, "nowcast")
                    log.add_seen(place, found["waveTime"], found["waveHs"], found["waveTp"][0], found["waveDp"][0])
                    return True
                except (aiohttp.ClientError, TimeoutError, WavesError, KeyError, IndexError, ValueError):
                    continue
        return False

    return sum(await asyncio.gather(*(one(place, label) for place, label in enumerate(log.labels))))


async def fetch_open_sea(
    session: aiohttp.ClientSession, latitude: float, longitude: float, now: float
) -> dict[str, Any] | None:
    """The forecast for the sea nearest to anywhere else. None far from the sea."""
    # A hundredth of a degree is about a kilometer, and the forecast is for squares of eight.
    asked = {
        "latitude": f"{latitude:.2f}", "longitude": f"{longitude:.2f}", "cell_selection": "sea",
        "hourly": "wave_height,swell_wave_height,wave_period,wave_direction",
        "past_days": "1", "forecast_days": "7", "timeformat": "unixtime",
    }
    answer = await (await get(session, OPEN_SEA, params=asked)).json()
    if _km(latitude, longitude, answer["latitude"], answer["longitude"]) > OPEN_SEA_REACH_KM:
        return None
    hourly = answer["hourly"]
    rows = [
        row for row in zip(hourly["time"], hourly["wave_height"], hourly["swell_wave_height"],
                           hourly["wave_period"], hourly["wave_direction"], strict=True)
        if now - BEHIND - HOUR <= row[0] <= now + AHEAD + HOUR
    ]
    # Up to where the forecast ends. An inland square has none at all.
    whole = []
    for row in rows:
        if any(v is None for v in row):
            break
        whole.append(row)
    if len(whole) < 24:
        return None
    return {
        "source": "open-meteo", "fetched": round(now), "start": whole[0][0], "step": HOUR, "here": 0, "shore": [],
        "spots": [{
            "name": None, "at": [0, 0],
            "height": [round(row[1] * 100) for row in whole],
            "swell": [round(min(row[1], row[2]) * 100) for row in whole],
            "period": [round(row[3]) for row in whole],
            "from": [round(row[4]) % 360 for row in whole],
        }],
    }
