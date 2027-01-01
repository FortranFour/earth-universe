# Changelog

## 0.13.1

- On a winter day when the UV is strong enough for sun protection only for a moment, the sunlight card said to protect your skin "from 11:30 AM until 11:30 AM". It now says "around 11:30 AM".

## 0.13.0

- The night sky clicks under your finger when you turn it by hand, on the dial or by dragging the sky: a light click every 15°, and a firmer one at north, east, south and west. It is silent while it follows the phone's compass. It is felt in the Home Assistant app and on Android phones; Safari on an iPhone does not let a page do this. To turn it off: *Clicks you can feel when you turn it by hand* in the card editor, or `clicks: false`.

## 0.12.0

- The map along the shore on the wave card is shaded: the stronger the color, the higher the land and the deeper the sea. The lines alone did not say which way was up. A few heights and depths are written where there is room.

## 0.11.2

- The cards no longer jump while you slide over a chart. A line that sometimes needed a second row pushed everything below it down and up again. It now keeps the room of its longest wording, on all the cards.

## 0.11.1

- The Sunlight card shows the UV under the clouds for the whole day. It used to forget the hours before a restart of Home Assistant. Hours that are still missing are filled in from the clouds that the weather entity reported.

## 0.11.0

- The wave card, in California, no longer passes a forecast off as a reading. What the waves are now is Scripps' estimate from buoys, with its time, and so is the gray part of the curve. The rest is called a forecast, also in the summary and along the shore. Elsewhere, where there are no estimates, everything is called a forecast.
- New: **Look back** on the wave card. Go through the last three months with the slider and see what the waves were, along the whole shore, beside what was forecast one, two or three days before. Scripps keeps only its latest forecast, so each one is now kept on your server from this version on. After ten days the card also says how far off they were on average.
- The estimates are fetched every two hours, the three months before at the first start. The record takes a few megabytes, and is removed with the integration.

## 0.10.1

- A sensor for whether the water is *Warming*, *Steady* or *Cooling* over the next two to three days, with the water temperature forecast on. Less than 1 °F counts as steady, as the forecast is often off by that much.
- The sea level forecast of a gauge that is faulty is set right. NOAA starts each forecast from what the gauge measured, so a broken gauge spoils the first two days. If it jumps away from the gauges beside it and from the run before, theirs are used until it settles.

## 0.10.0

- New, off by default: the **expected sea level**. The tide tables know only the Moon and the Sun; wind, air pressure and a warm ocean can hold the sea a foot or more above them. Turn on *Sea level forecast* in the options and the tide card shows the sea as NOAA expects it for a week, with the tide alone as a dashed line. There are two sensors: *Expected sea level* and *Sea above the tide*. For US coasts, near the 192 gauges NOAA forecasts it for.
- New, off by default and experimental: the **water temperature**, for the US West Coast. Sensors for what a gauge nearby measures, for two days ahead, and for what was forecast two days ago, to see how good it is. The tide card mentions it only when a change of 2 °F or more is coming.

## 0.9.1

- An iPhone no longer asks about its compass at every visit. It is asked only when you tap *Compass* on the night sky, not when the card opens or the sky is touched.

## 0.9.0

- A light map under the shore of the wave card, in California: lines of equal height on the land and of equal depth on the sea floor. It shows the canyons, points and shelves that make the waves differ from one beach to the next. The heights are NOAA's and come with the integration, so nothing more is fetched.
- The wave card has names along the whole coast of California, not only around La Jolla: some 390 beaches, points and piers, most of them from the California Coastal Commission's list of public access. *Start at this place* in the card editor offers the ones on your stretch of shore. Where the names would overlap some are left out; their dots can still be tapped.
- No line is drawn across the Golden Gate and harbor mouths, and a bay behind the shore, such as Carmel Bay from Pacific Grove, is water.

## 0.8.0

- New: a wave card. The height of the waves for five days, how much of it is swell from far away, and the direction and period for each day. On the coast of California it also shows 12 km of shore from the land, with a bar for the waves at every second of Scripps' prediction sites, 200 m apart: touch the curve and the shore follows, tap the shore and the curve is for that place.
- Waves are the one thing this cannot work out at home, so they are off until you turn on *Wave forecast* in the options. In California the forecast comes from CDIP at Scripps Institution of Oceanography. Elsewhere it is Open-Meteo's for the open sea, which is sent your location to about a kilometer. It is fetched four times a day and kept through a restart.
- The time to sunburn is in the size of the weather card's text.

## 0.7.0

- The night sky has some 900 stars, down to magnitude 4.5, instead of the 47 brightest.
- Touch the sky, or point at it, for the constellations: thin lines, their names, and the names of the brightest stars. They turn with the sky and go a few seconds after you let go. *Constellations* in the card editor, or `constellations: always` or `never`, changes that.

## 0.6.1

- The Compass button no longer disappears on a phone that has a compass: not after it was turned off and the page opened again, and not when the phone is slow to send its first reading. The card says when nothing has come yet or the phone did not allow it.
- On the Sun card, the note about sunburn time is right under the time it explains.

## 0.6.0

- The night sky can face any way. Drag the sky or turn the compass dial under it, or tap a side of the dial.
- On a phone the sky follows the phone's compass, corrected to true north. It is on unless you turn it off, with *Turn the sky with the phone's compass* in the card editor, `compass: false`, or the button on the card. An iPhone asks once, when you tap the sky. The phone has to reach Home Assistant by an https address.
- Full moons have their North American names: Wolf, Harvest, Blue and so on.

## 0.5.0

- A solar forecast for the Energy dashboard, worked out on your server. Choose the meter of your panels and it learns from the last two weeks, so there is nothing to fill in about their size or direction, and the shade at each hour is taken in. Sensors for today, what is left of today, tomorrow, this and the next hour, and the power now.
- A UV level sensor: low, moderate, high, very high or extreme.
- The cards' data gives the latitude only to a tenth of a degree.

## 0.4.2

- Wording: "Some clouds tonight" and "26% cloud cover".

## 0.4.1

- After a restart, clouds and air pressure appear as soon as the weather entity is ready, instead of up to five minutes later.

## 0.4.0

- Every card can start with a summary: the main points in plain words, in a capsule tinted with your theme's color. It is off unless you turn it on, with *Summary at the top* in the card editor or `summary: true`.

## 0.3.0

- A new card, time to sunburn: a slider over the six Fitzpatrick skin types, and how long each can be in today's sun from any start time.
- Time to sunburn follows the UV as it rises and falls, instead of assuming it stays as it is now.
- Tides: a week view, and very low tides in daylight as a sensor, a calendar and a line on the card.
- Sun: length of the day, solar noon, golden hour and the three twilights. Twilight is drawn in the year graph, and places where the Sun does not set are drawn right.
- Moon: five weeks of phases, quarters, moonlight in lux, and when it stands highest, as the planets do.
- Meteor showers: 31 are checked instead of 10, and those worth a look from the place are listed. From the International Meteor Organization's 2027 calendar.
- Other places besides home, each in its own time zone.
- Dragging on a phone is steadier, and a reading stays a few seconds after the finger lifts.

## 0.2.0

- Tidal currents: sensors for speed, direction, slack water and the next flood and ebb, and a card with the curve. They cover US waters.
- Tides at US stations follow NOAA's own conventions for a dozen smaller waves. La Jolla is now within 0.02 ft of NOAA's table, and Anchorage, which could be a foot off, within 0.1 ft.
- The sunlight card keeps its figures on one line.

## 0.1.0

First version: tides, the night sky and sunlight, calculated from your home location.
