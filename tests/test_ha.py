"""Inside a real Home Assistant."""

import json
import os
from datetime import date, timedelta
from zoneinfo import ZoneInfo

import pytest
from astral import LocationInfo
from astral.sun import sun as astral_sun
from homeassistant.core import SupportsResponse
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.earth_universe import sun
from custom_components.earth_universe.const import DOMAIN
from custom_components.earth_universe.sky import Sky
from custom_components.earth_universe.solar import Panels

NOW = os.environ.get("CARD_NOW", "2026-12-27 15:30:00+00:00")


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
    assert defaults == {"station": "automatic", "current": "automatic", "surge": False, "water": False, "waves": False, "skin": "2"}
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
    assert home.states.get("sensor.sky_clouds_tonight") is None
    assert float(home.states.get("sensor.sunlight_clear_sky_uv_index").state) >= 0


async def test_weather(home):
    weather(home)
    await start(home, weather="weather.home")
    assert 0 <= int(home.states.get("sensor.sky_clouds_tonight").state) <= 100
    clear = float(home.states.get("sensor.sunlight_clear_sky_solar_power").state)
    assert float(home.states.get("sensor.sunlight_solar_power_with_clouds").state) <= clear
    entry = home.config_entries.async_entries(DOMAIN)[0]
    assert 0.09 < entry.runtime_data.data["tide"]["pressure_lift"] < 0.12


async def test_weather_that_starts_late(home, hass_ws_client, monkeypatch):
    """As after a restart, when the weather entity is not there yet."""
    monkeypatch.setattr("custom_components.earth_universe.coordinator.CATCH_UP", (0, 0.05))
    await start(home, weather="weather.home")
    coordinator = home.config_entries.async_entries(DOMAIN)[0].runtime_data
    client = await hass_ws_client(home)

    async def waiting(number):
        await client.send_json({"id": number, "type": "earth_universe/card", "card": "sky"})
        return (await client.receive_json())["result"]["waiting"]

    assert home.states.get("sensor.sky_clouds_tonight").state == "unknown" and await waiting(1)
    home.states.async_set("weather.home", "unavailable")
    await home.async_block_till_done()
    assert not coordinator.clouds and await waiting(2)
    # The entity is there a moment before its forecast is.
    weather(home)
    await home.async_block_till_done(wait_background_tasks=True)
    assert 0 <= int(home.states.get("sensor.sky_clouds_tonight").state) <= 100
    assert not await waiting(3)
    # And it does not ask again at every change.
    asked = coordinator._forecast_at
    home.states.async_set("weather.home", "sunny", home.states.get("weather.home").attributes)
    await home.async_block_till_done(wait_background_tasks=True)
    assert coordinator._forecast_at == asked and coordinator.clouds


async def test_clouds_after_a_restart(home):
    """The hours gone by are kept, and nothing is lost while the weather is not there yet."""
    weather(home)
    entry = await start(home, weather="weather.home")
    coordinator = entry.runtime_data
    now = dt_util.utcnow().timestamp()
    early = now - 5 * 3600
    coordinator.clouds = [(early, 40.0), *coordinator.clouds]
    coordinator._forecast_at = 0
    await coordinator.async_refresh()
    assert coordinator.cloud_at(early) == 40
    home.states.async_set("weather.home", "unavailable")
    await home.config_entries.async_reload(entry.entry_id)
    await home.async_block_till_done()
    assert entry.runtime_data is not coordinator and entry.runtime_data.cloud_at(early) == 40
    weather(home)
    await home.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data._forecast_at and entry.runtime_data.cloud_at(early) == 40


async def test_clouds_from_history(home, monkeypatch):
    """Hours without a forecast come from what the weather entity said."""
    from types import SimpleNamespace

    import homeassistant.components.recorder as recorder
    from homeassistant.components.recorder import history

    weather(home)
    entry = await start(home, weather="weather.home")
    coordinator = entry.runtime_data
    midnight = coordinator._midnight(dt_util.utcnow().timestamp())
    now = midnight + 13 * 3600
    rows = [SimpleNamespace(last_updated_timestamp=midnight + h * 3600 + 600, attributes={"cloud_coverage": c})
            for h, c in ((0, 10), (2, 20), (7, 70), (12, 90))]
    asked = []

    def changes(hass, start, end, entity, *more):
        asked.append(entity)
        return {entity: rows}

    async def job(call, *args):
        return call(*args)

    monkeypatch.setattr(history, "state_changes_during_period", changes)
    monkeypatch.setattr(recorder, "get_instance", lambda hass: SimpleNamespace(async_add_executor_job=job))
    monkeypatch.setattr(home.config, "components", {*home.config.components, "recorder"})
    coordinator.clouds = [(midnight + 10 * 3600, 50.0), (midnight + 13 * 3600, 99.0)]
    coordinator._clouds_filled = False
    await coordinator._async_fill_clouds(now)
    had = {round((when - midnight) / 3600): cover for when, cover in coordinator.clouds}
    assert had[0] == 10 and had[1] == 10 and had[2] == 20 and had[7] == 70 and had[10] == 50 and had[12] == 90 and had[13] == 99
    assert 6 not in had and asked == ["weather.home"]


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
    assert len(out["tide"]["heights"]) == 769
    assert out["sky"]["events"][0]["time"] > out["sky"]["now"]
    assert out["tide"]["home"] and out["tide"]["zone"] == "America/Los_Angeles"
    assert len(out["sky"]["month"]) == 35 and {"new", "first", "full", "last"} <= {day[3] for day in out["sky"]["month"]}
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


async def test_the_day(home):
    """In order, and within two minutes of Home Assistant's own Sun."""
    entry = await start(home)
    day = entry.runtime_data.data["day"]
    place = LocationInfo(latitude=32.867, longitude=-117.257).observer
    for name, theirs in astral_sun(place, date=date(2026, 12, 27), tzinfo=ZoneInfo("America/Los_Angeles")).items():
        ours = {"dawn": "civil_start", "dusk": "civil_end"}.get(name, name)
        assert abs(day[ours] - theirs.timestamp()) < 120, name
    assert day["astronomical_start"] < day["nautical_start"] < day["civil_start"] < day["sunrise"] < day["golden_start"]
    assert day["golden_end"] < day["sunset"] < day["blue_end"] < day["civil_end"] < day["astronomical_end"]
    assert float(home.states.get("sensor.sunlight_daylight_today").state) == pytest.approx(10.0, abs=0.03)
    assert home.states.get("sensor.sunlight_next_golden_hour").state != "unknown"


async def test_very_low_tides(home):
    entry = await start(home)
    pools = entry.runtime_data.pools
    assert pools and all(low.height < -0.1 for low in pools)
    assert home.states.get("sensor.tides_next_very_low_tide").attributes["height_m"] < 0
    events = await home.services.async_call(
        "calendar", "get_events", {"entity_id": "calendar.tides_very_low_tides", "duration": {"days": 40}},
        blocking=True, return_response=True)
    assert all(" ft" in e["summary"] for e in events["calendar.tides_very_low_tides"]["events"])


async def test_another_place(home, hass_ws_client):
    await start(home)
    result = await home.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["step_id"] == "place"
    result = await home.config_entries.flow.async_configure(result["flow_id"], {
        "name": "Honolulu", "location": {"latitude": 21.307, "longitude": -157.867}, "time_zone": "Pacific/Honolulu"})
    result = await home.config_entries.flow.async_configure(result["flow_id"], result["data_schema"]({}))
    await home.async_block_till_done()
    entry = result["result"]
    assert entry.runtime_data.station.name.startswith("Honolulu")
    assert home.states.get("sensor.honolulu_tides_height") is not None
    client = await hass_ws_client(home)
    for i, (place, zone) in enumerate((({}, "America/Los_Angeles"), ({"place": entry.entry_id}, "Pacific/Honolulu")), 1):
        await client.send_json({"id": i, "type": "earth_universe/card", "card": "sun", **place})
        data = (await client.receive_json())["result"]
        assert data["zone"] == zone
        assert 11 <= dt_util.utc_from_timestamp(data["day"]["noon"]).astimezone(ZoneInfo(zone)).hour <= 12


def test_sunburn():
    """At a steady UV index of 8, type II takes 250 / (8 x 0.025) seconds."""
    flat = [[i * 900.0, 8.0, 0, None, None] for i in range(20)]
    assert sun.burn_minutes(flat, 100, 2) == 21
    assert sun.burn_minutes([[t, 0.1, 0, None, None] for t, *_ in flat], 0, 1) is None


def test_solar_panels_learn_shade():
    """Panels that make 3 kW in full sun, but are in shade until 18:00 UTC."""
    sky = Sky(32.867, -117.257, 5)
    first = 1797321600  # 15 December 2026, midnight in California: 08:00 UTC
    clear = Panels(lambda t: sky.altitude("Sun", t), [])

    def makes(start):
        return 3 * clear.sunlight(start) * (0.1 if start % 86400 / 3600 < 18 else 1)

    # Four of the days are overcast.
    made = [(first + h * 3600, makes(first + h * 3600) * (0.2 if h // 24 in (2, 3, 7, 11) else 1)) for h in range(14 * 24)]
    panels = Panels(lambda t: sky.altitude("Sun", t), made)
    day = [first + (14 * 24 + h) * 3600 for h in range(24)]
    assert sum(panels.energy(t, 0) for t in day) == pytest.approx(sum(map(makes, day)), rel=0.02)
    assert panels.energy(day[9], None) < panels.energy(day[10], None) / 4
    assert sum(panels.energy(t, 100) for t in day) == pytest.approx(sum(map(makes, day)) / 4, rel=0.02)
    assert panels.power(day[4], 0) == 0
    assert not Panels(lambda t: 40.0, made[:24]).share


async def test_solar_forecast(home, monkeypatch):
    """Through the integration, with the history a recorder would give."""
    from custom_components.earth_universe import energy

    entry = await start(home, solar="sensor.panels")
    assert home.states.get("sensor.solar_panels_energy_today").state == "unknown"
    assert await energy.async_get_solar_forecast(home, entry.entry_id) is None
    c = entry.runtime_data
    begin = c._midnight(dt_util.utcnow().timestamp()) - 14 * 86400
    bare = Panels(lambda t: c.sky.altitude("Sun", t), [])
    c.panels = Panels(lambda t: c.sky.altitude("Sun", t), [(begin + h * 3600, 2 * bare.sunlight(begin + h * 3600)) for h in range(14 * 24)])
    await c.async_refresh()
    await home.async_block_till_done()
    today = float(home.states.get("sensor.solar_panels_energy_today").state)
    assert 5 < today < 9
    assert float(home.states.get("sensor.solar_panels_energy_left_today").state) == pytest.approx(today, abs=0.3)
    hours = (await energy.async_get_solar_forecast(home, entry.entry_id))["wh_hours"]
    assert len(hours) == 72 and sum(list(hours.values())[:24]) == pytest.approx(today * 1000, abs=30)


async def test_solar_history(recorder_mock, home):
    """Read from a real recorder, where the meter counts in Wh."""
    from homeassistant.components.recorder.statistics import async_import_statistics
    from homeassistant.components.recorder.models import StatisticMeanType
    from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

    sky = Sky(32.867, -117.257, 5)
    bare = Panels(lambda t: sky.altitude("Sun", t), [])
    now = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    total, rows = 0.0, []
    for h in range(16 * 24, 0, -1):
        when = now - timedelta(hours=h)
        total += 2000 * bare.sunlight(when.timestamp())
        rows.append({"start": when, "state": total, "sum": total})
    async_import_statistics(home, {
        "source": "recorder", "statistic_id": "sensor.panels", "name": None, "unit_of_measurement": "Wh",
        "unit_class": "energy", "has_sum": True, "has_mean": False, "mean_type": StatisticMeanType.NONE}, rows)
    await async_wait_recording_done(home)
    entry = await start(home, solar="sensor.panels")
    c = entry.runtime_data
    assert c.panels.days == 14
    assert all(share == pytest.approx(2, rel=0.02) for share in c.panels.share.values())
    assert 5 < c.data["solar"]["today"] < 9


async def test_uv_level(home):
    await start(home)
    assert home.states.get("sensor.sunlight_uv_level").state == "low"
    assert [sun.uv_level(v) for v in (2.4, 2.6, 5.6, 8, 11)] == ["low", "moderate", "high", "very_high", "extreme"]


def test_full_moon_names():
    """As in the almanacs for 2026 and 2027."""
    sky = Sky(32.867, -117.257, 5)
    sky.zone = ZoneInfo("America/Los_Angeles")
    names = [event.detail.split(",")[0] for event in sky.full_moons(1767254400, 1830297600)]
    assert names[:14] == ["Wolf Moon", "Snow Moon", "Worm Moon", "Pink Moon", "Flower Moon", "Blue Moon", "Strawberry Moon",
                          "Buck Moon", "Sturgeon Moon", "Harvest Moon", "Hunter's Moon", "Beaver Moon", "Cold Moon", "Wolf Moon"]


@pytest.mark.parametrize(("lat", "lon", "east"), [(32.87, -117.25, 10.9), (47.6, -122.3, 14.8), (-33.9, 151.2, 12.8)])
def test_compass_correction(lat, lon, east):
    """From the World Magnetic Model for the end of 2026."""
    assert Sky(lat, lon).declination(1798400000) == pytest.approx(east, abs=0.15)


def test_moonlight():
    """A full Moon high up gives a quarter to a third of a lux; a new one none."""
    sky = Sky(32.867, -117.257, 5)
    full = sky.next_transit("Moon", 1798060000)
    assert 0.15 < sky.moonlight(full) < 0.35


async def test_unload(home):
    entry = await start(home)
    assert await home.config_entries.async_unload(entry.entry_id)
