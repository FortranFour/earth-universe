"""What is coming up in the sky, as a calendar."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from .coordinator import EarthConfigEntry, EarthCoordinator
from .entity import EarthEntity
from .sky import Event


async def async_setup_entry(
    hass: HomeAssistant, entry: EarthConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the calendar."""
    coordinator = entry.runtime_data
    calendars: list[CalendarEntity] = [SkyCalendar(coordinator)]
    if coordinator.pools:
        calendars.append(TidePoolCalendar(coordinator))
    async_add_entities(calendars)


def _local(when: float) -> datetime:
    return dt_util.as_local(dt_util.utc_from_timestamp(when))


def _entry(event: Event) -> CalendarEvent:
    start = _local(event.start)
    end = _local(event.end)
    return CalendarEvent(
        start=start,
        end=max(end, start + timedelta(minutes=30)),
        summary=event.title,
        description=event.detail,
        uid=f"{event.kind}-{round(event.time)}",
    )


class EarthCalendar(EarthEntity, CalendarEntity):
    """A calendar of worked-out moments."""

    def entries(self) -> list[CalendarEvent]:
        """All of them."""
        raise NotImplementedError

    @property
    def event(self) -> CalendarEvent | None:
        """The one going on, or the next."""
        now = dt_util.now()
        return min((e for e in self.entries() if e.end > now), key=lambda e: e.start, default=None)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """The ones between two dates."""
        return [e for e in self.entries() if e.end > start_date and e.start < end_date]


class SkyCalendar(EarthCalendar):
    """Eclipses, meteor showers, conjunctions, full moons and seasons."""

    _attr_translation_key = "sky_events"

    def __init__(self, coordinator: EarthCoordinator) -> None:
        super().__init__(coordinator, "sky_events", "sky")

    def entries(self) -> list[CalendarEvent]:
        """What the sky has coming."""
        return [_entry(event) for event in self.coordinator.events]


class TidePoolCalendar(EarthCalendar):
    """The lowest daylight tides, an hour either side."""

    _attr_translation_key = "tide_pools"

    def __init__(self, coordinator: EarthCoordinator) -> None:
        super().__init__(coordinator, "tide_pools", "tides")

    def entries(self) -> list[CalendarEvent]:
        """The next two months of them."""
        feet = self.hass.config.units is US_CUSTOMARY_SYSTEM
        found = []
        for low in self.coordinator.pools:
            height = f"{low.height * 3.28084:.1f} ft" if feet else f"{low.height:.2f} m"
            found.append(
                CalendarEvent(
                    start=_local(low.time - 3600), end=_local(low.time + 3600),
                    summary=f"Very low tide, {height}",
                    description=f"Lowest at {_local(low.time):%H:%M} at {self.coordinator.station.name}. "
                    "Check the surf, and never turn your back on the sea.",
                    uid=f"low-{round(low.time)}",
                )
            )
        return found
