"""The wave forecast, with stand-ins for the services."""
import base64
import gzip
import json
import math
import os
import re
import struct

import pytest
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import METRIC_SYSTEM
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.earth_universe import waves
from custom_components.earth_universe.const import DOMAIN

from .test_ha import home, start  # noqa: F401
from .wave_answers import dods, height, open_meteo

SCRIPPS = re.compile(r"^https://thredds\.cdip\.ucsd\.edu/.*")
OPEN = re.compile(r"^https://marine-api\.open-meteo\.com/.*")


def scripps(mock, missing=(), broken=(), down=False):
    async def answer(method, url, data):
        label = re.search(r"alongshore/(\w+)_forecast", str(url))[1]
        if down or label in missing:
            return AiohttpClientMockResponse(method, url, status=404 if not down else 503)
        raw = dods(url, dt_util.utcnow().timestamp())
        return AiohttpClientMockResponse(method, url, response=raw[: len(raw) // 2] if label in broken else raw)

    mock.get(SCRIPPS, side_effect=answer)


async def ask(hass, ws):
    client = await ws(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/card", "card": "waves"})
    answer = await client.receive_json()
    assert answer["success"], answer
    return answer["result"]


async def settle(hass):
    await hass.async_block_till_done(wait_background_tasks=True)


def test_real_bytes_are_read():
    """The start of a real answer, December 29, 2026."""
    body = bytes.fromhex("00000003000000036b324f406b3279706b32a3a0".replace(" ", "")) + struct.pack(">II3f", 3, 3, 0.5453, 0.5546, 0.5607)
    raw = b"Dataset {\n    Int32 waveTime[waveTime = 3];\n    Float32 waveHs[waveTime = 3];\n} x;\n\nData:\n" + body
    found = waves.read_dods(raw)
    assert found["waveTime"] == [1798459200, 1798470000, 1798480800]
    assert found["waveHs"] == pytest.approx([0.5453, 0.5546, 0.5607])
    for bad in (raw[:-3], raw.replace(b"Data", b"Oops"), b""):
        with pytest.raises(waves.WavesError):
            waves.read_dods(bad)


def test_the_stretch_of_shore():
    stretch, at = waves.load_stretch(32.8725, -117.2495)
    labels = [site.label for site in stretch]
    assert labels[0] == "D0460" and labels[-1] == "D0580" and labels[at] in ("D0520", "D0521")
    assert {"D0462", "D0513", "D0522", "D0580"} <= set(labels)
    # A few hundred meters along the shore make no difference to what is shown.
    assert waves.load_stretch(32.866, -117.253)[0] == stretch
    beach, at = waves.load_stretch(37.76, -122.51)
    assert beach[at].label.startswith("SF")
    assert waves.load_stretch(41.99, -124.2) is not None
    for far in ((36.7, -119.8), (47.6, -122.3), (21.3, -157.8)):
        assert waves.load_stretch(*far) is None


async def test_off_unless_chosen(home, hass_ws_client, aioclient_mock):  # noqa: F811
    await start(home)
    await settle(home)
    assert await ask(home, hass_ws_client) is None
    assert aioclient_mock.call_count == 0


async def test_along_the_shore(home, hass_ws_client, aioclient_mock):  # noqa: F811
    scripps(aioclient_mock, missing=("D0470",), broken=("D0474",))
    entry = await start(home, waves=True)
    await settle(home)
    got = await ask(home, hass_ws_client)
    if folder := os.environ.get("CARD_DATA"):
        json.dump(got, open(f"{folder}/waves.json", "w"))
    names = [spot["name"] for spot in got["spots"] if spot["name"]]
    assert names == ["Marine Street", "La Jolla Cove", "La Jolla Shores", "Scripps Pier", "Sumner Canyon", "Black’s Beach", "Torrey Pines"]
    # 61 and the odd ones with a name, without the missing one and the damaged one.
    assert len(got["spots"]) == 61 + 2 - 2
    pier = next(spot for spot in got["spots"] if spot["name"] == "Scripps Pier")
    now = dt_util.utcnow().timestamp()
    for i, cm in enumerate(pier["height"]):
        assert abs(cm / 100 - height(513, (got["start"] + i * got["step"] - now) / 3600)) < 0.006
    assert all(0 < s < h for s, h in zip(pier["swell"], pier["height"], strict=True))
    assert got["start"] <= now - 8 * 3600 and got["start"] + (len(pier["height"]) - 1) * got["step"] >= now + 120 * 3600
    # North and west of the middle, in meters: nothing says where that is.
    assert got["spots"][got["here"]]["name"] in ("Scripps Pier", "Sumner Canyon")
    assert got["shore"][60] == [0, 0] and got["shore"][-1][1] > 5000 and got["shore"][0][0] < -2000
    assert not {"latitude", "longitude", "distance"} & set(got)
    assert got["relief"]["heights"] and set(got["relief"]) == {"x", "y", "step", "wide", "heights"}
    asked = aioclient_mock.call_count
    assert asked == 1 + 63

    # A restart uses the same forecast, and the next one is fetched six hours after the last.
    assert await home.config_entries.async_reload(entry.entry_id)
    await settle(home)
    assert aioclient_mock.call_count == asked and (await ask(home, hass_ws_client))["spots"]


async def test_out_of_reach(home, hass_ws_client, aioclient_mock, freezer):  # noqa: F811
    scripps(aioclient_mock, down=True)
    entry = await start(home, waves=True)
    await settle(home)
    got = await ask(home, hass_ws_client)
    assert got["spots"] == [] and got["problem"] == "unreachable" and not got["waiting"]
    assert home.states.get("sensor.tides_height") is not None
    # Half an hour later it is there.
    aioclient_mock.clear_requests()
    scripps(aioclient_mock)
    freezer.tick(1900)
    await entry.runtime_data.async_refresh()
    await settle(home)
    assert len(entry.runtime_data.waves_card()["spots"]) == 63
    # Six hours on it is asked for again. If that fails the last one stays, until it runs out.
    aioclient_mock.clear_requests()
    scripps(aioclient_mock, down=True)
    freezer.tick(6 * 3600 + 60)
    await entry.runtime_data.async_refresh()
    await settle(home)
    assert aioclient_mock.call_count == 3 and entry.runtime_data.waves_card()["spots"]
    freezer.tick(6 * 86400)
    assert entry.runtime_data.waves_card()["spots"] == []
    assert await home.config_entries.async_unload(entry.entry_id)


async def test_open_sea(home, hass_ws_client, aioclient_mock):  # noqa: F811
    home.config.latitude, home.config.longitude, home.config.units = 43.4832, -1.5586, METRIC_SYSTEM
    aioclient_mock.get(OPEN, text=open_meteo(dt_util.utcnow().timestamp(), 43.46, -1.62))
    await start(home, waves=True)
    await settle(home)
    got = await ask(home, hass_ws_client)
    if folder := os.environ.get("CARD_DATA"):
        json.dump(got | {"now": dt_util.utcnow().timestamp()}, open(f"{folder}/open.json", "w"))
    assert got["source"] == "open-meteo" and len(got["spots"]) == 1 and got["shore"] == []
    assert got["spots"][0]["from"][0] == 0 and 48 < len(got["spots"][0]["height"]) < 140
    assert aioclient_mock.mock_calls[0][1].query["latitude"] == "43.48"


@pytest.mark.parametrize(("latitude", "longitude", "empty"), [(48.2, 16.4, True), (45.4, 12.3, False)])
async def test_far_from_the_sea(home, hass_ws_client, aioclient_mock, latitude, longitude, empty):  # noqa: F811
    home.config.latitude, home.config.longitude = 48.2, 16.4
    aioclient_mock.get(OPEN, text=open_meteo(dt_util.utcnow().timestamp(), latitude, longitude, empty))
    await start(home, waves=True)
    await settle(home)
    assert await ask(home, hass_ws_client) is None


def test_names_along_the_coast():
    lines = (waves.DATA / "shore-names.csv").read_text(encoding="utf-8").splitlines()
    names = [line.split(",", 1) for line in lines]
    assert len(names) > 380 and len({label for label, _ in names}) == len(names)
    with gzip.open(waves.DATA / "shore.csv.gz", "rt") as file:
        order = {line.split(",")[0]: i for i, line in enumerate(file)}
    at = [order[label] for label, _ in names]
    assert at == sorted(at) and min(b - a for a, b in zip(at, at[1:], strict=False)) >= 6
    # A name is not used twice on one stretch, so that a card can be asked for it.
    for i, (_, name) in enumerate(names):
        assert name and name not in [other for (_, other), j in zip(names, at, strict=True) if 0 < j - at[i] <= waves.STRETCH]
    for latitude, longitude, want in ((36.95, -122.02, "Cowell"), (33.66, -118.0, "Huntington Pier"), (37.76, -122.51, "Ocean Beach")):
        stretch, _ = waves.load_stretch(latitude, longitude)
        assert want in [site.name for site in stretch]


def test_the_map_under_the_shore():
    stretch, _ = waves.load_stretch(32.876, -117.252)
    got = waves.relief(stretch)
    grid = base64.b64decode(got["heights"])
    wide = got["wide"]
    assert len(grid) % wide == 0 and len(grid) < 60000

    def height(latitude, longitude):
        """In meters, found the way the card turns it."""
        middle = stretch[len(stretch) // 2]
        across = 111200 * math.cos(math.radians(middle.latitude))
        flat = [((s.longitude - middle.longitude) * across, (s.latitude - middle.latitude) * 111200) for s in stretch]
        turn = -math.atan2(flat[-1][1] - flat[0][1], flat[-1][0] - flat[0][0])
        e, n = (longitude - middle.longitude) * across, (latitude - middle.latitude) * 111200
        x, y = e * math.cos(turn) - n * math.sin(turn), -(e * math.sin(turn) + n * math.cos(turn))
        code = grid[round((y - got["y"]) / got["step"]) * wide + round((x - got["x"]) / got["step"])] - 128
        return code * abs(code) / 9

    # Mount Soledad, the mesa at Torrey Pines, Scripps Canyon, and the shelf north of it.
    assert 180 < height(32.840, -117.252) < 260
    assert 80 < height(32.890, -117.243) < 130
    assert -190 < height(32.870, -117.2667) < -90
    assert -40 < height(32.890, -117.262) < -10
    # On the shore itself the land begins.
    assert sorted(abs(height(site.latitude, site.longitude)) for site in stretch)[60] < 20


@pytest.mark.parametrize("at", [(32.53, -117.12), (33.75, -118.2), (37.8, -122.48), (38.0, -123.0), (41.99, -124.21)])
def test_there_is_a_map_everywhere(at):
    got = waves.relief(waves.load_stretch(*at)[0])
    grid = base64.b64decode(got["heights"])
    assert sum(1 for code in grid if code) > len(grid) * 0.5
    assert min(code for code in grid if code) < 118 and max(grid) > 134
