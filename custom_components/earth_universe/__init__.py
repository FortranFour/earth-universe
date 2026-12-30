"""Earth & Universe: tides, the night sky and sunlight, worked out at home, and waves if you like."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_CORE_CONFIG_UPDATE, Platform
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, VERSION
from .coordinator import EarthConfigEntry, EarthCoordinator

PLATFORMS = [Platform.CALENDAR, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
STATIC = f"/{DOMAIN}_static"
CARDS: dict[str, Callable[[EarthCoordinator], Any]] = {
    "tide": EarthCoordinator.tide_card,
    "current": EarthCoordinator.current_card,
    "sky": EarthCoordinator.sky_card,
    "sun": EarthCoordinator.sun_card,
    "waves": EarthCoordinator.waves_card,
}


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the cards and answer them."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC, str(Path(__file__).parent / "www"), True)]
    )
    add_extra_js_url(hass, f"{STATIC}/earth-universe-cards.js?v={VERSION}")
    websocket_api.async_register_command(hass, ws_card)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: EarthConfigEntry) -> bool:
    """Start calculating."""
    coordinator = EarthCoordinator(hass, entry)
    if coordinator.weather:
        entry.async_on_unload(
            async_track_state_change_event(hass, coordinator.weather, coordinator.async_weather_changed)
        )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_reload))

    async def moved(_event: Event) -> None:
        """Home is somewhere else now, or keeps another time."""
        if not coordinator.home:
            return
        place = (hass.config.latitude, hass.config.longitude, float(hass.config.elevation or 0))
        if place != (coordinator.latitude, coordinator.longitude, coordinator.elevation):
            hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(hass.bus.async_listen(EVENT_CORE_CONFIG_UPDATE, moved))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload(hass: HomeAssistant, entry: EarthConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: EarthConfigEntry) -> bool:
    """Stop."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: EarthConfigEntry) -> None:
    """Leave nothing behind."""
    for name in ("waves", "wave_seen", "wave_runs", "sea", "clouds"):
        await Store(hass, 1, f"{DOMAIN}.{name}.{entry.entry_id}").async_remove()


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/card", vol.Required("card"): vol.In(list(CARDS)), vol.Optional("place"): str,
     vol.Optional("past"): bool}
)
@websocket_api.async_response
async def ws_card(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """What one of the cards draws."""
    entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
    # Home comes first, unless the card asks for another place.
    entries.sort(key=lambda entry: not entry.runtime_data.home)
    for entry in entries:
        if msg.get("place") in (None, "", entry.entry_id):
            # A wave card asks for the whole record when someone looks back.
            more = (True,) if msg.get("past") and msg["card"] == "waves" else ()
            data = await hass.async_add_executor_job(CARDS[msg["card"]], entry.runtime_data, *more)
            if data is not None:
                data |= {"zone": str(entry.runtime_data.zone), "home": entry.runtime_data.home,
                         "waiting": bool(data.get("waiting")) or entry.runtime_data.waiting}
            connection.send_result(msg["id"], data)
            return
    connection.send_error(msg["id"], "not_ready", "Earth & Universe is not set up or running")
