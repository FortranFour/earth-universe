"""Inside a real Home Assistant."""

import json
import os
from datetime import timedelta

import pytest
from homeassistant.core import SupportsResponse
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.earth_universe.const import DOMAIN

NOW = "2026-12-27 15:30:00+00:00"


@pytest.fixture
async def home(hass, freezer):
    freezer.move_to(NOW)
    await hass.config.async_set_time_zone("America/Los_Angeles")
    hass.config.latitude, hass.config.longitude, hass.config.elevation = 32.867, -117.257, 5
    hass.config.units = US_CUSTOMARY_SYSTEM
    return hass


async def start(hass, **options):
    entry = MockConfigEntry(domain=DOMAIN, options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def weather(hass):
    hass.states.async_set("weather.home", "cloudy", {
        "supported_features": 2, "cloud_coverage": 40, "pressure": 29.6, "pressure_unit": "inHg"})

    async def forecast(call):
        base = dt_util.utcnow().replace(minute=0)
        return {"weather.home": {"forecast": [
            {"datetime": (base + timedelta(hours=i)).isoformat(), "cloud_coverage": (i * 7) % 100} for i in range(48)]}}

    hass.services.async_register("weather", "get_forecasts", forecast, supports_response=SupportsResponse.ONLY)


async def test_setup_needs_no_answers(home):
    result = await home.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    defaults = result["data_schema"]({})
    assert defaults == {"station": "automatic", "current": "automatic", "skin": "2"}
    result = await home.config_entries.flow.async_configure(result["flow_id"], defaults)
    await home.async_block_till_done()
    assert result["type"] == "create_entry"
    assert home.states.get("sensor.tides_height").attributes["station"] == "La Jolla (Scripps Institution Wharf)"
    entry = home.config_entries.async_entries(DOMAIN)[0]
    assert (await home.config_entries.options.async_init(entry.entry_id))["type"] == "form"


async def test_tides(home):
    await start(home)
    high = home.states.get("sensor.tides_next_high")
    assert abs(dt_util.parse_datetime(high.state) - dt_util.parse_datetime("2026-12-27T18:52:00+00:00")) <= timedelta(minutes=2)
    assert abs(float(home.states.get("sensor.tides_next_high_height").state) - 5.885) < 0.05
    assert home.states.get("sensor.tides_state").state == "rising"


async def test_currents(home):
    entry = await start(home)
    assert home.states.get("sensor.tidal_current_speed").attributes["station"] == "Harbor Island (East End)"
    assert home.states.get("sensor.tidal_current_state").state in ("flood", "slack", "ebb")
    assert dt_util.parse_datetime(home.states.get("sensor.tidal_current_next_slack").state) > dt_util.utcnow()
    home.config_entries.async_update_entry(entry, options={"current": "none"})
    await home.async_block_till_done()
    assert entry.runtime_data.current_station is None


async def test_inland_has_no_tides(home):
    home.config.latitude, home.config.longitude = 39.74, -104.99
    await start(home)
    assert home.states.get("sensor.tides_height") is None
    assert home.states.get("sensor.sky_jupiter") is not None


async def test_weather_is_optional(home):
    await start(home)
    assert home.states.get("sensor.sky_cloud_tonight") is None
    assert float(home.states.get("sensor.sunlight_clear_sky_uv_index").state) >= 0


async def test_weather(home):
    weather(home)
    await start(home, weather="weather.home")
    assert 0 <= int(home.states.get("sensor.sky_cloud_tonight").state) <= 100
    clear = float(home.states.get("sensor.sunlight_clear_sky_solar_power").state)
    assert float(home.states.get("sensor.sunlight_solar_power_with_clouds").state) <= clear
    entry = home.config_entries.async_entries(DOMAIN)[0]
    assert 0.09 < entry.runtime_data.data["tide"]["pressure_lift"] < 0.12


async def test_cards_and_calendar(home, hass_ws_client):
    weather(home)
    await start(home, weather="weather.home")
    client = await hass_ws_client(home)
    out = {}
    for i, card in enumerate(("tide", "sky", "sun", "current"), 1):
        await client.send_json({"id": i, "type": "earth_universe/card", "card": card})
        answer = await client.receive_json()
        assert answer["success"], answer
        out[card] = answer["result"]
    assert len(out["tide"]["heights"]) == 385
    assert out["sky"]["events"][0]["time"] > out["sky"]["now"]
    assert out["sun"]["year"][0][1] < out["sun"]["year"][0][2]
    if folder := os.environ.get("CARD_DATA"):
        json.dump(out, open(f"{folder}/cards.json", "w"))
    events = await home.services.async_call(
        "calendar", "get_events", {"entity_id": "calendar.sky_events", "duration": {"days": 40}},
        blocking=True, return_response=True)
    titles = [e["summary"] for e in events["calendar.sky_events"]["events"]]
    assert "Quadrantids" in titles


@pytest.mark.parametrize(("lat", "lon", "station"), [
    (69.65, 18.96, True), (-33.87, 151.21, True), (-77.85, 166.67, None), (51.5, -0.12, True), (0.0, 0.0, None),
    (35.68, 139.69, True), (90.0, 0.0, None), (-16.5, -68.15, None)])
async def test_anywhere(home, lat, lon, station):
    home.config.latitude, home.config.longitude = lat, lon
    entry = await start(home)
    if station:
        assert entry.runtime_data.station.distance < 100
    c = entry.runtime_data
    c.sky_card(), c.sun_card(), c.tide_card(), c.current_card()


async def test_unload(home):
    entry = await start(home)
    assert await home.config_entries.async_unload(entry.entry_id)
