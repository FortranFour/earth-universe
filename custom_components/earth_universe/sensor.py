"""The sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    DEGREE,
    LIGHT_LUX,
    PERCENTAGE,
    EntityCategory,
    UnitOfEnergy,
    UnitOfIrradiance,
    UnitOfLength,
    UnitOfPower,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from .coordinator import EarthConfigEntry, EarthCoordinator
from .entity import EarthEntity
from .sky import FAINT_PLANETS, PLANETS
from .sun import uv_level


def _time(when: float | None) -> datetime | None:
    # To the minute, so that a time that has not changed does not look new.
    return None if when is None else dt_util.utc_from_timestamp(round(when / 60) * 60)


@dataclass(frozen=True, kw_only=True)
class EarthSensorDescription(SensorEntityDescription):
    """A sensor and where its value comes from."""

    device: str
    value: Callable[[EarthCoordinator], StateType | datetime]
    more: Callable[[EarthCoordinator], dict[str, Any]] | None = None


def _turn(name: str) -> dict[str, Callable[[EarthCoordinator], Any]]:
    def value(c: EarthCoordinator) -> datetime | None:
        turn = c.data["tide"][name]
        return _time(turn.time) if turn else None

    def height(c: EarthCoordinator) -> float | None:
        turn = c.data["tide"][name]
        return round(turn.height, 3) if turn else None

    return {"value": value, "height": height}


HIGH, LOW = _turn("next_high"), _turn("next_low")

TIDES = (
    EarthSensorDescription(
        key="tide_height", translation_key="tide_height", device="tides",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.METERS, suggested_display_precision=1,
        value=lambda c: c.data["tide"]["height"],
        more=lambda c: {
            "station": c.station.name, "place": c.station.place, "above": c.station.datum,
            "distance_km": round(c.station.distance, 1), "source": c.station.source, "license": c.station.license,
        },
    ),
    EarthSensorDescription(
        key="tide_state", translation_key="tide_state", device="tides", device_class=SensorDeviceClass.ENUM,
        options=["rising", "falling"],
        value=lambda c: {True: "rising", False: "falling"}.get(c.data["tide"]["rising"]),
    ),
    EarthSensorDescription(
        key="tide_percent", translation_key="tide_percent", device="tides", native_unit_of_measurement=PERCENTAGE,
        value=lambda c: c.data["tide"]["percent"],
    ),
    EarthSensorDescription(
        key="next_high_tide", translation_key="next_high_tide", device="tides",
        device_class=SensorDeviceClass.TIMESTAMP, value=HIGH["value"],
    ),
    EarthSensorDescription(
        key="next_high_tide_height", translation_key="next_high_tide_height", device="tides",
        device_class=SensorDeviceClass.DISTANCE, native_unit_of_measurement=UnitOfLength.METERS,
        suggested_display_precision=1, value=HIGH["height"],
    ),
    EarthSensorDescription(
        key="next_low_tide", translation_key="next_low_tide", device="tides",
        device_class=SensorDeviceClass.TIMESTAMP, value=LOW["value"],
    ),
    EarthSensorDescription(
        key="next_low_tide_height", translation_key="next_low_tide_height", device="tides",
        device_class=SensorDeviceClass.DISTANCE, native_unit_of_measurement=UnitOfLength.METERS,
        suggested_display_precision=1, value=LOW["height"],
    ),
)
SURGE = (
    EarthSensorDescription(
        key="sea_level", translation_key="sea_level", device="tides", device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfLength.METERS, suggested_display_precision=1,
        value=lambda c: c.data["sea"]["level"],
    ),
    EarthSensorDescription(
        key="sea_above", translation_key="sea_above", device="tides", device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfLength.METERS, suggested_display_precision=1,
        value=lambda c: c.data["sea"]["above"],
    ),
)
WATER = (
    EarthSensorDescription(
        key="water_trend", translation_key="water_trend", device="tides", device_class=SensorDeviceClass.ENUM,
        options=["warming", "steady", "cooling"], value=lambda c: c.data["sea"]["water_trend"],
        more=lambda c: {"change_c": c.data["sea"]["water_change"]},
    ),
    EarthSensorDescription(
        key="water", translation_key="water", device="tides", device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfTemperature.CELSIUS, suggested_display_precision=1,
        value=lambda c: c.data["sea"]["water"],
    ),
    EarthSensorDescription(
        key="water_ahead", translation_key="water_ahead", device="tides", device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfTemperature.CELSIUS, suggested_display_precision=1,
        value=lambda c: c.data["sea"]["water_ahead"],
    ),
    EarthSensorDescription(
        key="water_was", translation_key="water_was", device="tides", device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfTemperature.CELSIUS, suggested_display_precision=1,
        value=lambda c: c.data["sea"]["water_was"],
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


def _pool(c: EarthCoordinator) -> Any:
    now = dt_util.utcnow().timestamp()
    return next((low for low in c.pools if low.time > now), None)


POOLS = EarthSensorDescription(
    key="tide_pools", translation_key="tide_pools", device="tides", device_class=SensorDeviceClass.TIMESTAMP,
    value=lambda c: _time(low.time) if (low := _pool(c)) else None,
    more=lambda c: {"height_m": round(low.height, 2)} if (low := _pool(c)) else {},
)
PRESSURE = EarthSensorDescription(
    key="tide_pressure", translation_key="tide_pressure", device="tides",
    device_class=SensorDeviceClass.DISTANCE, native_unit_of_measurement=UnitOfLength.METERS,
    suggested_display_precision=2, entity_registry_enabled_default=False,
    value=lambda c: c.data["tide"]["pressure_lift"],
)


def _moment(name: str) -> dict[str, Callable[[EarthCoordinator], Any]]:
    def value(c: EarthCoordinator) -> datetime | None:
        moment = c.data["current"][f"next_{name}"]
        return _time(moment.time) if moment else None

    def speed(c: EarthCoordinator) -> float | None:
        moment = c.data["current"][f"next_{name}"]
        return round(abs(moment.speed), 2) if moment else None

    return {"value": value, "speed": speed}


def _knots(key: str, value: Callable[[EarthCoordinator], Any], **more: Any) -> EarthSensorDescription:
    return EarthSensorDescription(
        key=key, translation_key=key, device="currents", device_class=SensorDeviceClass.SPEED,
        native_unit_of_measurement=UnitOfSpeed.KNOTS, suggested_unit_of_measurement=UnitOfSpeed.KNOTS,
        suggested_display_precision=1, value=value, **more,
    )


CURRENTS = (
    _knots(
        "current_speed", lambda c: abs(c.data["current"]["speed"]), state_class=SensorStateClass.MEASUREMENT,
        more=lambda c: {
            "station": c.current_station.name, "place": c.current_station.place,
            "distance_km": round(c.current_station.distance, 1), "source": c.current_station.source,
        },
    ),
    EarthSensorDescription(
        key="current_state", translation_key="current_state", device="currents", device_class=SensorDeviceClass.ENUM,
        options=["flood", "slack", "ebb"], value=lambda c: c.data["current"]["kind"],
    ),
    EarthSensorDescription(
        key="current_direction", translation_key="current_direction", device="currents",
        native_unit_of_measurement=DEGREE, value=lambda c: c.data["current"]["direction"],
    ),
    EarthSensorDescription(
        key="next_slack", translation_key="next_slack", device="currents",
        device_class=SensorDeviceClass.TIMESTAMP, value=_moment("slack")["value"],
    ),
    EarthSensorDescription(
        key="next_flood", translation_key="next_flood", device="currents",
        device_class=SensorDeviceClass.TIMESTAMP, value=_moment("flood")["value"],
    ),
    _knots("next_flood_speed", _moment("flood")["speed"]),
    EarthSensorDescription(
        key="next_ebb", translation_key="next_ebb", device="currents",
        device_class=SensorDeviceClass.TIMESTAMP, value=_moment("ebb")["value"],
    ),
    _knots("next_ebb_speed", _moment("ebb")["speed"]),
)


def _planet(name: str) -> EarthSensorDescription:
    return EarthSensorDescription(
        key=name.lower(), translation_key=name.lower(), device="sky", native_unit_of_measurement=DEGREE,
        suggested_display_precision=0, entity_registry_enabled_default=name in PLANETS,
        value=lambda c: round(c.data["planets"][name]["altitude"]),
        more=lambda c: {
            **{k: c.data["planets"][name][k] for k in ("azimuth", "magnitude", "constellation")},
            "rises": _time(c.data["planets"][name]["rise"]), "sets": _time(c.data["planets"][name]["set"]),
            "highest": _time(c.data["planets"][name]["highest"]),
        },
    )


def _coming(*kinds: str) -> dict[str, Any]:
    def first(c: EarthCoordinator) -> Any:
        now = dt_util.utcnow().timestamp()
        return next((e for e in c.events if e.kind in kinds and max(e.end, e.time) > now), None)

    def value(c: EarthCoordinator) -> datetime | None:
        event = first(c)
        return _time(event.time) if event else None

    def more(c: EarthCoordinator) -> dict[str, Any]:
        event = first(c)
        if event is None:
            return {}
        return {
            "title": event.title, "detail": event.detail, "starts": _time(event.start), "ends": _time(event.end),
            "forecast_cloud": c.cloud_at(event.time),
        }

    return {"value": value, "more": more, "device_class": SensorDeviceClass.TIMESTAMP, "device": "sky"}


def _visible(c: EarthCoordinator) -> list[str]:
    if c.data["sun_altitude"] > -6:
        return []
    return [name for name in ("Moon", *PLANETS)
            if (c.data["moon"] if name == "Moon" else c.data["planets"][name])["altitude"] > 5]


SKY = (
    *(_planet(name) for name in (*PLANETS, *FAINT_PLANETS)),
    EarthSensorDescription(
        key="visible", translation_key="visible", device="sky",
        value=lambda c: ", ".join(_visible(c)) or "None",
    ),
    EarthSensorDescription(
        key="moon_illumination", translation_key="moon_illumination", device="sky",
        native_unit_of_measurement=PERCENTAGE, suggested_display_precision=0,
        value=lambda c: round(c.data["moon"]["illumination"]),
        more=lambda c: {
            **{k: c.data["moon"][k] for k in ("altitude", "azimuth", "constellation", "age", "waxing", "distance_km")},
            "next_new": _time(c.data["moon"]["next_new"]), "next_full": _time(c.data["moon"]["next_full"]),
            "next_first_quarter": _time(c.data["moon"]["next_first"]),
            "next_last_quarter": _time(c.data["moon"]["next_last"]), "highest": _time(c.data["moon"]["highest"]),
        },
    ),
    EarthSensorDescription(
        key="moonlight", translation_key="moonlight", device="sky", device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX, suggested_display_precision=2,
        value=lambda c: round(c.data["moon"]["light"], 2),
    ),
    EarthSensorDescription(
        key="moonrise", translation_key="moonrise", device="sky", device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda c: _time(c.data["moon"]["rise"]),
    ),
    EarthSensorDescription(
        key="moonset", translation_key="moonset", device="sky", device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda c: _time(c.data["moon"]["set"]),
    ),
    EarthSensorDescription(
        key="darkness", translation_key="darkness", device="sky", device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda c: _time(c.data["night"]["dark"]), more=lambda c: {"until": _time(c.data["night"]["dawn"])},
    ),
    EarthSensorDescription(
        key="next_event", translation_key="next_event",
        **_coming("meteors", "conjunction", "lunar_eclipse", "solar_eclipse"),
    ),
    EarthSensorDescription(key="next_meteors", translation_key="next_meteors", **_coming("meteors")),
    EarthSensorDescription(key="next_conjunction", translation_key="next_conjunction", **_coming("conjunction")),
    EarthSensorDescription(key="next_lunar_eclipse", translation_key="next_lunar_eclipse", **_coming("lunar_eclipse")),
    EarthSensorDescription(key="next_solar_eclipse", translation_key="next_solar_eclipse", **_coming("solar_eclipse")),
)
NIGHT_CLOUD = EarthSensorDescription(
    key="night_cloud", translation_key="night_cloud", device="sky", native_unit_of_measurement=PERCENTAGE,
    value=lambda c: c.data["night_cloud"],
)

SUN = (
    EarthSensorDescription(
        key="uv_level", translation_key="uv_level", device="sun", device_class=SensorDeviceClass.ENUM,
        options=["low", "moderate", "high", "very_high", "extreme"], value=lambda c: uv_level(c.data["uv"]),
    ),
    EarthSensorDescription(
        key="daylight", translation_key="daylight", device="sun", device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS, suggested_display_precision=2,
        value=lambda c: None if (long := c.data["day"]["length"]) is None else round(long / 3600, 3),
        more=lambda c: {
            "minutes_more_than_yesterday": None if (more := c.data["day"]["change"]) is None else round(more / 60, 1),
            **{name: _time(c.data["day"][name]) for name in (
                "astronomical_start", "nautical_start", "civil_start", "sunrise", "sunset", "civil_end",
                "nautical_end", "astronomical_end")},
        },
    ),
    EarthSensorDescription(
        key="solar_noon", translation_key="solar_noon", device="sun", device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda c: _time(c.data["day"]["noon"]),
    ),
    EarthSensorDescription(
        key="golden_hour", translation_key="golden_hour", device="sun", device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda c: _time(golden[0]) if (golden := c.data["day"]["golden"]) else None,
        more=lambda c: {"until": _time(golden[1])} if (golden := c.data["day"]["golden"]) else {},
    ),
    EarthSensorDescription(
        key="uv_clear", translation_key="uv_clear", device="sun", state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1, value=lambda c: c.data["uv_clear"],
        more=lambda c: {"todays_peak": c.data["uv_peak"]},
    ),
    EarthSensorDescription(
        key="power_clear", translation_key="power_clear", device="sun", device_class=SensorDeviceClass.IRRADIANCE,
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfIrradiance.WATTS_PER_SQUARE_METER,
        suggested_display_precision=0, value=lambda c: c.data["power_clear"],
    ),
    EarthSensorDescription(
        key="burn", translation_key="burn", device="sun", device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES, suggested_display_precision=0,
        value=lambda c: c.data["burn"][c.skin],
        more=lambda c: {f"skin_type_{skin}": minutes for skin, minutes in c.data["burn"].items()},
    ),
)


def _solar(key: str) -> Callable[[EarthCoordinator], Any]:
    return lambda c: (c.data.get("solar") or {}).get(key)


SOLAR = (
    *(EarthSensorDescription(
        key=f"solar_{key}", translation_key=f"solar_{key}", device="solar", device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, suggested_display_precision=1, value=_solar(key),
    ) for key in ("today", "left", "tomorrow", "this_hour", "next_hour")),
    EarthSensorDescription(
        key="solar_power", translation_key="solar_power", device="solar", device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfPower.WATT,
        suggested_display_precision=0, value=_solar("power"), more=lambda c: {"days_learned_from": _solar("days")(c)},
    ),
)
CLOUDY_SUN = (
    EarthSensorDescription(
        key="uv", translation_key="uv", device="sun", state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1, value=lambda c: c.data["uv"],
        more=lambda c: {"cloud_cover": c.data["cloud"]},
    ),
    EarthSensorDescription(
        key="power", translation_key="power", device="sun", device_class=SensorDeviceClass.IRRADIANCE,
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfIrradiance.WATTS_PER_SQUARE_METER,
        suggested_display_precision=0, value=lambda c: c.data["power"],
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: EarthConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the sensors that apply here."""
    coordinator = entry.runtime_data
    wanted = [*SKY, *SUN]
    if coordinator.solar:
        wanted += SOLAR
    if coordinator.station is not None:
        wanted += TIDES
        if coordinator.surge_on:
            wanted += SURGE
        if coordinator.water_on:
            wanted += WATER
        if coordinator.pools:
            wanted.append(POOLS)
    if coordinator.current_station is not None:
        wanted += CURRENTS
    if coordinator.weather:
        wanted += [NIGHT_CLOUD, *CLOUDY_SUN]
        if coordinator.station is not None:
            wanted.append(PRESSURE)
    async_add_entities(EarthSensor(coordinator, description) for description in wanted)


class EarthSensor(EarthEntity, SensorEntity):
    """One value."""

    entity_description: EarthSensorDescription

    def __init__(self, coordinator: EarthCoordinator, description: EarthSensorDescription) -> None:
        super().__init__(coordinator, description.key, description.device)
        self.entity_description = description

    @property
    def native_value(self) -> StateType | datetime:
        """The value."""
        return self.entity_description.value(self.coordinator)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """The rest of it."""
        more = self.entity_description.more
        return more(self.coordinator) if more else None
