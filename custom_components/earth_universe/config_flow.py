"""One click to set up: everything follows from where home is."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.weather import WeatherEntityFeature
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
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
    CONF_STATION,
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


async def _schema(hass: HomeAssistant, options: dict[str, Any], first: bool) -> vol.Schema:
    unit = hass.config.units.length_unit
    long_unit = "km" if unit in ("km", "m") else "mi"

    def away(km: float) -> str:
        return f"{DistanceConverter.convert(km, 'km', long_unit):,.0f} {long_unit}"

    async def pick(option: str, reach: float, *file: str) -> SelectSelector:
        """The closest stations to choose from, with what automatic would take."""
        stations = await hass.async_add_executor_job(
            nearby, hass.config.latitude, hass.config.longitude, 25, *file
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
    return vol.Schema(
        {
            vol.Required(CONF_STATION, default=options.get(CONF_STATION, AUTOMATIC)): await pick(
                CONF_STATION, TIDE_REACH_KM
            ),
            vol.Required(CONF_CURRENT, default=options.get(CONF_CURRENT, AUTOMATIC)): await pick(
                CONF_CURRENT, CURRENT_REACH_KM, CURRENTS
            ),
            vol.Optional(CONF_WEATHER, description={"suggested_value": weather}): EntitySelector(
                EntitySelectorConfig(domain="weather")
            ),
            vol.Required(CONF_SKIN, default=str(options.get(CONF_SKIN, DEFAULT_SKIN))): SelectSelector(
                SelectSelectorConfig(options=[str(i) for i in range(1, 7)], translation_key="skin")
            ),
        }
    )


class EarthConfigFlow(ConfigFlow, domain=DOMAIN):
    """Setting it up."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Everything is filled in already; the choices can be left as they are."""
        if user_input is not None:
            return self.async_create_entry(title="Earth & Universe", data={}, options=user_input)
        return self.async_show_form(step_id="user", data_schema=await _schema(self.hass, {}, True))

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
        return self.async_show_form(
            step_id="init", data_schema=await _schema(self.hass, dict(self.config_entry.options), False)
        )
