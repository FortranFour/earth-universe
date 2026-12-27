# Earth & Universe

Tides, the night sky and sunlight for Home Assistant, **calculated on your own server** from your home location. No account, no key, no cloud.

![The three cards](docs/cards.png)

| | What you get |
| --- | --- |
| **Tides** | The tide curve, highs and lows, from 6,125 stations in 127 countries. The closest one within 100 km is chosen for you. |
| **Night sky** | Where the Moon and planets are tonight and when they are up; meteor showers, eclipses and close pairings seen from your home; a calendar of them all. |
| **Sunlight** | The UV index and solar power under a clear sky, time to sunburn, and daylight through the year. |

If you choose a weather entity, clouds are added to the night sky, UV and solar power, and air pressure to the tides. That part is as local as your weather is; the rest needs no network at all.

## Install

1. In the Marketplace (HACS), add `https://github.com/FortranFour/earth-universe` as a custom repository of type *Integration*, download it and restart Home Assistant.
2. *Settings → Devices & services → Add integration → Earth & Universe*. Everything is filled in from your home location; press *Submit*.
3. Add the cards to a dashboard: *Earth & Universe: Tides*, *Night sky* and *Sunlight*.

```yaml
type: custom:earth-universe-tide-card   # or earth-universe-sky-card, earth-universe-sun-card
title: Tides                            # leave empty for no title
```

The sky card also takes `events`, how many coming events to list (6).

## How good is it?

- **Tides** agree with NOAA's own predictions at La Jolla within 2 minutes and 0.03 ft. Elsewhere it depends on the station's data. Storms, wind and river flow are not in any tide prediction.
- **Positions and eclipses** come from [PyEphem](https://rhodesmill.org/pyephem/), normally good to about a minute for rising and setting.
- **UV and solar power** are for a cloudless day with typical ozone. Real values are often lower. The clouds are an estimate.
- **Time to sunburn** is a rough guide for unprotected skin, not medical advice.

**Do not use the tides for navigation.** For an eclipse of the Sun, use eclipse glasses.

## Tide data

From the [Neaps tide database](https://github.com/openwatersio/tide-database), which gathers NOAA, the Canadian Hydrographic Service, Kartverket and TICON-4. Most is free to use for anything; 282 stations, mostly in Europe, are for non-commercial use, and the card says so. See [the licences](custom_components/earth_universe/data/LICENSES.md).

## Licence

MIT. The tide data has its own licences, above.
