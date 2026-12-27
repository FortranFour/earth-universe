// Packs the Neaps tide database into the two files the integration reads.
//   npm i @neaps/tide-database @neaps/tide-predictor && node build_stations.mjs <output folder>
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { stations } from '@neaps/tide-database';
import { constituents as models } from '@neaps/tide-predictor';

const out = process.argv[2];
const FUNDAMENTAL = new Set(['Mm', 'Mf', 'O1', 'K1', 'J1', 'M1B', 'M1C', 'M1', 'M1A', 'M2', 'K2', 'M3', 'L2',
  'gamma2', 'alpha2', 'delta2', 'xi2', 'eta2']);
const leaves = (c, factor = 1, into = {}) => {
  if (FUNDAMENTAL.has(c.name)) into[c.name] = [...(into[c.name] || []), factor];
  else for (const m of c.members) leaves(m.constituent, factor * m.factor, into);
  return into;
};
const phase = (c, factor = 1, sum = [0, 0, 0, 0, 0, 0, 0]) => {
  if (c.coefficients) c.coefficients.forEach((v, i) => { sum[i] += factor * v; });
  else for (const m of c.members) phase(m.constituent, factor * m.factor, sum);
  return sum;
};
const waves = []; const waveIndex = new Map();
const wave = (name) => {
  const c = models[name];
  if (!c) return -1;
  if (!waveIndex.has(c.name)) {
    waveIndex.set(c.name, waves.length);
    waves.push([c.name, c.speed, phase(c), Object.entries(leaves(c)).flatMap(([n, fs2]) => fs2.map((f) => [n, f]))]);
  }
  return waveIndex.get(c.name);
};
const pick = (list) => { const index = new Map(); return (v) => { const k = JSON.stringify(v); if (!index.has(k)) { index.set(k, list.length); list.push(v); } return index.get(k); }; };
const credits = []; const credit = pick(credits);
const keep = new Set();
const tide = stations.filter((s) => s.kind === 'tide');
const byId = new Map(tide.map((s) => [s.id, s]));
const usable = (s) => s && s.type === 'reference' && s.harmonic_constituents.length > 0;
const rows = []; const unknown = {};
for (const s of tide) {
  const ref = s.type === 'subordinate' ? byId.get(s.offsets?.reference) : s;
  if (!usable(ref)) continue;
  const place = [s.locality, s.region, s.country].filter((v, i, a) => v && a.indexOf(v) === i).join(', ');
  const row = { i: s.id, n: s.name, p: place, y: +s.latitude.toFixed(4), x: +s.longitude.toFixed(4),
    c: credit([s.source.name, s.license.type, s.license.commercial_use, s.attribution]) };
  if (s.type === 'subordinate') {
    const o = s.offsets;
    const g = (v, d) => +(v ?? d).toFixed(3);
    const fixed = o.height?.type === 'fixed';
    row.r = o.reference;
    row.o = [g(o.time?.high, 0), g(o.time?.low, 0), g(o.height?.high, fixed ? 0 : 1), g(o.height?.low, fixed ? 0 : 1), fixed ? 1 : 0];
    row.d = s.chart_datum || ref.chart_datum || 'MSL';
  } else {
    const d = s.datums || {};
    const has = typeof d[s.chart_datum] === 'number' && typeof d.MSL === 'number';
    row.d = has ? s.chart_datum : 'MSL';
    row.z = has ? +(d.MSL - d[s.chart_datum]).toFixed(3) : 0;
    row.h = [];
    for (const h of s.harmonic_constituents) {
      if (h.amplitude < 0.0005) continue;
      const w = wave(h.name);
      if (w < 0) { unknown[h.name] = (unknown[h.name] || 0) + 1; continue; }
      row.h.push(w, Math.round(h.amplitude * 1e4), Math.round((((h.phase % 360) + 360) % 360) * 10));
    }
  }
  rows.push(row);
}
fs.writeFileSync(path.join(out, 'waves.json'), JSON.stringify(waves));
const lines = [JSON.stringify({ credits }), ...rows.map((r) => JSON.stringify(r))].join('\n');
fs.writeFileSync(path.join(out, 'stations.jsonl.gz'), zlib.gzipSync(lines, { level: 9 }));
console.log(rows.length, 'stations', waves.length, 'waves; not modelled:', unknown);
