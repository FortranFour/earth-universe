"""Keeps the calculations up to date."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
import logging
from typing import Any

import aiohttp

from homeassistant.components.weather import DOMAIN as WEATHER_DOMAIN, WeatherEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_TIME_ZONE, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import PressureConverter

from . import sea, sun, waves
from .const import (
    AUTOMATIC,
    CONF_CURRENT,
    CONF_SKIN,
    CONF_SOLAR,
    CONF_STATION,
    CONF_SURGE,
    CONF_WATER,
    CONF_WAVES,
    CONF_WEATHER,
    CURRENT_REACH_KM,
    DEFAULT_SKIN,
    DOMAIN,
    NONE,
    TIDE_REACH_KM,
)
from .currents import EBB, FLOOD, SLACK, CurrentModel, CurrentStation, load_current
from .sky import FAINT_PLANETS, PLANETS, Event as SkyEvent, Sky
from .solar import LEARN_DAYS, Panels
from .tides import Station, TideModel, Turn, load_station
from .wave_log import LONG, SHORT, WaveLog

_LOGGER = logging.getLogger(__name__)

DAY = 86400.0
# Air pressure at which the sea stands at its predicted height, in hPa.
MEAN_PRESSURE = 1013.25
# Seconds between the first tries for a forecast once the weather is there.
CATCH_UP = (0, 10, 30)
NOT_READY = (STATE_UNAVAILABLE, STATE_UNKNOWN)

type EarthConfigEntry = ConfigEntry[EarthCoordinator]


class EarthCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Works everything out every five minutes, and what is coming up once a day."""

    config_entry: EarthConfigEntry

    def __init__(self, hass: HomeAssistant, entry: EarthConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=timedelta(minutes=5))
        # An entry without a place of its own follows Home Assistant's home.
        place = entry.data.get(CONF_LOCATION)
        self.home = place is None
        self.latitude = hass.config.latitude if self.home else place[CONF_LATITUDE]
        self.longitude = hass.config.longitude if self.home else place[CONF_LONGITUDE]
        self.elevation = float(hass.config.elevation or 0) if self.home else 0.0
        self.zone = dt_util.get_default_time_zone()
        self.sky = Sky(self.latitude, self.longitude, self.elevation)
        self.skin = int(entry.options.get(CONF_SKIN, DEFAULT_SKIN))
        self.weather: str | None = entry.options.get(CONF_WEATHER)
        self.solar: str | None = entry.options.get(CONF_SOLAR)
        self.panels: Panels | None = None
        self.station: Station | None = None
        self.tide: TideModel | None = None
        self.current_station: CurrentStation | None = None
        self.current: CurrentModel | None = None
        self.events: list[SkyEvent] = []
        self.pools: list[Turn] = []
        self.clouds: list[tuple[float, float]] = []
        self._clouds_store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.clouds.{entry.entry_id}")
        self._clouds_filled = False
        # The forecasts of the waves and the sea are all that is fetched, and only if they were asked for.
        self.waves_on = bool(entry.options.get(CONF_WAVES))
        self.waves: dict[str, Any] | None = None
        self.waves_problem: str | None = None
        self._stretch: tuple[list[waves.Site], int] | None = None
        self._waves_store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.waves.{entry.entry_id}")
        self._waves_next = self._seen_next = 0.0
        # What the waves were and what was forecast, along a shore with estimates.
        self.wave_log: WaveLog | None = None
        self._log_stores: list[Store[dict[str, Any]]] = [
            Store(hass, 1, f"{DOMAIN}.{name}.{entry.entry_id}") for name in ("wave_seen", "wave_runs")
        ]
        self.surge_on = bool(entry.options.get(CONF_SURGE))
        self.water_on = bool(entry.options.get(CONF_WATER))
        self.sea_near: dict[str, Any] = {}
        # The last run of the surge, those of the water temperature, and what a gauge measured.
        self.surge: dict[str, Any] | None = None
        self.water: list[dict[str, Any]] = []
        self.measured: list[list[float]] = []
        self._sea_store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.sea.{entry.entry_id}")
        self._surge_next = self._water_next = 0.0
        self._events_on: Any = None
        self._learned_on: Any = None
        self._forecast_at = 0.0
        self._catching_up = False

    async def _async_setup(self) -> None:
        if name := self.config_entry.data.get(CONF_TIME_ZONE):
            self.zone = await dt_util.async_get_time_zone(name) or self.zone
        self.sky.zone = self.zone
        self.station = await self._async_station(CONF_STATION, load_station, TIDE_REACH_KM)
        self.current_station = await self._async_station(CONF_CURRENT, load_current, CURRENT_REACH_KM)
        if self.weather and (kept := await self._clouds_store.async_load()) and kept.get("for") == self.weather:
            # So that a restart does not forget the hours gone by.
            self.clouds = [(when, cover) for when, cover in kept["clouds"]]
        if self.waves_on and (kept := await self._waves_store.async_load()):
            # After a restart the last forecast is still good, unless it was for somewhere else.
            if kept.get("for") == self._waves_for:
                self.waves = kept["forecast"]
                # One from a version without the map is shown until the next is here.
                if "relief" in self.waves or not self.waves["shore"]:
                    self._waves_next = self.waves["fetched"] + waves.EVERY

        if self.waves_on:
            await self._async_wave_log()
        if (self.surge_on or self.water_on) and self.station is not None:
            found = await self.hass.async_add_executor_job(sea.near, self.station.latitude, self.station.longitude)
            self.surge_on = self.surge_on and found["surge"] is not None
            self.water_on = self.water_on and found["water"] is not None
            self.sea_near = found
            kept = await self._sea_store.async_load() or {}
            if kept.get("for") == found:
                self.surge = kept["surge"] if self.surge_on else None
                self.water = kept["water"] if self.water_on else []
                self.measured = kept["measured"] if self.water_on else []
        else:
            self.surge_on = self.water_on = False

    async def _async_station(self, option: str, load: Callable[..., Any], reach: float) -> Any:
        """The station chosen, or the closest one if it is close enough."""
        choice = self.config_entry.options.get(option, AUTOMATIC)
        if choice == NONE:
            return None
        automatic = choice == AUTOMATIC
        return await self.hass.async_add_executor_job(
            load, self.latitude, self.longitude, None if automatic else choice, reach if automatic else None
        )

    async def _async_update_data(self) -> dict[str, Any]:
        now = dt_util.utcnow().timestamp()
        await self._async_read_clouds(now)
        await self._async_learn_solar(now)
        if self.waves_on and now >= self._waves_next:
            # Not waited for: everything else is ready at once.
            self._waves_next = now + waves.RETRY
            self.config_entry.async_create_background_task(self.hass, self._async_read_waves(now), f"{DOMAIN} waves")
        if self.wave_log is not None and now >= self._seen_next:
            self._seen_next = now + waves.RETRY
            self.config_entry.async_create_background_task(self.hass, self._async_read_seen(now), f"{DOMAIN} waves seen")
        if self.surge_on and now >= self._surge_next:
            self._surge_next = now + sea.SURGE_EVERY
            self.config_entry.async_create_background_task(self.hass, self._async_read_surge(now), f"{DOMAIN} surge")
        if self.water_on and now >= self._water_next:
            self._water_next = now + sea.WATER_EVERY
            self.config_entry.async_create_background_task(self.hass, self._async_read_water(now), f"{DOMAIN} water")
        return await self.hass.async_add_executor_job(self._calculate, now, self._pressure(), self._cloud_now(now))

    # -- the waves, if they were chosen ------------------------------------------------

    @property
    def _waves_for(self) -> list[float]:
        return [round(self.latitude, 3), round(self.longitude, 3)]

    async def _async_read_waves(self, now: float) -> None:
        """A few times a day. If it fails the last forecast stays, and it is tried again."""
        session = async_get_clientsession(self.hass)
        try:
            stretch = await self.hass.async_add_executor_job(waves.load_stretch, self.latitude, self.longitude)
            if stretch is not None:
                found = await waves.fetch_shore(session, *stretch, now)
                found["relief"] = await self.hass.async_add_executor_job(waves.relief, stretch[0])
            else:
                found = await waves.fetch_open_sea(session, self.latitude, self.longitude, now)
        except (aiohttp.ClientError, TimeoutError, waves.WavesError, KeyError, TypeError, ValueError) as err:
            _LOGGER.debug("No wave forecast: %s", err)
            self.waves_problem = "unreachable"
            return
        self._waves_next = now + waves.EVERY
        self.waves_problem = None if found else "inland"
        self.waves = found
        if found:
            await self._waves_store.async_save({"for": self._waves_for, "forecast": found})
            await self._async_log_run(found, now)

    async def _async_wave_log(self) -> None:
        """The record for this stretch of shore, and in it the forecast that is still there."""
        self._stretch = await self.hass.async_add_executor_job(waves.load_stretch, self.latitude, self.longitude)
        if self._stretch is None:
            return
        stretch = self._stretch[0]
        self.wave_log = WaveLog([stretch[i].label for i in waves.places(stretch)])
        self.wave_log.load(*[await store.async_load() for store in self._log_stores])
        self._seen_next = self.wave_log.asked + waves.SEEN_EVERY
        if self.waves:
            await self._async_log_run(self.waves, dt_util.utcnow().timestamp())

    def _labels(self, forecast: dict[str, Any]) -> list[str]:
        return [self._stretch[0][spot["site"]].label for spot in forecast["spots"]]

    async def _async_log_run(self, forecast: dict[str, Any], now: float) -> None:
        if self.wave_log is None or forecast["source"] != "scripps":
            return
        if self.wave_log.add_run(forecast, self._labels(forecast)):
            self.wave_log.trim(now)
            await self._log_stores[1].async_save(self.wave_log.keep_runs())

    async def _async_read_seen(self, now: float) -> None:
        """What the waves were. If it fails, what is known stays."""
        stretch, home = self._stretch
        try:
            found = await waves.fetch_seen(async_get_clientsession(self.hass), self.wave_log, stretch[home].label, now)
        except (aiohttp.ClientError, TimeoutError, waves.WavesError) as err:
            _LOGGER.debug("No wave estimates: %s", err)
            return
        if found * 2 > self.wave_log.wide:
            self._seen_next = now + waves.SEEN_EVERY
            self.wave_log.asked = now
        self.wave_log.trim(now)
        await self._log_stores[0].async_save(self.wave_log.keep_seen())

    # -- the sea above the tide and its temperature, if they were chosen ------------------

    async def _async_read_surge(self, now: float) -> None:
        """If it fails, what is there serves for as long as it reaches."""
        try:
            found = await sea.fetch_surge(
                async_get_clientsession(self.hass), self.sea_near["surge"][0], self.sea_near["beside"], now, self.surge
            )
        except (aiohttp.ClientError, TimeoutError, waves.WavesError, ValueError) as err:
            _LOGGER.debug("No sea level forecast: %s", err)
            self._surge_next = now + waves.RETRY
            return
        if found:
            self.surge = found
            await self._async_keep_sea()

    async def _async_read_water(self, now: float) -> None:
        """What a gauge measures every hour, and the forecast once a day."""
        session = async_get_clientsession(self.hass)
        if gauge := self.sea_near["gauge"]:
            try:
                self.measured = await sea.fetch_measured(session, gauge[0], now)
            except (aiohttp.ClientError, TimeoutError, KeyError, ValueError) as err:
                _LOGGER.debug("No water temperature: %s", err)
        newest = self.water[-1]["run"] if self.water else 0.0
        try:
            found = await sea.fetch_water(session, self.sea_near["water"], now, newest, self.measured)
        except (aiohttp.ClientError, TimeoutError, waves.WavesError, KeyError, IndexError, ValueError) as err:
            _LOGGER.debug("No water temperature forecast: %s", err)
        else:
            if found:
                self.water = [*self.water, found][-sea.KEEP_RUNS:]
        await self._async_keep_sea()

    async def _async_keep_sea(self) -> None:
        await self._sea_store.async_save(
            {"for": self.sea_near, "surge": self.surge, "water": self.water, "measured": self.measured}
        )
        if self.data:
            now = dt_util.utcnow().timestamp()
            self.async_set_updated_data(self.data | {"sea": self._sea(now)})

    def _sea(self, now: float) -> dict[str, float | None]:
        """What the sensors show."""
        above = sea.surge_at(self.surge, now) if self.surge_on else None
        height = self.tide.height(now) if self.tide else None
        change = self._water_change(now)
        latest = self.measured[-1] if self.measured and now - self.measured[-1][0] < 3 * 3600 else None

        def water(when: float, before: float) -> float | None:
            """What the last run up to a moment said about another."""
            run = next((run for run in reversed(self.water) if run["run"] <= before), None)
            value = sea.water_at(run, when) if run else None
            return None if value is None else round(value, 2)

        return {
            "above": None if above is None else round(above, 3),
            "level": None if above is None or height is None else round(height + above, 3),
            "water": latest[1] if latest else None,
            "water_change": None if change is None else round(change[0], 2),
            "water_trend": None if change is None else "steady" if abs(change[0]) < sea.STEADY
            else "warming" if change[0] > 0 else "cooling",
            "water_ahead": water(now + 2 * DAY, now),
            "water_was": water(now, now - 2 * DAY),
        }

    # -- the weather, if one was chosen ------------------------------------------------

    def _pressure(self) -> float | None:
        """Sea-level air pressure in hPa."""
        state = self.hass.states.get(self.weather) if self.weather else None
        if state is None:
            return None
        try:
            value = float(state.attributes["pressure"])
            unit = state.attributes.get("pressure_unit", "hPa")
            value = PressureConverter.convert(value, unit, "hPa")
        except (KeyError, TypeError, ValueError, HomeAssistantError):
            return None
        return value if 870 < value < 1090 else None

    def _cloud_now(self, now: float) -> float | None:
        state = self.hass.states.get(self.weather) if self.weather else None
        if state is not None and isinstance(cover := state.attributes.get("cloud_coverage"), int | float):
            return float(cover)
        return self.cloud_at(now)

    async def _async_read_clouds(self, now: float) -> None:
        """The hourly cloud forecast, twice an hour. Without one the rest carries on."""
        if not self.weather or now - self._forecast_at < 1700:
            return
        state = self.hass.states.get(self.weather)
        if state is None or state.state in NOT_READY:
            return
        if not state.attributes.get("supported_features", 0) & WeatherEntityFeature.FORECAST_HOURLY:
            self.clouds = []
            return
        try:
            answer = await self.hass.services.async_call(
                WEATHER_DOMAIN, "get_forecasts", {"entity_id": self.weather, "type": "hourly"},
                blocking=True, return_response=True,
            )
        except HomeAssistantError as err:
            _LOGGER.debug("No cloud forecast: %s", err)
            return
        hours = []
        for hour in (answer or {}).get(self.weather, {}).get("forecast") or []:
            when = dt_util.parse_datetime(str(hour.get("datetime")))
            cover = hour.get("cloud_coverage")
            if when is not None and isinstance(cover, int | float):
                hours.append((dt_util.as_utc(when).timestamp(), float(cover)))
        # What was forecast for the hours gone by still counts for today.
        ahead = min((when for when, _ in hours), default=now)
        kept = [(when, cover) for when, cover in self.clouds if now - 36 * 3600 < when < ahead - 1800]
        self.clouds = kept + sorted(hours)
        # An empty forecast is asked for again at the next update.
        if hours:
            self._forecast_at = now
            await self._async_fill_clouds(now)
            await self._clouds_store.async_save({"for": self.weather, "clouds": self.clouds})

    async def _async_fill_clouds(self, now: float) -> None:
        """Once per start: hours of today that no forecast was kept for, from the clouds there were."""
        if self._clouds_filled or "recorder" not in self.hass.config.components:
            return
        self._clouds_filled = True
        midnight = self._midnight(now)
        known = [when for when, _ in self.clouds]
        missing = [when for i in range(25) if (when := midnight + i * 3600) < now - 1800
                   and all(abs(when - other) > 1800 for other in known)]
        if not missing:
            return
        from homeassistant.components.recorder import get_instance
        from homeassistant.components.recorder.history import state_changes_during_period

        try:
            found = await get_instance(self.hass).async_add_executor_job(
                state_changes_during_period, self.hass, dt_util.utc_from_timestamp(midnight),
                dt_util.utc_from_timestamp(now), self.weather, False, False, None, True,
            )
        except HomeAssistantError as err:
            _LOGGER.debug("No cloud history: %s", err)
            return
        seen = [(state.last_updated_timestamp, float(cover)) for state in found.get(self.weather, [])
                if isinstance(cover := state.attributes.get("cloud_coverage"), int | float)]
        for when in missing:
            # What was reported last by then, or soon after.
            last = max((s for s in seen if s[0] <= when + 1800), default=None)
            if last and when - last[0] <= 3 * 3600:
                self.clouds.append((when, last[1]))
        self.clouds.sort()

    async def _async_learn_solar(self, now: float) -> None:
        """Once a day, how much the panels made in each hour of the last two weeks."""
        today = self._local(now).date()
        if not self.solar or self._learned_on == today or "recorder" not in self.hass.config.components:
            return
        from homeassistant.components.recorder import get_instance
        from homeassistant.components.recorder.statistics import statistics_during_period

        end = self._midnight(now)
        try:
            found = await get_instance(self.hass).async_add_executor_job(
                statistics_during_period, self.hass, dt_util.utc_from_timestamp(end - LEARN_DAYS * DAY),
                dt_util.utc_from_timestamp(end), {self.solar}, "hour", {"energy": "kWh"}, {"change"},
            )
        except HomeAssistantError as err:
            _LOGGER.debug("No solar history: %s", err)
            return
        made = [(row["start"], row["change"]) for row in found.get(self.solar, []) if row.get("change") is not None]
        self.panels = await self.hass.async_add_executor_job(
            Panels, lambda when: self.sky.altitude("Sun", when), made
        )
        if self.panels.share:
            self._learned_on = today

    @callback
    def async_weather_changed(self, event: Event[EventStateChangedData]) -> None:
        """The weather often starts later than this does: use it as soon as it is there."""
        old, new = event.data["old_state"], event.data["new_state"]
        if new is None or new.state in NOT_READY or (old is not None and old.state not in NOT_READY):
            return
        self.config_entry.async_create_background_task(self.hass, self._async_catch_up(), f"{DOMAIN} weather")

    async def _async_catch_up(self) -> None:
        """Ask at once, and a little later if the forecast itself is not ready."""
        self._catching_up = True
        try:
            for wait in CATCH_UP:
                await asyncio.sleep(wait)
                self._forecast_at = 0.0
                await self.async_refresh()
                if self._forecast_at:
                    break
        finally:
            self._catching_up = False

    @property
    def waiting(self) -> bool:
        """Whether a weather entity was chosen that is not there yet."""
        if self._catching_up:
            return True
        state = self.hass.states.get(self.weather) if self.weather else None
        return bool(self.weather) and (state is None or state.state in NOT_READY)

    def cloud_at(self, when: float) -> float | None:
        """Forecast cloud cover in percent, if the forecast reaches that far."""
        near = min(self.clouds, key=lambda hour: abs(hour[0] - when), default=None)
        return near[1] if near and abs(near[0] - when) <= 5400 else None

    # -- off the event loop from here on -----------------------------------------------

    def _local(self, when: float) -> datetime:
        """The time there."""
        return datetime.fromtimestamp(when, self.zone)

    def _midnight(self, now: float) -> float:
        """When today began there."""
        return self._local(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()

    def _calculate(self, now: float, pressure: float | None, cloud: float | None) -> dict[str, Any]:
        midnight = self._midnight(now)
        today = self._local(now).date()
        if self._events_on != today:
            self.events = self.sky.events(now - DAY)
            self.pools = self._tide_pools(now)
            self._events_on = today
        night = self.sky.night(now)
        planets = {}
        for name in (*PLANETS, *FAINT_PLANETS):
            planets[name] = {
                **self.sky.position(name, now),
                "rise": self.sky.next_rise(name, now),
                "set": self.sky.next_set(name, now),
                "highest": self.sky.next_transit(name, now),
            }
        sun_altitude = self.sky.altitude("Sun", now)
        moon = self.sky.moon(now)
        moon |= {"rise": self.sky.next_rise("Moon", now), "set": self.sky.next_set("Moon", now),
                 "highest": self.sky.next_transit("Moon", now)}
        day = today.timetuple().tm_yday
        clear = sun.uv_index(sun_altitude, self.latitude, self.longitude, self.elevation, day)
        power = sun.solar_power(sun_altitude)
        uv_through, power_through = sun.cloud_factor(cloud) if cloud is not None else (None, None)
        index = clear if uv_through is None else clear * uv_through
        curve = self.uv_curve(midnight)
        data: dict[str, Any] = {
            "now": now,
            "night": night,
            "day": self._day(midnight, now),
            "planets": planets,
            "moon": moon,
            "sun_altitude": sun_altitude,
            "cloud": cloud,
            "uv_clear": round(clear, 1),
            "uv": round(index, 1),
            "uv_peak": round(max(point[1] for point in curve), 1),
            "power_clear": round(power),
            "power": round(power if power_through is None else power * power_through),
            "burn": {skin: sun.burn_minutes(curve, now, skin) if index > 0 else None for skin in sun.BURN_DOSE},
            "night_cloud": self._night_cloud(night),
        }
        if self.panels is not None and self.panels.share:
            data["solar"] = self._solar(now, midnight, cloud)
        if self.station is not None:
            data["tide"] = self._tide(now, pressure)
            if self.surge_on or self.water_on:
                data["sea"] = self._sea(now)
        if self.current_station is not None:
            data["current"] = self._current(now)
        return data

    def _solar(self, now: float, midnight: float, cloud: float | None) -> dict[str, Any]:
        """What the panels should make, hour by hour, today and the next two days."""
        ends = [self._midnight(midnight + (n + 0.5) * DAY) for n in range(4)]
        first = midnight // 3600 * 3600
        hours = [(first + i * 3600, self.panels.energy(first + i * 3600, self.cloud_at(first + (i + 0.5) * 3600)))
                 for i in range(round((ends[3] - first) / 3600))]
        this = now // 3600 * 3600

        def total(start: float, end: float) -> float:
            return round(sum(energy for when, energy in hours if start <= when < end), 2)

        by_hour = dict(hours)
        left = total(this + 3600, ends[1]) + by_hour.get(this, 0.0) * (1 - (now - this) / 3600)
        return {
            "hours": [(when, round(energy, 3)) for when, energy in hours],
            "today": total(first, ends[1]), "left": round(left, 2), "tomorrow": total(ends[1], ends[2]),
            "this_hour": round(by_hour.get(this, 0.0), 2), "next_hour": round(by_hour.get(this + 3600, 0.0), 2),
            "power": round(self.panels.power(now, cloud)), "days": self.panels.days,
        }

    def _day(self, midnight: float, now: float) -> dict[str, Any]:
        """Today's Sun, and how the day compares with yesterday's."""
        day = self.sky.day(midnight + DAY / 2)
        before = self.sky.day(midnight - DAY / 2)

        def length(of: dict[str, float | None]) -> float | None:
            return None if of["sunrise"] is None or of["sunset"] is None else of["sunset"] - of["sunrise"]

        long, was = length(day), length(before)
        tomorrow = self.sky.day(midnight + 1.5 * DAY)
        golden = next(
            ((a, b) for a, b in (
                (day["blue_start"], day["golden_start"]), (day["golden_end"], day["blue_end"]),
                (tomorrow["blue_start"], tomorrow["golden_start"]),
            ) if a is not None and b is not None and b > now),
            None,
        )
        return {**day, "length": long, "change": None if long is None or was is None else long - was, "golden": golden}

    def _tide_pools(self, now: float) -> list[Turn]:
        """The lowest lows of the next two months that fall in daylight."""
        if self.station is None:
            return []
        model = TideModel(self.station, now, now + 60 * DAY)
        return [low for low in model.lowest_lows() if self.sky.altitude("Sun", low.time) > -3]

    def _night_cloud(self, night: dict[str, float | None]) -> int | None:
        start, end = night["dark"] or night["sunset"], night["dawn"] or night["sunrise"]
        if start is None or end is None:
            return None
        covers = [cover for when, cover in self.clouds if start - 1800 <= when <= end + 1800]
        return round(sum(covers) / len(covers)) if covers else None

    def _tide(self, now: float, pressure: float | None) -> dict[str, Any]:
        if self.tide is None or not self.tide.start + 1.5 * DAY < now < self.tide.end - 7.5 * DAY:
            self.tide = TideModel(self.station, now - 2 * DAY, now + 9 * DAY)
        model = self.tide
        height = model.height(now)
        ahead = [turn for turn in model.turns if turn.time > now]
        behind = [turn for turn in model.turns if turn.time <= now]
        following = ahead[0] if ahead else None
        last = behind[-1] if behind else None
        percent = None
        if following and last and following.height != last.height:
            low, high = sorted((following.height, last.height))
            percent = round(100 * min(1.0, max(0.0, (height - low) / (high - low))))
        lift = None if pressure is None else (MEAN_PRESSURE - pressure) * 0.00995
        return {
            "height": round(height, 3),
            "rising": following.high if following else None,
            "percent": percent,
            "last": last,
            "next_high": next((turn for turn in ahead if turn.high), None),
            "next_low": next((turn for turn in ahead if not turn.high), None),
            "pressure_lift": None if lift is None else round(lift, 3),
        }

    def _current(self, now: float) -> dict[str, Any]:
        if self.current is None or not self.current.start + 1.5 * DAY < now < self.current.end - 2.5 * DAY:
            self.current = CurrentModel(self.current_station, now - 2 * DAY, now + 4 * DAY)
        speed = self.current.speed(now)
        kind = SLACK if abs(speed) < 0.1 else FLOOD if speed > 0 else EBB
        station = self.current_station
        ahead = [moment for moment in self.current.moments if moment.time > now]
        return {
            "speed": round(speed, 2),
            "kind": kind,
            "direction": {FLOOD: station.flood, EBB: station.ebb}.get(kind),
            **{f"next_{name}": next((m for m in ahead if m.kind == name), None) for name in (SLACK, FLOOD, EBB)},
        }

    def uv_curve(self, midnight: float) -> list[list[float]]:
        """The day's sunlight every 15 minutes: time, UV, watts, and both under the forecast clouds."""
        day = self._local(midnight + DAY / 2).timetuple().tm_yday
        out = []
        for i in range(97):
            when = midnight + i * 900
            height = self.sky.altitude("Sun", when)
            index = sun.uv_index(height, self.latitude, self.longitude, self.elevation, day)
            power = sun.solar_power(height)
            cover = self.cloud_at(when)
            uv_through, power_through = sun.cloud_factor(cover) if cover is not None else (None, None)
            out.append([
                when, round(index, 2), round(power),
                None if uv_through is None else round(index * uv_through, 2),
                None if power_through is None else round(power * power_through),
            ])
        return out

    # -- for the cards -----------------------------------------------------------------

    def tide_card(self) -> dict[str, Any] | None:
        """The curve from yesterday to a week ahead, every 15 minutes."""
        if self.station is None or self.tide is None:
            return None
        now = dt_util.utcnow().timestamp()
        start = (now - DAY) // 900 * 900
        station = self.station
        return {
            "station": station.name,
            "place": station.place,
            "distance": round(station.distance, 1),
            "datum": station.datum,
            "credit": station.credit,
            "free": station.free,
            "start": start,
            "step": 900,
            "heights": [round(self.tide.height(start + i * 900), 3) for i in range(769)],
            "turns": [[round(t.time), round(t.height, 3), t.high] for t in self.tide.turns
                      if start <= t.time <= start + 768 * 900],
            "pools": [[round(t.time), round(t.height, 3)] for t in self.pools if t.time > now][:3],
            "pressure_lift": (self.data or {}).get("tide", {}).get("pressure_lift"),
            "surge": self._surge_card(start, now),
            "water": self._water_card(now),
        }

    def _surge_card(self, start: float, now: float) -> dict[str, Any] | None:
        """How far above the tide, for as long as it is forecast. Not if that ends within a day."""
        kept = self.surge if self.surge_on else None
        if not kept or sea.surge_at(kept, now + DAY) is None:
            return None
        skip = max(0, int((start - kept["start"]) // sea.HALF_HOUR))
        return {"start": kept["start"] + skip * sea.HALF_HOUR, "step": sea.HALF_HOUR, "above": kept["surge"][skip:]}

    def _water_change(self, now: float) -> tuple[float, float] | None:
        """How many degrees C the water should change in the next two or three days, and by when."""
        run = self.water[-1] if self.water_on and self.water else None
        if not run or (today := sea.water_at(run, now)) is None:
            return None
        end = run["run"] + (sea.STEPS - 1) * sea.STEP
        # The means of the last hours, as it goes up and down a little with the Sun and the tide.
        last = sum(run["water"][-4:]) / 4
        return (last - today, end - 4.5 * 3600) if end - now > DAY else None

    def _water_card(self, now: float) -> list[float] | None:
        change = self._water_change(now)
        return [round(change[0], 1), change[1]] if change else None

    def current_card(self) -> dict[str, Any] | None:
        """The current from yesterday to three days ahead, every 10 minutes."""
        if self.current_station is None or self.current is None:
            return None
        now = dt_util.utcnow().timestamp()
        start = (now - DAY) // 600 * 600
        station = self.current_station
        return {
            "station": station.name,
            "place": station.place,
            "distance": round(station.distance, 1),
            "flood": station.flood,
            "ebb": station.ebb,
            "credit": station.credit,
            "start": start,
            "step": 600,
            "speeds": [round(self.current.speed(start + i * 600), 3) for i in range(577)],
            "moments": [[round(m.time), round(m.speed, 2), m.kind] for m in self.current.moments
                        if start <= m.time <= start + 576 * 600],
        }

    def waves_card(self, whole: bool = False) -> dict[str, Any] | None:
        """The wave forecast, along the shore where there is one for it, and what the waves were."""
        if not self.waves_on or self.waves_problem == "inland":
            return None
        now = dt_util.utcnow().timestamp()
        kept = self.waves
        if kept is None or kept["start"] + kept["step"] * (len(kept["spots"][0]["height"]) - 1) < now + 6 * 3600:
            return {"spots": [], "problem": self.waves_problem, "waiting": self.waves_problem is None}
        if self.wave_log is None or kept["source"] != "scripps":
            return dict(kept)
        where = {label: i for i, label in enumerate(self.wave_log.labels)}
        places = [where.get(label) for label in self._labels(kept)]
        return kept | {
            "seen": self.wave_log.recent(places, now),
            "past": self.wave_log.past(places, now, LONG if whole else SHORT),
        }

    def sky_card(self) -> dict[str, Any]:
        """Tonight's paths across the sky, and what is coming up."""
        now = dt_util.utcnow().timestamp()
        night = self.sky.night(now)
        start = night["sunset"] or now // 900 * 900
        end = night["sunrise"] or start + DAY / 2
        shown = ("Moon", *PLANETS)
        view = now if start <= now <= end else (night["dark"] or start) + 1800
        return {
            "now": now,
            "night": night,
            "start": start,
            "step": 900,
            "tracks": self.sky.tracks(start, end, shown),
            "view": view,
            "stars": self.sky.stars(view),
            "moon": (self.data or {}).get("moon"),
            "planets": (self.data or {}).get("planets"),
            "month": self.sky.phases(self._week_start(), 35),
            "south": self.latitude < 0,
            "declination": self.sky.declination(now),
            "clouds": [[when, cover] for when, cover in self.clouds if start - 3600 <= when <= end + 3600],
            "night_cloud": (self.data or {}).get("night_cloud"),
            "events": [event.as_dict() | {"cloud": self.cloud_at(event.time)}
                       for event in self.events if max(event.end, event.time) > now][:60],
        }

    def _week_start(self) -> float:
        """Noon on the last Sunday."""
        noon = self._local(dt_util.utcnow().timestamp()).replace(hour=12, minute=0, second=0, microsecond=0)
        return (noon - timedelta(days=(noon.weekday() + 1) % 7)).timestamp()

    def sun_card(self) -> dict[str, Any]:
        """Today's sunlight, and the length of the days through the year."""
        midnight = self._midnight(dt_util.utcnow().timestamp())
        noon = midnight + DAY / 2
        return {
            "curve": self.uv_curve(midnight),
            "uv": (self.data or {}).get("uv"),
            "uv_clear": (self.data or {}).get("uv_clear"),
            "uv_peak": (self.data or {}).get("uv_peak"),
            "power": (self.data or {}).get("power"),
            "cloud": (self.data or {}).get("cloud"),
            "burn": (self.data or {}).get("burn"),
            "skin": self.skin,
            "doses": sun.BURN_DOSE,
            "strength": sun.WATTS_PER_INDEX,
            "day": (self.data or {}).get("day"),
            "year": self.sky.year(noon),
            "today": midnight,
        }
