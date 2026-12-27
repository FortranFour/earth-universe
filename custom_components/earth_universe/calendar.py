"""What is coming up in the sky, as a calendar."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import EarthConfigEntry, EarthCoordinator
from .entity import EarthEntity
from .sky import Event


async def async_setup_entry(
    hass: HomeAssistant, entry: EarthConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the calendar."""
    async_add_entities([SkyCalendar(entry.runtime_data)])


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


class SkyCalendar(EarthEntity, CalendarEntity):
    """Eclipses, meteor showers, conjunctions, full moons and seasons."""

    _attr_translation_key = "sky_events"

    def __init__(self, coordinator: EarthCoordinator) -> None:
        super().__init__(coordinator, "sky_events", "sky")

    @property
    def event(self) -> CalendarEvent | None:
        """The one going on, or the next."""
        now = dt_util.now()
        ahead = [entry for entry in map(_entry, self.coordinator.events) if entry.end > now]
        return min(ahead, key=lambda entry: entry.start, default=None)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """The ones between two dates."""
        return [
            entry for entry in map(_entry, self.coordinator.events)
            if entry.end > start_date and entry.start < end_date
        ]
