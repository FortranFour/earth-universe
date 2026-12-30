# Tide data

`stations.jsonl.gz`, `currents.jsonl.gz` and `waves.json` are packed by `dev/build_stations.mjs` from the
[Neaps tide database](https://github.com/openwatersio/tide-database) 0.10.20260924 and
its tide predictor (MIT). Heights are rounded to 0.1 mm, timings to 0.1°, and waves
under 0.5 mm are left out. The stations come from:

| Source | Licence |
| --- | --- |
| US National Oceanic and Atmospheric Administration | Public domain |
| Canadian Hydrographic Service, via Neaps | MIT |
| Kartverket / Norwegian Mapping Authority | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| TICON-4: Hart-Davis, M., Dettmering, D., Seitz, F. (2025), [doi:10.17882/109129](https://doi.org/10.17882/109129) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); 282 stations are [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) |

The tide sensor shows the source and licence of the station in use.

# The shore of California, and the wave forecasts

`shore.csv.gz` has the labels and beach positions of the prediction sites of CDIP's MOP v1.1 model, from its [table of transects](https://cdip.ucsd.edu/MOP_v1.1/), packed by `dev/build_shore.py`. The forecasts and the estimates from buoys are fetched from the [Coastal Data Information Program](https://cdip.ucsd.edu), Scripps Institution of Oceanography, whose files say: "These data may be redistributed and used without restriction." CDIP is supported by the U.S. Army Corps of Engineers and the California Department of Boating and Waterways.

`shore-names.csv` names places by the site in front of them. Most names and positions are from the [California Coastal Commission's list of public access](https://www.coastal.ca.gov/open-data/), chosen and shortened by hand. California's [conditions of use](https://www.ca.gov/use/) place such information in the public domain.

`relief.bin` has the heights and depths near the shore, packed by `dev/build_relief.py` from the DEM global mosaic of NOAA's [National Centers for Environmental Information](https://www.ncei.noaa.gov/products/coastal-elevation-models). Not for navigation.

Elsewhere the forecast is from [Open-Meteo.com](https://open-meteo.com), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), free for non-commercial use, with data of MeteoFrance, ECMWF, NOAA and DWD.

# Sea level and water temperature

`sea.json` has NOAA gauges and places of its models, by number. The forecasts are fetched from NOAA's Surge and Tide Operational Forecast System (STOFS-2D-Global), West Coast Operational Forecast System and CO-OPS gauges, all in the public domain.

# Stars and constellation lines

Packed into `www/earth-universe-cards.js` by `dev/build_sky.py` from [d3-celestial](https://github.com/ofrohn/d3-celestial) 0.7.35, under this licence:

Copyright (c) 2015, Olaf Frohn
All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
