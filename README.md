# Earth & Universe

Tides, the night sky and sunlight for Home Assistant, **calculated on your own server** from your home location. No account, no key, no cloud. Only the forecasts of the waves, the sea level and the water temperature are fetched, and only if you turn them on.

![The six cards in the evening, dark theme, with the week of tides and the month of the Moon open](docs/cards.png)

By day in a light theme, with the optional summary at the top of each card:

![The six cards by day, light theme, each with a summary](docs/cards-light.png)

*Sample data for La Jolla, California. Any location works.*

| | What you get |
| --- | --- |
| **Tides** | The tide curve, highs and lows, from 6,125 stations in 127 countries. The closest one within 100 km is chosen for you. Also the week ahead, and very low tides in daylight, for tide pools. |
| **Tidal currents** | When the water runs in, turns and runs out, and how fast, from 2,561 stations in US waters. The closest one within 25 km is chosen for you. |
| **Waves** | The wave forecast for five days: height, swell, direction and period. In California also along 12 km of the shore nearest you, place by place. Off until you turn it on in the options, because it comes from the internet. |
| **Night sky** | Where the Moon and planets are tonight and when they are up; the stars, with the constellations when you touch it; meteor showers, eclipses and close pairings seen from your home; a calendar of them all; five weeks of the Moon. |
| **Sunlight** | The UV index and solar power under a clear sky, twilight, golden hour, and daylight through the year. |
| **Solar panels** | What your panels will make today and tomorrow, for the Energy dashboard and as sensors. Choose their energy meter; nothing else to fill in. |
| **Time to sunburn** | A slider over the six skin types of the Fitzpatrick scale, and how long each can be in today's sun. Drag the start time to see how much the hour matters. |

If you choose a weather entity, clouds are added to the night sky, UV and solar power, and air pressure to the tides. That part is as local as your weather is. Apart from the forecasts you turn on, the rest needs no network at all.

## Install

1. In the Marketplace (HACS), add `https://github.com/FortranFour/earth-universe` as a custom repository of type *Integration*, download it and restart Home Assistant.
2. *Settings → Devices & services → Add integration → Earth & Universe*. Everything is filled in from your home location; press *Submit*.
3. Add the cards to a dashboard: *Earth & Universe: Tides*, *Tidal current*, *Waves*, *Night sky*, *Sunlight* and *Time to sunburn*.

**The cards are not in the list, or "Custom element not found"?** The browser is still showing the page from before the restart. Restarting Home Assistant again does not help: reload the page, past the browser's cache, with Ctrl+Shift+R (Cmd+Shift+R on a Mac). In the Home Assistant app on a phone, use *Settings → Companion app → Debugging → Reset frontend cache*. This can also be needed after an update.

```yaml
type: custom:earth-universe-tide-card   # or earth-universe-wave-card, -current-card, -sky-card, -sun-card, -burn-card
title: Tides                            # leave empty for no title
summary: true                           # the main points in words, at the top; off unless you ask
```

All of this is in the card editor too. The summary is tinted with your theme's primary color.

The sky card also takes `events`, how many coming events to list (6), `compass`, whether it follows the phone's compass (`true`), `clicks`, whether you feel a click every 15° when you turn the sky by hand (`true`), and `constellations`, whether their lines and names are drawn when you touch the sky (`touch`), `always` or `never`.

**Which way the sky faces:** drag it sideways, or turn the dial under it. In the Home Assistant app, and on Android phones, you feel a click every 15°, a firmer one at north, east, south and west. On a phone it turns with you as you do, held flat or up against the sky. Phones only allow that on an https address, and an iPhone asks first. It asks again each time a page is opened, so on an iPhone the sky only follows after you tap **Compass**. A phone's compass can be several degrees off, more so near metal.

**Another place**, such as a holiday home: add the integration again and choose the location and its time zone. Each card then has a *Place* choice.

## Waves

![The wave card, light and dark: five days of wave height at Scripps Pier, and the height along the shore from Marine Street to Torrey Pines](docs/wave.png)

Turn on *Wave forecast* in the options of Earth & Universe. It is the one part that uses the internet, because waves depend on winds and storms far away and cannot be worked out at home.

- **On the coast of California** the forecast is from the [Coastal Data Information Program](https://cdip.ucsd.edu) at Scripps Institution of Oceanography, which has a prediction site every 100 m along the shore. The card shows 12 km of it as you would see it from the land, with a bar for every second site. Touch the curve and the shore shows that moment; tap the shore and the curve is for that place. Where the sea floor changes quickly the difference is large: in the picture the waves are 6 ft at Sumner Canyon and 12 ft at Black's, a mile up the coast. Under it is a map: the stronger the color, the higher the land and the deeper the sea, with the two canyons that keep the waves small at La Jolla Shores and Sumner Canyon. The map comes with the integration.
- **Elsewhere** it is [Open-Meteo](https://open-meteo.com)'s forecast for the open sea in front of you, without a shore. It is free for non-commercial use, and is sent your location to about a kilometer.

The forecast is fetched four times a day and kept through a restart. The card starts at the named place nearest home, or at the one you choose with *Start at this place*, or `spot: Scripps Pier`. Some 390 beaches, points and piers along the coast of California have names, about half a mile apart or more, most of them from the [California Coastal Commission](https://www.coastal.ca.gov/open-data/)'s list of public access. The shore between them can be tapped all the same.

**What the waves are now**, in California, is not the forecast but Scripps' estimate from buoys, made every hour and fetched every two. It is gray in the curve, and the forecast is blue. The estimate comes from the same model, started from what the buoys offshore measured: nothing is measured at the beach itself.

**Look back** shows what the waves were in the last three months beside what was forecast for then one, two or three days before. Scripps keeps only its latest forecast, so each one is kept on your server as it arrives. The comparison starts when you install this, and after ten days the card says how far off the forecasts were on average. Someone who sees the card through a link that only passes on what a card needs gets the last two weeks.

## Sea level and water temperature

![The tide card with the expected sea level, light and dark](docs/sea.png)

Tide tables know only the Moon and the Sun. Wind, air pressure and the state of the ocean can hold the sea well above or below them: at La Jolla it stood about a foot above the tables for the last two weeks of December 2026, before any storm. Turn on *Sea level forecast* in the options and the tide card shows the sea as it is expected, for a week, with the tide alone dashed. Highs, lows and the next very low tide follow it. The sensors for the tide stay as they are; *Expected sea level* and *Sea above the tide* are new ones. The forecast is from NOAA's [STOFS-2D-Global](https://registry.opendata.aws/noaa-gestofs/), near 192 gauges on US coasts and islands, and leaves out what breaking waves add at the beach.

*Water temperature* is experimental and for the US West Coast: three days from NOAA's [West Coast model](https://tidesandcurrents.noaa.gov/ofs/wcofs/wcofs.html), set to what a gauge nearby measures. In December 2026 at La Jolla it was typically within 1 °F, but no better than expecting no change. Summer, with its sudden cold water, will tell. *Water temperature trend* says whether it is warming, steady or cooling. To judge for yourself, compare *Water temperature* with *Water temperature as forecast two days ago*.

Neither is an official forecast. For flooding, follow the National Weather Service.

## Solar panels in the Energy dashboard

1. In the options of Earth & Universe, choose your *solar panel energy meter*. If the Energy dashboard already has one, it is filled in when you first set this up.
2. In *Settings → Dashboards → Energy*, edit the solar panels, and under the production forecast choose *Earth & Universe*.

## How good is it?

- **Tides** agree with NOAA's own predictions within about 2 minutes and 0.03 ft at La Jolla, Seattle, Boston, Honolulu, East Point and Indian Key, and within 0.1 ft of a 23 ft tide at Anchorage, where a slow high can be 7 minutes off. Outside the US they have not been compared with official tables.
- **Tidal currents** agree with NOAA within 3 minutes and 0.03 knots at five of the seven stations compared. The weakest was Galveston, at 17 minutes and 0.15 knots.
- Storms, wind and river flow are not in the tides or currents. The sea level forecast adds wind and air pressure to the tides.
- **Waves** come from a model, the estimates of what they are now as well, and CDIP calls it experimental. The heights are for water 10 to 15 m deep and are the average of the highest third of the waves, so some are bigger, and surf at the beach differs.
- **Positions and eclipses** come from [PyEphem](https://rhodesmill.org/pyephem/), normally good to about a minute for rising and setting.
- **UV and solar power** are for a cloudless day with typical ozone. Real values are often lower. The clouds are an estimate.
- **The solar forecast** learns, for each hour of the day, how much of a clear sky's sunlight your panels turned into energy over the last 14 days, so shade counts. Tested on a year of one shaded roof in California, without knowing the clouds, 7 days in 10 came within 10% of what the panels made. It needs a few days of history, and a long run of bad weather makes it too low for a while.
- **Moonlight** is for a clear sky, after Krisciunas and Schaefer (1991).
- **Meteor showers** are from the International Meteor Organization's 2027 calendar.
- **Time to sunburn** follows the UV through the day, with the forecast clouds if there are any. It uses doses toward the low end of [published ranges](https://pmc.ncbi.nlm.nih.gov/articles/PMC7379718/) for each skin type, so it leans short. It is a rough guide for skin without sunscreen, not medical advice. People of one type differ, and UV harms every skin type before it shows.

**Do not use the tides, currents or waves for navigation.** For an eclipse of the Sun, use eclipse glasses.

## Why a station?

The Sun and Moon set the rhythm of the tide, but the shape of the coast and the sea floor decides how high it gets and how late it comes. That cannot be worked out from a map; it has to be measured. A station is a place where it was, over months or years. Its measurements become a list of constants, and from those the tide can be calculated for any date without the station. So the prediction is for the station, not for your house, and the closest one is usually, but not always, the best match for your beach.

## Tide data

From the [Neaps tide database](https://github.com/openwatersio/tide-database), which gathers NOAA, the Canadian Hydrographic Service, Kartverket and TICON-4. Most is free to use for anything; 282 stations, mostly in Europe, are for non-commercial use, and the card says so. See [the licences](custom_components/earth_universe/data/LICENSES.md).

The stars and constellation lines are from [d3-celestial](https://github.com/ofrohn/d3-celestial) by Olaf Frohn, BSD 3-Clause.

## Licence

MIT. The tide data, stars and constellation lines have their own licences, above.
