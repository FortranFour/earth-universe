"""Clear-sky sunlight: the UV index and solar power with no clouds in the way.

UV index after Madronich (2007), with typical ozone for the place and the time of
year after van Heuklon (1979). Solar power after Haurwitz (1945). These are upper
limits for a cloudless day, not a forecast.
"""

from __future__ import annotations

from math import cos, exp, pi, radians, sin

# Skin-reddening power of one step of the UV index, in watts per square metre.
WATTS_PER_INDEX = 0.025
# UV dose that starts to redden unprotected skin, in joules per square metre: toward the
# low end of what is published for each skin type, to be careful.
BURN_DOSE = {1: 200, 2: 250, 3: 300, 4: 450, 5: 600, 6: 1000}


def ozone(latitude: float, longitude: float, day: int) -> float:
    """Typical ozone overhead, in Dobson units. Day 1 is 1 January."""
    if latitude >= 0:
        a, b, c, d, f, g, h, i = 150.0, 1.28, 40.0, 0.9865, -30.0, 20.0, 3.0, 20.0 if longitude > 0 else 0.0
    else:
        a, b, c, d, f, g, h, i = 100.0, 1.5, 30.0, 0.9865, 152.625, 20.0, 2.0, -75.0
    swing = a + c * sin(radians(d * (day + f))) + g * sin(radians(h * (longitude + i)))
    return 235.0 + swing * sin(radians(b * abs(latitude))) ** 2


def uv_index(sun_altitude: float, latitude: float, longitude: float, elevation: float, day: int) -> float:
    """The UV index under a clear sky."""
    height = sin(radians(sun_altitude))
    if height <= 0:
        return 0.0
    nearness = 1 + 0.0334 * cos(2 * pi * (day - 3) / 365.25)
    ground = 1 + 0.06 * max(0.0, elevation) / 1000
    return 12.5 * height**2.42 * (ozone(latitude, longitude, day) / 300) ** -1.23 * nearness * ground


def solar_power(sun_altitude: float) -> float:
    """Watts per square metre on flat ground under a clear sky."""
    height = sin(radians(sun_altitude))
    return 1098 * height * exp(-0.057 / height) if height > 0.01 else 0.0


def uv_level(index: float) -> str:
    """The World Health Organization's name for it."""
    for least, name in ((11, "extreme"), (8, "very_high"), (6, "high"), (3, "moderate")):
        if round(index) >= least:
            return name
    return "low"


def cloud_factor(cover: float) -> tuple[float, float]:
    """What clouds let through, of UV and of solar power. Cover is 0 to 100.

    Solar after Kasten and Czeplak (1980); UV fitted to the US EPA's factors for
    scattered (0.89), broken (0.73) and overcast (0.31) skies."""
    share = min(100.0, max(0.0, cover)) / 100
    return 1 - 0.69 * share**3.4, 1 - 0.75 * share**3.4


def burn_minutes(curve: list[list[float | None]], start: float, skin: int) -> int | None:
    """Roughly how many minutes from then until unprotected skin starts to redden.

    Follows the UV through the day, under the forecast clouds where there are any.
    None if the Sun sets first."""
    dose = 0.0
    for a, b in zip(curve, curve[1:]):
        if b[0] <= start:
            continue
        first, last = (p[1] if p[3] is None else p[3] for p in (a, b))
        since = max(a[0], start)
        begin = first + (last - first) * (since - a[0]) / (b[0] - a[0])
        gained = (begin + last) / 2 * WATTS_PER_INDEX * (b[0] - since)
        if gained and dose + gained >= BURN_DOSE[skin]:
            return round((since - start + (b[0] - since) * (BURN_DOSE[skin] - dose) / gained) / 60)
        dose += gained
    return None
