"""Builds data/shore.csv.gz from CDIP's table of prediction sites.

https://cdip.ucsd.edu/MOP_v1.1/CA_v1.1_transect_definitions.txt
python dev/build_shore.py CA_v1.1_transect_definitions.txt
"""
import gzip
import sys

rows = []
for line in open(sys.argv[1], encoding="utf-8"):
    part = line.split("\t")
    if len(part) > 8 and part[0].strip().isdigit():
        # Label, then where the beach ends inland, which draws the shoreline.
        rows.append(f"{part[1].strip()},{float(part[3]):.4f},{float(part[2]):.4f}\n")
with gzip.GzipFile("custom_components/earth_universe/data/shore.csv.gz", "wb", 9, mtime=0) as out:
    out.write("".join(rows).encode())
print(len(rows), "sites")
