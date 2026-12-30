"""One click to set up: everything follows from where home is."""

from __future__ import annotations

from typing import Any
from zoneinfo import available_timezones

import voluptuous as vol

from homeassistant.components.weather import WeatherEntityFeature
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME, CONF_TIME_ZONE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    LocationSelector,
    LocationSelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
from homeassistant.util.unit_conversion import DistanceConverter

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
from .currents import FILE as CURRENTS
from .tides import nearby


def _likely_weather(hass: HomeAssistant) -> str | None:
    """A weather entity with an hourly forecast, to suggest."""
    for state in hass.states.async_all("weather"):
        if state.attributes.get("supported_features", 0) & WeatherEntityFeature.FORECAST_HOURLY:
            return state.entity_id
    return None


async def _likely_solar(hass: HomeAssistant) -> str | None:
    """The solar meter of the Energy dashboard, to suggest."""
    if "energy" not in hass.config.components:
        return None
    from homeassistant.components.energy.data import async_get_manager

    for source in ((await async_get_manager(hass)).data or {}).get("energy_sources", []):
        if source["type"] == "solar" and source["stat_energy_from"].startswith("sensor."):
            return source["stat_energy_from"]
    return None


async def _schema(
    hass: HomeAssistant, options: dict[str, Any], first: bool, latitude: float, longitude: float
) -> vol.Schema:
    unit = hass.config.units.length_unit
    long_unit = "km" if unit in ("km", "m") else "mi"

    def away(km: float) -> str:
        return f"{DistanceConverter.convert(km, 'km', long_unit):,.0f} {long_unit}"

    async def pick(option: str, reach: float, *file: str) -> SelectSelector:
        """The closest stations to choose from, with what automatic would take."""
        stations = await hass.async_add_executor_job(
            nearby, latitude, longitude, 25, *file
        )
        first = stations[0]
        automatic = f"Automatic: {first['name']} ({away(first['km'])})"
        if first["km"] > reach:
            automatic = f"Automatic: none, as the closest station is {away(first['km'])} away"
        choices = [SelectOptionDict(value=AUTOMATIC, label=automatic), SelectOptionDict(value=NONE, label="None")]
        choices += [
            SelectOptionDict(value=s["id"], label=f"{s['name']}, {s['place']} ({away(s['km'])})") for s in stations
        ]
        chosen = options.get(option, AUTOMATIC)
        if chosen not in {choice["value"] for choice in choices}:
            choices.append(SelectOptionDict(value=chosen, label=chosen))
        return SelectSelector(SelectSelectorConfig(options=choices, mode=SelectSelectorMode.DROPDOWN))

    weather = options.get(CONF_WEATHER) or (_likely_weather(hass) if first else None)
    solar = options.get(CONF_SOLAR) or (await _likely_solar(hass) if first else None)
    return vol.Schema(
        {
            vol.Required(CONF_STATION, default=options.get(CONF_STATION, AUTOMATIC)): await pick(
                CONF_STATION, TIDE_REACH_KM
            ),
            vol.Required(CONF_CURRENT, default=options.get(CONF_CURRENT, AUTOMATIC)): await pick(
                CONF_CURRENT, CURRENT_REACH_KM, CURRENTS
            ),
            vol.Required(CONF_SURGE, default=bool(options.get(CONF_SURGE))): BooleanSelector(),
            vol.Required(CONF_WATER, default=bool(options.get(CONF_WATER))): BooleanSelector(),
            vol.Required(CONF_WAVES, default=bool(options.get(CONF_WAVES))): BooleanSelector(),
            vol.Optional(CONF_WEATHER, description={"suggested_value": weather}): EntitySelector(
                EntitySelectorConfig(domain="weather")
            ),
            vol.Optional(CONF_SOLAR, description={"suggested_value": solar}): EntitySelector(
                EntitySelectorConfig(domain="sensor", device_class="energy")
            ),
            vol.Required(CONF_SKIN, default=str(options.get(CONF_SKIN, DEFAULT_SKIN))): SelectSelector(
                SelectSelectorConfig(options=[str(i) for i in range(1, 7)], translation_key="skin")
            ),
        }
    )


class EarthConfigFlow(ConfigFlow, domain=DOMAIN):
    """Setting it up: home first, then any other places."""

    VERSION = 1

    def __init__(self) -> None:
        self._name = "Earth & Universe"
        self._data: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Home needs no answers. Once it is there, this adds another place."""
        if any(CONF_LOCATION not in entry.data for entry in self._async_current_entries()):
            return await self.async_step_place()
        return await self.async_step_choices(user_input)

    async def async_step_place(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Somewhere else."""
        if user_input is not None:
            self._name = user_input[CONF_NAME]
            self._data = {
                CONF_LOCATION: {key: user_input[CONF_LOCATION][key] for key in (CONF_LATITUDE, CONF_LONGITUDE)},
                CONF_TIME_ZONE: user_input[CONF_TIME_ZONE],
            }
            return await self.async_step_choices()
        home = {CONF_LATITUDE: self.hass.config.latitude, CONF_LONGITUDE: self.hass.config.longitude}
        zones = sorted(await self.hass.async_add_executor_job(available_timezones))
        return self.async_show_form(
            step_id="place",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME): str,
                    vol.Required(CONF_LOCATION, default=home): LocationSelector(LocationSelectorConfig(radius=False)),
                    vol.Required(CONF_TIME_ZONE, default=self.hass.config.time_zone): SelectSelector(
                        SelectSelectorConfig(options=zones, mode=SelectSelectorMode.DROPDOWN)
                    ),
                }
            ),
        )

    async def async_step_choices(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Everything is filled in already; the choices can be left as they are."""
        if user_input is not None:
            return self.async_create_entry(title=self._name, data=self._data, options=user_input)
        place = self._data.get(CONF_LOCATION) or {
            CONF_LATITUDE: self.hass.config.latitude, CONF_LONGITUDE: self.hass.config.longitude
        }
        # Home's weather says nothing about another place.
        schema = await _schema(
            self.hass, {}, not self._data, place[CONF_LATITUDE], place[CONF_LONGITUDE]
        )
        return self.async_show_form(step_id="choices", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Changing it later."""
        return EarthOptionsFlow()


class EarthOptionsFlow(OptionsFlow):
    """Changing it later."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The same choices."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        place = self.config_entry.data.get(CONF_LOCATION) or {
            CONF_LATITUDE: self.hass.config.latitude, CONF_LONGITUDE: self.hass.config.longitude
        }
        schema = await _schema(
            self.hass, dict(self.config_entry.options), False, place[CONF_LATITUDE], place[CONF_LONGITUDE]
        )
        return self.async_show_form(step_id="init", data_schema=schema)
