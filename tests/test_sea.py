"""The sea above the tide and its temperature, with stand-ins for NOAA."""
import json
import os
import re
from datetime import UTC, datetime, timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.earth_universe import sea
from custom_components.earth_universe.const import DOMAIN

from .sea_answers import ROWS, shef, water
from .test_ha import home, start  # noqa: F401

SURGE = re.compile(r"^https://noaa-gestofs-pds\.s3\.amazonaws\.com/.*")
WATER = re.compile(r"^https://opendap\.co-ops\.nos\.noaa\.gov/.*")
GAUGE = re.compile(r"^https://api\.tidesandcurrents\.noaa\.gov/.*")


def noaa(mock, late=8, down=False, gauge=True, faulty=0, **more):
    """A run is there some hours after its time."""
    async def surge(method, url, data):
        day, hour = re.search(r"glo\.(\d{8})/.*\.t(\d\d)z", str(url)).groups()
        run = datetime.strptime(day + hour, "%Y%m%d%H").replace(tzinfo=UTC).timestamp()
        newest = (dt_util.utcnow().timestamp() - late * 3600) // 21600 * 21600
        if down or dt_util.utcnow().timestamp() < run + late * 3600:
            return AiohttpClientMockResponse(method, url, status=503 if down else 404)
        return AiohttpClientMockResponse(method, url, text=shef(run, faulty=run >= newest - 6 * 3600 * (faulty - 1) if faulty else False))

    async def temperature(method, url, data):
        day = datetime.strptime(re.search(r"t03z\.(\d{8})", str(url))[1], "%Y%m%d").replace(tzinfo=UTC).timestamp()
        if down or dt_util.utcnow().timestamp() < day + 3.5 * 3600:
            return AiohttpClientMockResponse(method, url, status=503 if down else 404)
        return AiohttpClientMockResponse(method, url, response=water(**more))

    async def measured(method, url, data):
        if not gauge:
            return AiohttpClientMockResponse(method, url, json={"error": {"message": "No data was found."}})
        now = dt_util.utcnow().replace(minute=0)
        rows = [{"t": (now - timedelta(hours=i)).strftime("%Y-%m-%d %H:%M"), "v": "" if i % 5 == 4 else "20.5", "f": "0,0,0"}
                for i in range(36, -1, -1)]
        return AiohttpClientMockResponse(method, url, json={"metadata": {}, "data": rows})

    mock.get(SURGE, side_effect=surge)
    mock.get(WATER, side_effect=temperature)
    mock.get(GAUGE, side_effect=measured)


async def card(hass, ws):
    client = await ws(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/card", "card": "tide"})
    return (await client.receive_json())["result"]


async def settle(hass):
    await hass.async_block_till_done(wait_background_tasks=True)


def test_every_value_of_the_file_is_read():
    run = 1798545600
    start, values = sea.read_shef(shef(run), "LJAC1")
    whole = [float(v) for row in ROWS for v in row]
    assert start == run and len(values) == len(whole) == 361
    assert values == pytest.approx([v * 0.3048 for v in whole])
    assert sea.read_shef(shef(run), "OHBC1")[1][0] == pytest.approx((whole[0] + 2) * 0.3048)
    for bad in (shef(run)[:200], shef(run).replace("/", " M/"), ""):
        with pytest.raises(sea.SeaError):
            sea.read_shef(bad, "LJAC1")


def test_what_is_near():
    here = sea.near(32.8669, -117.2571)
    assert here["surge"][0] == "LJAC1" and here["gauge"][0] == 9410230 and here["water"][0] == 12
    assert sea.near(40.70, -74.01)["surge"][0] == "BATN6" and sea.near(40.70, -74.01)["water"] is None
    assert sea.near(51.5, 0.0) == {"surge": None, "beside": [], "water": None, "gauge": None}


@pytest.mark.parametrize(("runs", "mended"), [(0, False), (1, True), (2, False)])
async def test_a_faulty_gauge(home, hass_ws_client, aioclient_mock, runs, mended):  # noqa: F811
    """One run that jumps is mended from the gauges beside it. If the run before had it too, it is a storm."""
    noaa(aioclient_mock, faulty=runs)
    await start(home, surge=True)
    await settle(home)
    above = (await card(home, hass_ws_client))["surge"]["above"]
    whole = [float(v) * 0.3048 for row in ROWS for v in row][4:]
    off = [abs(a - b) for a, b in zip(above, whole, strict=True)]
    assert (max(off) < 0.09) == (mended or not runs)
    if not runs:
        assert max(off) < 0.001
    if runs == 2:
        assert max(off) > 0.5


async def test_nothing_is_fetched_unless_chosen(home, hass_ws_client, aioclient_mock):  # noqa: F811
    noaa(aioclient_mock)
    await start(home)
    await settle(home)
    got = await card(home, hass_ws_client)
    assert got["surge"] is None and got["water"] is None and aioclient_mock.call_count == 0
    assert home.states.get("sensor.tides_expected_sea_level") is None


async def test_the_sea_and_its_temperature(home, hass_ws_client, aioclient_mock, freezer):  # noqa: F811
    noaa(aioclient_mock)
    entry = await start(home, surge=True, water=True)
    await settle(home)
    got = await card(home, hass_ws_client)
    if folder := os.environ.get("CARD_DATA"):
        json.dump({"tide": got}, open(f"{folder}/sea.json", "w"))
    now = dt_util.utcnow().timestamp()
    run = (now - 8 * 3600) // 21600 * 21600
    whole = [float(v) * 0.3048 for row in ROWS for v in row]
    at = (now - run) / 1800
    above = whole[int(at)] + (at % 1) * (whole[int(at) + 1] - whole[int(at)])
    surge = got["surge"]
    assert surge["start"] == run + 2 * 3600 and surge["step"] == 1800 and len(surge["above"]) == 357
    state = float(home.states.get("sensor.tides_sea_above_the_tide").state)
    assert state == pytest.approx(above * 3.28084, abs=0.02)
    tide = float(home.states.get("sensor.tides_height").state)
    assert float(home.states.get("sensor.tides_expected_sea_level").state) == pytest.approx(tide + state, abs=0.02)
    # The gauge measures 20.5 where the model says a little under 20.
    assert float(home.states.get("sensor.tides_water_temperature").state) == pytest.approx(68.9)
    ahead = home.states.get("sensor.tides_water_temperature_in_two_days").state
    assert ahead == "unknown" or 65 < float(ahead) < 69
    assert home.states.get("sensor.tides_water_temperature_as_forecast_two_days_ago").state == "unknown"
    assert home.states.get("sensor.tides_water_temperature_trend").state == "cooling"
    assert -2.0 < got["water"][0] < -0.8 and now + 86400 < got["water"][1] < now + 3 * 86400

    # A restart needs no surge again, as there is no newer run.
    def asked(pattern):
        return sum(1 for call in aioclient_mock.mock_calls if pattern.match(str(call[1])))

    text = asked(SURGE)
    assert await home.config_entries.async_reload(entry.entry_id)
    await settle(home)
    assert (await card(home, hass_ws_client))["surge"] == surge
    assert entry.runtime_data.surge["run"] == run and asked(SURGE) - text <= 2

    # Two days later there is something to compare with, and the curve still has its past.
    for _ in range(50):
        freezer.tick(3600)
        async_fire_time_changed(home)
        await settle(home)
    assert len(entry.runtime_data.water) == 3
    was = home.states.get("sensor.tides_water_temperature_as_forecast_two_days_ago").state
    assert 63 < float(was) < 69
    kept = entry.runtime_data.surge
    now = dt_util.utcnow().timestamp()
    assert kept["run"] == (now - 8 * 3600) // 21600 * 21600 and kept["start"] < now - 30 * 3600
    assert await home.config_entries.async_remove(entry.entry_id)


@pytest.mark.parametrize("more", [{"down": True}, {"latitude": 33.4}])
async def test_when_it_cannot_be_had(home, hass_ws_client, aioclient_mock, more):  # noqa: F811
    noaa(aioclient_mock, **more)
    await start(home, surge=True, water=True)
    await settle(home)
    got = await card(home, hass_ws_client)
    assert got["water"] is None and (got["surge"] is None) == ("down" in more)
    assert got["heights"] and home.states.get("sensor.tides_water_temperature_in_two_days").state == "unknown"


@pytest.mark.parametrize(("drop", "trend"), [(0.4, "steady"), (-2.0, "warming")])
async def test_the_trend(home, aioclient_mock, drop, trend):  # noqa: F811
    noaa(aioclient_mock, drop=drop)
    await start(home, water=True)
    await settle(home)
    assert home.states.get("sensor.tides_water_temperature_trend").state == trend


async def test_without_a_gauge(home, hass_ws_client, aioclient_mock):  # noqa: F811
    noaa(aioclient_mock, gauge=False)
    await start(home, surge=False, water=True)
    await settle(home)
    got = await card(home, hass_ws_client)
    assert got["surge"] is None and got["water"][0] < 0
    assert home.states.get("sensor.tides_water_temperature").state == "unknown"
