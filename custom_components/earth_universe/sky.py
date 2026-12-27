"""The Moon, the planets and what is coming up in the sky, for one place.

Positions come from PyEphem, which Home Assistant already uses for its seasons.
Times go in and out as seconds since 1970. Nothing here uses the network.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, tzinfo
from math import asin, atan2, cos, degrees, pi, radians, sin, sqrt
from typing import Any

import ephem
from pygeomag import GeoMag

DAY = 86400.0
EPOCH = 25567.5  # 1970 in the library's day count
PLANETS = ("Mercury", "Venus", "Mars", "Jupiter", "Saturn")
FAINT_PLANETS = ("Uranus", "Neptune")
EARTH_RADIUS = 6378.14

# Yearly meteor showers: code, name, solar longitude of the peak (J2000), rate under
# a perfect sky, radiant (right ascension and declination, degrees). From the working
# list in the International Meteor Organization's 2027 calendar, without the daytime
# showers and those that only show up in some years.
SHOWERS = (
    ("QUA", "Quadrantids", 283.15, 80, 230, 49),
    ("GUM", "Gamma Ursae Minorids", 298.0, 3, 228, 67),
    ("ACE", "Alpha Centaurids", 319.4, 6, 211, -58),
    ("LYR", "Lyrids", 32.32, 18, 271, 34),
    ("ETA", "Eta Aquariids", 45.5, 50, 338, -1),
    ("ELY", "Eta Lyrids", 50.0, 3, 291, 43),
    ("JPE", "July Pegasids", 108.0, 3, 347, 11),
    ("GDR", "July Gamma Draconids", 125.13, 5, 280, 51),
    ("CAP", "Alpha Capricornids", 128.0, 5, 307, -10),
    ("SDA", "Southern Delta Aquariids", 128.0, 25, 340, -16),
    ("ERI", "Eta Eridanids", 135.0, 3, 41, -11),
    ("PER", "Perseids", 140.0, 110, 48, 58),
    ("KCG", "Kappa Cygnids", 144.0, 3, 286, 59),
    ("AUR", "Aurigids", 158.6, 6, 91, 39),
    ("SPE", "September Epsilon Perseids", 166.7, 8, 48, 40),
    ("SLY", "September Lyncids", 170.0, 3, 113, 56),
    ("OCT", "October Camelopardalids", 192.58, 5, 164, 79),
    ("DRA", "Draconids", 195.4, 5, 263, 56),
    ("EGE", "Epsilon Geminids", 205.0, 3, 102, 27),
    ("ORI", "Orionids", 208.0, 20, 95, 16),
    ("STA", "Southern Taurids", 223.0, 7, 52, 15),
    ("NTA", "Northern Taurids", 230.0, 5, 58, 22),
    ("LEO", "Leonids", 235.27, 15, 152, 22),
    ("NOO", "November Orionids", 246.0, 3, 91, 16),
    ("AND", "Andromedids", 254.0, 5, 25, 51),
    ("PUP", "Puppid-Velids", 255.0, 10, 123, -45),
    ("MON", "Monocerotids", 257.0, 3, 100, 8),
    ("HYD", "Sigma Hydrids", 257.0, 7, 125, 2),
    ("GEM", "Geminids", 262.2, 150, 112, 33),
    ("URS", "Ursids", 270.7, 10, 217, 76),
    ("COM", "Comae Berenicids", 271.0, 3, 164, 29),
)


@dataclass(slots=True)
class Event:
    """Something to look out for."""

    kind: str
    title: str
    time: float
    start: float
    end: float
    detail: str
    data: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        """For the cards."""
        return {
            "kind": self.kind, "title": self.title, "time": self.time,
            "start": self.start, "end": self.end, "detail": self.detail, **self.data,
        }


def _date(when: float) -> float:
    return when / DAY + EPOCH


def _seconds(date: float) -> float:
    return (float(date) - EPOCH) * DAY


def _smallest(f: Callable[[float], float], a: float, b: float, tolerance: float = 20.0) -> float:
    ratio = (sqrt(5) - 1) / 2
    c, d = b - ratio * (b - a), a + ratio * (b - a)
    fc, fd = f(c), f(d)
    while b - a > tolerance:
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - ratio * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + ratio * (b - a)
            fd = f(d)
    return (a + b) / 2


def _crossing(f: Callable[[float], float], a: float, b: float) -> float:
    """Where f changes sign between a and b."""
    fa = f(a)
    for _ in range(28):
        middle = (a + b) / 2
        fm = f(middle)
        if (fa < 0) == (fm < 0):
            a, fa = middle, fm
        else:
            b = middle
    return (a + b) / 2


class Sky:
    """The sky over one place."""

    def __init__(self, latitude: float, longitude: float, elevation: float = 0.0) -> None:
        self.latitude = latitude
        self.longitude = longitude
        self.elevation = max(0.0, elevation)
        # The clock that decides which month a full moon is in.
        self.zone: tzinfo = UTC

    def _observer(self, when: float, refraction: bool = True) -> ephem.Observer:
        place = ephem.Observer()
        place.lat, place.lon = str(self.latitude), str(self.longitude)
        place.elevation = self.elevation
        place.pressure = 1010 if refraction else 0
        place.date = _date(when)
        return place

    def _body(self, name: str, when: float, refraction: bool = True) -> Any:
        body = getattr(ephem, name)()
        body.compute(self._observer(when, refraction))
        return body

    def altitude(self, name: str, when: float) -> float:
        """Degrees above the horizon."""
        return degrees(self._body(name, when).alt)

    def position(self, name: str, when: float) -> dict[str, Any]:
        """Where something is and how it looks."""
        body = self._body(name, when)
        return {
            "altitude": round(degrees(body.alt), 1),
            "azimuth": round(degrees(body.az), 1),
            "magnitude": round(body.mag, 1),
            "constellation": ephem.constellation(body)[1],
            "illumination": round(body.phase, 1),
        }

    def _next(self, method: str, name: str, when: float, horizon: str, centre: bool) -> float | None:
        place = self._observer(when, refraction=False)
        place.horizon = horizon
        try:
            return _seconds(getattr(place, method)(getattr(ephem, name)(), use_center=centre))
        except (ephem.AlwaysUpError, ephem.NeverUpError):
            return None

    def next_rise(self, name: str, when: float) -> float | None:
        """The next rising, allowing for the air bending the light; none if it does not rise."""
        return self._next("next_rising", name, when, "-0:34", False)

    def next_set(self, name: str, when: float) -> float | None:
        """The next setting."""
        return self._next("next_setting", name, when, "-0:34", False)

    def next_transit(self, name: str, when: float) -> float:
        """When it next stands highest."""
        return _seconds(self._observer(when, refraction=False).next_transit(getattr(ephem, name)()))

    def day(self, noon: float) -> dict[str, float | None]:
        """The Sun's day around one noon: each twilight, sunrise, highest point and sunset."""

        def edges(horizon: str, centre: bool) -> tuple[float | None, float | None]:
            return (
                self._next("previous_rising", "Sun", noon, horizon, centre),
                self._next("next_setting", "Sun", noon, horizon, centre),
            )

        out: dict[str, float | None] = {"noon": self.next_transit("Sun", noon - DAY / 4)}
        for name, horizon in (("astronomical", "-18"), ("nautical", "-12"), ("civil", "-6"), ("blue", "-4"), ("golden", "6")):
            out[f"{name}_start"], out[f"{name}_end"] = edges(horizon, True)
        out["sunrise"], out["sunset"] = edges("-0:34", False)
        for key, value in out.items():
            # Around the poles the last sunrise can be weeks ago.
            if value is not None and abs(value - noon) > 0.75 * DAY:
                out[key] = None
        return out

    def moonlight(self, when: float) -> float:
        """Light on the ground from the Moon in a clear sky, in lux.

        After Krisciunas and Schaefer (1991): about 0.3 lux for a full Moon overhead."""
        moon = self._body("Moon", when)
        height = sin(moon.alt)
        if height <= 0.02:
            return 0.0
        phase = 180.0 - degrees(moon.elong if moon.elong >= 0 else -moon.elong)
        outside = 10.76 * 10 ** (-0.4 * (3.84 + 0.026 * phase + 4e-9 * phase**4))
        return outside * height * 10 ** (-0.4 * 0.172 / height)

    def phases(self, start: float, days: int) -> list[list[Any]]:
        """The Moon day by day: time, percent lit, waxing, and the quarter if it is that day."""
        marks = {}
        for name, find in (
            ("new", ephem.next_new_moon), ("first", ephem.next_first_quarter_moon),
            ("full", ephem.next_full_moon), ("last", ephem.next_last_quarter_moon),
        ):
            at = start - DAY / 2
            while (at := _seconds(find(_date(at)))) < start + (days - 0.5) * DAY:
                marks[int((at - start + DAY / 2) // DAY)] = name
                at += DAY
        out = []
        for i in range(days):
            when = start + i * DAY
            moon = ephem.Moon(_date(when))
            out.append([when, round(moon.phase), float(moon.elong) > 0, marks.get(i)])
        return out

    def night(self, when: float) -> dict[str, float | None]:
        """Tonight, or the night going on now: sunset to sunrise, and full darkness."""
        sun_up = self.altitude("Sun", when) > -0.57
        sunset = self.next_set("Sun", when) if sun_up else self._next("previous_setting", "Sun", when, "-0:34", False)
        if sunset is None:
            return {"sunset": None, "sunrise": None, "dark": None, "dawn": None}
        after = sunset + 60
        dark = self._next("next_setting", "Sun", after, "-18", True)
        sunrise = self.next_rise("Sun", after)
        dawn = self._next("next_rising", "Sun", after, "-18", True)
        if dark is None or (sunrise is not None and dark > sunrise):
            dark = dawn = None
        return {"sunset": sunset, "sunrise": sunrise, "dark": dark, "dawn": dawn}

    # -- things far enough apart to be looked up once a day ----------------------------

    def moon(self, when: float) -> dict[str, Any]:
        """The Moon now, and its next new and full."""
        moon = ephem.Moon(self._observer(when))
        date = _date(when)
        previous = float(ephem.previous_new_moon(date))
        return {
            **self.position("Moon", when),
            "age": round(date - previous, 1),
            "waxing": float(ephem.next_full_moon(date)) < float(ephem.next_new_moon(date)),
            "distance_km": round(float(moon.earth_distance) * ephem.meters_per_au / 1000),
            "light": round(self.moonlight(when), 3),
            "next_first": _seconds(ephem.next_first_quarter_moon(date)),
            "next_last": _seconds(ephem.next_last_quarter_moon(date)),
            "next_new": _seconds(ephem.next_new_moon(date)),
            "next_full": _seconds(ephem.next_full_moon(date)),
        }

    def seasons(self, start: float, end: float) -> list[Event]:
        """Equinoxes and solstices."""
        found = []
        names = {
            "vernal_equinox": ("March equinox", "Spring begins", "Autumn begins"),
            "summer_solstice": ("June solstice", "Summer begins; the longest day", "Winter begins; the shortest day"),
            "autumnal_equinox": ("September equinox", "Autumn begins", "Spring begins"),
            "winter_solstice": ("December solstice", "Winter begins; the shortest day", "Summer begins; the longest day"),
        }
        for name, (title, north, south) in names.items():
            at = _seconds(getattr(ephem, f"next_{name}")(_date(start)))
            while at <= end:
                found.append(Event("season", title, at, at, at, north if self.latitude >= 0 else south, {}))
                at = _seconds(getattr(ephem, f"next_{name}")(_date(at + DAY)))
        return found

    def full_moons(self, start: float, end: float) -> list[Event]:
        """Full moons, and the close ones."""
        found = []
        date = ephem.next_full_moon(_date(start))
        before = _seconds(ephem.previous_full_moon(_date(start)))
        while (at := _seconds(date)) <= end:
            km = round(ephem.Moon(date).earth_distance * ephem.meters_per_au / 1000)
            close = km < 360000
            found.append(
                Event("full_moon", "Full moon, close to Earth" if close else "Full moon", at, at, at,
                      f"{self._moon_name(at, before)}, {km:,} km ({round(km * 0.621371):,} miles) away",
                      {"distance_km": km})
            )
            before = at
            date = ephem.next_full_moon(date + 1)
        return found

    def _moon_name(self, at: float, before: float) -> str:
        """What a full moon is called in North America."""
        when = datetime.fromtimestamp(at, self.zone)
        last = datetime.fromtimestamp(before, self.zone)
        if (when.year, when.month) == (last.year, last.month):
            return "Blue Moon"
        # The Harvest Moon is the one nearest to the September equinox, and the
        # Hunter's Moon comes after it.
        equinox = _seconds(ephem.next_autumnal_equinox(f"{when.year}/7/1"))
        harvest = min(
            (_seconds(ephem.previous_full_moon(_date(equinox))), _seconds(ephem.next_full_moon(_date(equinox)))),
            key=lambda t: abs(t - equinox),
        )
        if abs(at - harvest) < DAY:
            return "Harvest Moon"
        if abs(at - _seconds(ephem.next_full_moon(_date(harvest + DAY)))) < DAY:
            return "Hunter's Moon"
        return ("Wolf", "Snow", "Worm", "Pink", "Flower", "Strawberry", "Buck", "Sturgeon", "Corn", "Hunter's",
                "Beaver", "Cold")[when.month - 1] + " Moon"

    def declination(self, when: float) -> float | None:
        """How far a compass points east of true north, in degrees."""
        year = datetime.fromtimestamp(when, UTC)
        try:
            return round(GeoMag().calculate(
                glat=self.latitude, glon=self.longitude, alt=0, time=year.year + (year.timetuple().tm_yday - 1) / 365
            ).d, 1)
        except (ValueError, ArithmeticError):
            return None

    def meteor_showers(self, start: float, end: float) -> list[Event]:
        """The nights worth staying up for, with the rate to expect from here."""

        def sun_longitude(when: float) -> float:
            return degrees(ephem.Ecliptic(ephem.Sun(_date(when)), epoch=ephem.J2000).lon)

        found = []
        for code, name, longitude, rate, ra, dec in SHOWERS:
            at = start - 2 * DAY
            while True:
                ahead = (longitude - sun_longitude(at)) % 360.0
                peak = at + ahead / 0.98565 * DAY
                for _ in range(6):
                    miss = (longitude - sun_longitude(peak) + 180) % 360 - 180
                    peak += miss / 0.98565 * DAY
                if peak > end:
                    break
                at = peak + 300 * DAY
                if (best := self._best_night(peak, ra, dec)) is None:
                    continue
                when, height, dusk, dawn = best
                if dawn < start:
                    continue
                moon = self._body("Moon", when)
                bright = round(moon.phase) if moon.alt > 0 else 0
                seen = round(rate * sin(radians(height)))
                if seen < 4:
                    continue
                light = "no moonlight" if bright < 10 else f"moonlight in the way ({bright}% lit)" if bright > 45 else "some moonlight"
                found.append(
                    Event("meteors", name, when, dusk, dawn, f"Up to about {seen} an hour under a dark sky; {light}",
                          {"rate": seen, "moon": bright, "peak": peak, "code": code})
                )
        return found

    def _best_night(self, peak: float, ra: float, dec: float) -> tuple[float, float, float, float] | None:
        """When the radiant is highest in the dark, on the night nearest the peak."""
        radiant = ephem.FixedBody()
        radiant._ra, radiant._dec = radians(ra), radians(dec)  # noqa: SLF001
        choices = []
        for noon in (peak - DAY, peak - DAY / 2, peak, peak + DAY / 2):
            night = self.night(noon)
            dusk = night["dark"] or night["sunset"]
            dawn = night["dawn"] or night["sunrise"]
            if dusk is None or dawn is None or dawn <= dusk:
                continue
            best = (0.0, -90.0)
            step = max(600.0, (dawn - dusk) / 60)
            at = dusk
            while at <= dawn:
                radiant.compute(self._observer(at))
                height = degrees(radiant.alt)
                if height > best[1]:
                    best = (at, height)
                at += step
            if best[1] > 8:
                choices.append((abs(best[0] - peak), best[0], best[1], dusk, dawn))
        return min(choices)[1:] if choices else None

    def lunar_eclipses(self, start: float, end: float) -> list[Event]:
        """Eclipses of the Moon with a visible shadow, seen from here."""

        def shadow(when: float) -> tuple[float, float, float]:
            """Moon to shadow axis, the Moon's radius and the shadow's, in degrees."""
            date = _date(when)
            sun, moon = ephem.Sun(date), ephem.Moon(date)
            apart = degrees(ephem.separation((sun.g_ra + pi, -sun.g_dec), (moon.g_ra, moon.g_dec)))
            au = ephem.meters_per_au / 1000
            moon_parallax = degrees(asin(EARTH_RADIUS / (moon.earth_distance * au)))
            sun_parallax = degrees(asin(EARTH_RADIUS / (sun.earth_distance * au)))
            sun_radius = 0.26656 / sun.earth_distance
            umbra = 1.01 * moon_parallax + sun_parallax - sun_radius
            moon_radius = degrees(asin(0.2725076 * sin(radians(moon_parallax))))
            return apart, moon_radius, umbra

        found = []
        date = ephem.next_full_moon(_date(start - DAY))
        while (full := _seconds(date)) <= end:
            date = ephem.next_full_moon(date + 1)
            middle = _smallest(lambda t: shadow(t)[0], full - 4 * 3600, full + 4 * 3600)
            apart, radius, umbra = shadow(middle)
            magnitude = (umbra + radius - apart) / (2 * radius)
            if magnitude <= 0.01:
                continue

            def touching(t: float) -> float:
                a, r, u = shadow(t)
                return a - r - u

            def inside(t: float) -> float:
                a, r, u = shadow(t)
                return a + r - u

            first = _crossing(touching, middle - 4 * 3600, middle)
            last = _crossing(touching, middle, middle + 4 * 3600)
            if last < start:
                continue
            times = [first + (last - first) * i / 12 for i in range(13)]
            up = [t for t in times if self.altitude("Moon", t) > 0]
            if not up:
                continue
            data: dict[str, Any] = {"magnitude": round(magnitude, 2), "maximum": middle}
            whole = len(up) == len(times)
            if magnitude >= 1:
                total = (_crossing(inside, middle - 3 * 3600, middle), _crossing(inside, middle, middle + 3 * 3600))
                data["total_start"], data["total_end"] = total
                seen_total = any(self.altitude("Moon", t) > 0 for t in (*total, middle))
                title = "Total lunar eclipse"
                detail = f"Fully in shadow for {round((total[1] - total[0]) / 60)} minutes"
                if not seen_total:
                    detail = "Only the partial phase can be seen from here"
            else:
                title = "Partial lunar eclipse"
                detail = f"{round(magnitude * 100)}% of the Moon's width in shadow"
            if not whole:
                detail += "; the Moon rises or sets during it"
            best = min(up, key=lambda t: abs(t - middle))
            found.append(Event("lunar_eclipse", title, middle if self.altitude("Moon", middle) > 0 else best,
                               first, last, detail, data))
        return found

    def solar_eclipses(self, start: float, end: float) -> list[Event]:
        """Eclipses of the Sun, seen from here."""

        def pair(when: float) -> tuple[float, float, float, float]:
            place = self._observer(when, refraction=False)
            sun, moon = ephem.Sun(place), ephem.Moon(place)
            apart = degrees(ephem.separation((sun.az, sun.alt), (moon.az, moon.alt)))
            return apart, sun.size / 7200, moon.size / 7200, degrees(sun.alt)

        found = []
        date = ephem.next_new_moon(_date(start - DAY))
        while (new := _seconds(date)) <= end:
            date = ephem.next_new_moon(date + 1)
            grid = [new + (i - 24) * 900 for i in range(49)]
            near = min(grid, key=lambda t: pair(t)[0])
            if pair(near)[0] > 0.8:
                continue
            middle = _smallest(lambda t: pair(t)[0], near - 1800, near + 1800, 2)
            apart, sun, moon, _ = pair(middle)
            if apart >= sun + moon:
                continue

            def touching(t: float) -> float:
                a, s, m, _ = pair(t)
                return a - s - m

            first = _crossing(touching, middle - 3 * 3600, middle)
            last = _crossing(touching, middle, middle + 3 * 3600)
            if last < start:
                continue
            up = [t for t in (first + (last - first) * i / 40 for i in range(41)) if pair(t)[3] > -0.3]
            if not up:
                continue
            best = middle if pair(middle)[3] > -0.3 else min(up, key=lambda t: abs(t - middle))
            apart, sun, moon, _ = pair(best)
            covered = _covered(apart, sun, moon)
            if covered < 0.01:
                continue
            if apart <= abs(moon - sun):
                kind = "Total" if moon >= sun else "Annular"
            else:
                kind = "Partial"
            found.append(
                Event("solar_eclipse", f"{kind} solar eclipse", best, max(first, up[0]), min(last, up[-1]),
                      f"{round(covered * 100)}% of the Sun covered. Never look without eclipse glasses"
                      if kind != "Total" else "The Sun fully covered. Keep eclipse glasses on until it is",
                      {"covered": round(covered, 3)})
            )
        return found

    def conjunctions(self, start: float, end: float) -> list[Event]:
        """Planets close to each other or to the Moon, away from the Sun's glare."""
        found = []
        pairs = [("Moon", p, 3.0) for p in PLANETS]
        pairs += [(a, b, 2.0) for i, a in enumerate(PLANETS) for b in PLANETS[i + 1 :]]
        for one, other, limit in pairs:
            step = DAY / 8 if one == "Moon" else DAY

            def apart(t: float, one: str = one, other: str = other) -> float:
                place = self._observer(t, refraction=False)
                a, b = getattr(ephem, one)(place), getattr(ephem, other)(place)
                return degrees(ephem.separation(a, b))

            t = start
            before, now = apart(t - step), apart(t)
            while t < end:
                after = apart(t + step)
                if now < before and now <= after and now < limit + 4:
                    middle = _smallest(apart, t - step, t + step, 60)
                    if (best := self._best_look(one, other, middle, apart)) and best[1] <= limit:
                        when, distance, height = best
                        found.append(
                            Event("conjunction", f"{one} near {other}", when, when, when,
                                  f"{distance:.1f}° apart, {height:.0f}° above the horizon",
                                  {"separation": round(distance, 2), "bodies": [one, other]})
                        )
                elif now > 40 and one == "Moon":
                    # Far apart: the Moon needs days to get there.
                    skip = int((now - 30) / 15 * DAY / step)
                    if skip > 2:
                        t += (skip - 1) * step
                        now, after = apart(t), apart(t + step)
                t += step
                before, now = now, after
        return found

    def _best_look(
        self, one: str, other: str, middle: float, apart: Callable[[float], float]
    ) -> tuple[float, float, float] | None:
        """The closest moment, within a day, with both up in a darkish sky."""
        choices = []
        for i in range(-72, 73):
            t = middle + i * 1200
            if self.altitude("Sun", t) > -6:
                continue
            height = min(self.altitude(one, t), self.altitude(other, t))
            if height >= 7:
                choices.append((apart(t), t, height))
        if not choices:
            return None
        distance, when, height = min(choices)
        return when, distance, height

    def events(self, start: float, days: float = 400) -> list[Event]:
        """Everything coming up, in order. Eclipses are looked for ten years ahead."""
        end = start + days * DAY
        far = start + 3653 * DAY
        found = [
            *self.seasons(start, end), *self.full_moons(start, end), *self.meteor_showers(start, end),
            *self.conjunctions(start, end), *self.lunar_eclipses(start, far), *self.solar_eclipses(start, far),
        ]
        return sorted((e for e in found if max(e.end, e.time) >= start), key=lambda event: event.time)

    # -- for the graphs ----------------------------------------------------------------

    def tracks(self, start: float, end: float, names: tuple[str, ...], step: float = 900) -> dict[str, list[list[float]]]:
        """Altitude and azimuth through the night."""
        out: dict[str, list[list[float]]] = {name: [] for name in names}
        at = start
        while at <= end + 1:
            place = self._observer(at)
            for name in names:
                body = getattr(ephem, name)(place)
                out[name].append([round(degrees(body.alt), 1), round(degrees(body.az), 1)])
            at += step
        return out

    def stars(self, when: float) -> dict[str, Any]:
        """The brightest stars, for the card to turn with the sky: name, right ascension,
        declination and magnitude, and the sidereal time (all in degrees)."""
        place = self._observer(when)
        out = []
        for name in BRIGHT_STARS:
            star = ephem.star(name)
            star.compute(place)
            if degrees(star.dec) - 90 < self.latitude < degrees(star.dec) + 90:
                out.append([name, round(degrees(star.ra), 2), round(degrees(star.dec), 2), round(star.mag, 1)])
        return {"at": when, "sidereal": round(degrees(place.sidereal_time()), 1),
                # Near enough to draw by, and too coarse to find the house by.
                "latitude": round(self.latitude, 1), "list": out}

    def year(self, start: float) -> list[list[float | None]]:
        """Once a week for a year: the day, sunrise, sunset, and where each twilight begins and ends."""
        out = []
        for week in range(53):
            noon = start + week * 7 * DAY
            day = self.day(noon)
            lowest = self.altitude("Sun", noon - DAY / 2)
            row: list[float | None] = [noon]
            for first, last, horizon in (
                ("sunrise", "sunset", -0.83), ("civil_start", "civil_end", -6), ("astronomical_start", "astronomical_end", -18)
            ):
                # Never that low, even at midnight: it lasts the whole day.
                always = (day[first] is None or day[last] is None) and lowest > horizon
                row += [noon - DAY / 2, noon + DAY / 2] if always else [day[first], day[last]]
            out.append(row)
        return out


def _covered(apart: float, sun: float, moon: float) -> float:
    """The share of the Sun's face behind the Moon."""
    if apart >= sun + moon:
        return 0.0
    if apart <= abs(sun - moon):
        return min(1.0, (moon / sun) ** 2)
    a = (apart**2 + sun**2 - moon**2) / (2 * apart)
    b = apart - a
    half = sqrt(max(0.0, sun**2 - a**2))
    area = sun**2 * atan2(half, a) - a * half + moon**2 * atan2(half, b) - b * half
    return area / (pi * sun**2)


BRIGHT_STARS = (
    "Sirius", "Canopus", "Arcturus", "Vega", "Capella", "Rigel", "Procyon", "Achernar", "Betelgeuse", "Hadar",
    "Altair", "Acrux", "Aldebaran", "Antares", "Spica", "Pollux", "Fomalhaut", "Deneb", "Mimosa", "Regulus",
    "Adhara", "Castor", "Shaula", "Bellatrix", "Elnath", "Alnilam", "Alnair", "Alioth", "Dubhe", "Mirfak",
    "Alkaid", "Polaris", "Alphard", "Hamal", "Nunki", "Mirach", "Rasalhague", "Kochab", "Algol", "Denebola",
    "Alphecca", "Mizar", "Schedar", "Merak", "Alnitak", "Saiph", "Rigil Kentaurus",
)
