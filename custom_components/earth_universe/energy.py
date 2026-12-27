"""The solar forecast, for Home Assistant's Energy dashboard."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util


async def async_get_solar_forecast(
    hass: HomeAssistant, config_entry_id: str
) -> dict[str, dict[str, float | int]] | None:
    """Watt-hours for each hour from today."""
    entry = hass.config_entries.async_get_entry(config_entry_id)
    if entry is None or entry.state is not ConfigEntryState.LOADED:
        return None
    if not (solar := entry.runtime_data.data.get("solar")):
        return None
    return {
        "wh_hours": {
            dt_util.utc_from_timestamp(start).isoformat(): round(energy * 1000) for start, energy in solar["hours"]
        }
    }
