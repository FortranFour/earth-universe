"""Stand-ins for the two services, in their own formats."""
import json
import math
import re
import struct

# Heights in cm on 11 moments of a storm at La Jolla, December 29, 2026 to January 3, 2027,
# at every second site from D0460 to D0584, as Scripps forecast them.
HOURS = (0, 24, 48, 66, 72, 78, 84, 90, 96, 102, 108)
STORM = """237 182 193 194 181 197 197 197 185 184 162 174 101 33 33 33 33 50 51 52 65 72 174 125 107 106 83 77 75 68 68 70 150 174 182 166 157 143 148 155 146 157 156 148 153 152 142 131 133 140 130 130 131 128 137 157 155 159 163 171 176 167 161
179 141 147 147 139 150 150 138 136 132 125 133 90 23 23 23 23 38 35 36 47 59 137 106 90 83 68 62 59 54 51 53 122 144 147 130 126 114 117 123 115 122 121 118 120 120 112 104 105 108 105 104 105 104 111 127 126 125 125 130 139 133 119
256 206 210 207 197 225 225 201 211 201 176 184 112 30 30 30 30 47 45 47 59 77 187 135 115 120 89 84 78 71 67 71 160 193 205 177 174 158 169 178 165 182 179 170 174 175 165 149 151 156 150 146 147 147 149 188 194 186 188 194 204 203 192
246 190 200 189 182 204 204 188 192 183 161 158 94 23 23 23 23 35 31 32 41 55 164 112 89 95 68 61 55 46 42 43 137 169 177 156 154 136 149 160 145 161 159 151 155 157 148 132 138 141 136 132 133 134 134 171 179 172 169 179 197 194 168
251 207 218 211 199 218 218 204 202 192 165 156 113 33 33 33 33 47 46 49 56 70 160 125 101 112 88 71 61 43 47 48 117 151 179 161 157 143 152 163 151 164 164 160 163 167 160 149 155 158 158 157 158 159 162 188 195 191 188 196 212 210 187
271 253 265 254 246 279 279 255 245 233 194 181 167 50 50 50 50 77 78 85 92 122 184 160 153 169 134 119 98 91 107 89 141 172 240 213 205 197 202 209 201 209 210 208 211 212 208 202 205 207 208 209 209 209 211 225 229 227 224 232 243 236 220
319 308 317 315 320 300 300 286 291 278 237 228 213 67 67 67 67 104 105 110 120 172 221 215 212 217 173 160 128 133 129 111 200 270 297 266 252 245 246 253 247 254 256 255 257 258 253 249 252 253 255 257 258 256 261 270 271 273 277 279 284 275 272
549 495 508 535 464 502 502 510 469 458 408 428 370 103 103 103 103 170 172 165 184 240 373 371 352 327 257 242 201 203 185 190 413 475 491 442 414 392 399 415 403 418 420 411 419 415 408 393 396 407 400 399 403 397 411 439 436 440 453 457 464 455 443
579 507 520 539 470 515 515 529 488 478 420 459 356 96 96 96 96 159 154 145 186 222 412 373 337 303 244 226 195 188 184 201 382 462 493 453 415 390 400 415 403 427 426 415 422 420 406 386 391 404 391 392 394 385 404 432 432 450 457 471 473 455 459
395 355 357 374 327 357 357 357 336 328 287 313 270 78 78 78 78 123 121 115 147 170 280 265 242 219 183 162 148 142 142 149 250 331 342 311 291 272 281 290 283 299 299 294 296 295 287 274 276 284 279 277 279 274 281 308 306 312 319 325 325 317 323
278 250 254 264 234 253 253 246 234 229 204 219 190 57 57 57 57 89 88 84 100 122 197 188 172 157 130 120 107 104 98 100 182 242 250 220 210 196 202 209 203 212 213 210 212 212 206 198 198 203 201 200 201 198 204 225 221 222 228 231 233 227 227"""
ROWS = [[int(v) for v in row.split()] for row in STORM.split("\n")]
FREQUENCY = [0.04 + i * 0.0078 for i in range(28)]


def height(site, hours):
    """Meters, between the moments and the sites."""
    x = min(61.999, max(0, (site - 460) / 2))
    t = min(HOURS[-1] - 0.001, max(0, hours))
    j = next(j for j in range(10) if HOURS[j] <= t < HOURS[j + 1])
    f, g = (t - HOURS[j]) / (HOURS[j + 1] - HOURS[j]), x % 1
    one, two = [ROWS[r][int(x)] * (1 - g) + ROWS[r][int(x) + 1] * g for r in (j, j + 1)]
    return (one + f * (two - one)) / 100


def dods(url, now, count=80):
    """What the OPeNDAP server sends for one site."""
    path, want = str(url).split("?")
    if "_nowcast" in path:
        return seen(path, want, now)
    site = int(re.search(r"/[A-Z]+(\d+)_forecast", path)[1])
    start = (now - 90 * 3600) // 10800 * 10800
    times = [int(start + i * 10800) for i in range(count)]
    cut = re.search(r"waveHs\[(\d+):1:(\d+)\]", want)
    part = range(int(cut[1]), int(cut[2]) + 1) if cut else range(count)
    hs = [height(site, (times[i] - now) / 3600) for i in range(count)]
    # A swell and a wind sea, that together have the height above.
    shape = [math.exp(-(((f - 0.072) / 0.01) ** 2)) + 0.6 * math.exp(-(((f - 0.14) / 0.03) ** 2)) for f in FREQUENCY]
    whole = sum(shape) * 0.0078
    arrays = {"waveTime": ("Int32", [times[i] for i in part])}
    if cut:
        arrays |= {
            "waveHs": ("Float32", [hs[i] for i in part]),
            "waveTp": ("Float32", [14.0 if times[i] < now + 70 * 3600 else 9.0 for i in part]),
            "waveDp": ("Float32", [302.0 if times[i] < now + 70 * 3600 else 285.0 for i in part]),
            "waveFrequency": ("Float32", FREQUENCY), "waveBandwidth": ("Float32", [0.0078] * 28),
            "waveEnergyDensity": ("Float32", [v / whole * (hs[i] / 4) ** 2 for i in part for v in shape]),
        }
    return _answer(arrays)


# As many hours as Scripps had on December 30, 2026.
SEEN = 15328


def was(site, t):
    """Meters at a time in the past."""
    return height(site, 0) * (1 + 0.4 * math.sin(t / 86400 * 1.7) + 0.1 * math.sin(t / 7000))


def seen(path, want, now):
    """The estimates until an hour ago, one for every hour."""
    if ".dds" in path:
        return f"Dataset {{\n    Int32 waveTime[waveTime = {SEEN}];\n}} cdip/x.nc;\n".encode()
    site = int(re.search(r"/[A-Z]+(\d+)_nowcast", path)[1])
    start = int(now // 3600 - SEEN) * 3600
    arrays = {}
    for name, a, b in re.findall(r"(\w+)\[(\d+):1:(\d+)\]", want):
        times = [start + i * 3600 for i in range(int(a), int(b) + 1)]
        arrays[name] = ("Int32", times) if name == "waveTime" else (
            "Float32", [{"waveHs": was(site, t), "waveTp": 13.3, "waveDp": 291.4}[name] for t in times])
    return _answer(arrays)


def _answer(arrays):
    head = "Dataset {\n" + "".join(
        f"    Structure {{\n        {kind} {name}[waveTime = {len(v) // 28}][waveFrequency = 28];\n    }} {name};\n"
        if name == "waveEnergyDensity" else f"    {kind} {name}[x = {len(v)}];\n" for name, (kind, v) in arrays.items()
    ) + "} cdip/x.nc;\n"
    body = b"".join(struct.pack(f">II{len(v)}{'i' if kind == 'Int32' else 'f'}", len(v), len(v), *v) for kind, v in arrays.values())
    return head.encode() + b"\nData:\n" + body


def open_meteo(now, latitude, longitude, empty=False):
    midnight = int(now // 86400 * 86400) - 86400
    hours = list(range(192))
    high = [None if empty else round(1.5 + math.sin(i / 20), 2) for i in hours]
    return json.dumps({"latitude": latitude, "longitude": longitude, "hourly": {
        "time": [midnight + i * 3600 for i in hours], "wave_height": high,
        "swell_wave_height": [None if v is None else v * 0.8 for v in high],
        "wave_period": [10.4] * 192, "wave_direction": [359.8] * 192}})
