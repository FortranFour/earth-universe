"""Builds data/relief.bin, the heights within 6.4 km of the shore of California.

From NOAA NCEI's DEM global mosaic, asked for in blocks 0.2 degree high with 0.0005 degree pixels:
https://gis.ngdc.noaa.gov/arcgis/rest/services/DEM_mosaics/DEM_global_mosaic/ImageServer/exportImage
The answers are put in one gzipped file. For each block: its south edge in thousandths of a degree, its
columns, its west edge in steps of 0.00125 degree, then quarter meters as int16, from the north west.

python dev/build_relief.py blocks.gz
"""
import gzip
import json
import math
import struct
import sys
import zlib

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

DATA = "custom_components/earth_universe/data/"
REACH_KM = 6.4

raw = gzip.open(sys.argv[1]).read()
with gzip.open(DATA + "shore.csv.gz", "rt") as file:
    shore = np.array([[float(v) for v in line.split(",")[1:]] for line in file])
head, blobs, at = [], [], 0
while at < len(raw):
    south, columns, west = struct.unpack_from("<IIi", raw, at)
    fine = np.frombuffer(raw, "<i2", 400 * columns, at + 12).reshape(400, columns)[::-1] / 4
    at += 12 + 800 * columns
    fine = ndimage.gaussian_filter(fine, (0.8, 1))
    wide = math.floor(columns / 2.5)
    # The middles of the cells, in fine pixels.
    rows, cols = np.arange(200) * 2 + 0.5, np.arange(wide) * 2.5 + 0.75
    height = ndimage.map_coordinates(fine, np.meshgrid(rows, cols, indexing="ij"), order=1, mode="nearest")
    byte = np.rint(128 + 3 * np.sign(height) * np.sqrt(abs(height))).clip(1, 255).astype("u1")
    latitude = (south + np.arange(200) + 0.5) / 1000
    shrink = math.cos(math.radians(south / 1000 + 0.1))
    longitude = (west + np.arange(wide) + 0.5) * 0.00125 * shrink
    away, _ = cKDTree(shore * [1, shrink]).query(np.stack(np.meshgrid(latitude, longitude, indexing="ij"), -1))
    byte[away * 111.2 > REACH_KM] = 0
    blobs.append(zlib.compress(np.diff(byte.astype("i2"), axis=1, prepend=0).astype("u1").tobytes(), 9))
    head.append([south, west, wide, len(blobs[-1])])
index = json.dumps(head, separators=(",", ":")).encode()
with open(DATA + "relief.bin", "wb") as out:
    out.write(struct.pack("<I", len(index)) + index + b"".join(blobs))
print(len(head), "blocks")
