"""What every entity here has in common."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import EarthCoordinator

DEVICES = {"tides": "Tides", "currents": "Tidal current", "sky": "Sky", "sun": "Sunlight", "solar": "Solar panels"}


class EarthEntity(CoordinatorEntity[EarthCoordinator]):
    """Belongs to the tides, the sky or the sunlight."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EarthCoordinator, key: str, device: str) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{key}"
        station = {"tides": coordinator.station, "currents": coordinator.current_station}.get(device)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry_id}_{device}")},
            name=DEVICES[device] if coordinator.home else f"{coordinator.config_entry.title} {DEVICES[device].lower()}",
            manufacturer="Earth & Universe",
            model=station.name if station else "Calculated from the location",
            entry_type=DeviceEntryType.SERVICE,
        )
