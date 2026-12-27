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
