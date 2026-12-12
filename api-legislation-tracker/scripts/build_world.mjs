// Builds map/world.json: country shapes for the tracker's map, keyed by ISO 3166-1 alpha-2 code.
//
// Shapes come from Natural Earth via the world-atlas package (1:110m, public domain). Countries too
// small to appear at that scale (Singapore, Malta, Bahrain, ...) are listed as points from the 1:50m
// file, so the map can still show them as dots. Run it again only to change the source data:
//
//   npm install --prefix /tmp/world world-atlas@2.0.2 topojson-client@3.1.0 i18n-iso-countries@7.14.0
//   NODE_PATH=/tmp/world/node_modules node api-legislation-tracker/scripts/build_world.mjs
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const require = createRequire(join(process.env.NODE_PATH || '.', 'x.js'));
const { feature } = require('topojson-client');
const iso = require('i18n-iso-countries');
const small = require('world-atlas/countries-110m.json');
const large = require('world-atlas/countries-50m.json');

// Areas Natural Earth draws without an ISO numeric code. Kosovo uses the code the EU and many
// statistics agencies use; the other two are shown as part of the country that claims them.
const NO_CODE = { Kosovo: 'XK', 'N. Cyprus': 'CY', Somaliland: 'SO' };

function code(g) {
  if (!g.id) return NO_CODE[g.properties.name] || null;
  return iso.numericToAlpha2(g.id) || null;
}
// Two decimal places (about 1 km) is plenty at this scale and keeps the file small.
// A few shapes (Russia, Fiji, ...) cross the 180th meridian; on a flat map a ring that jumps from
// 180 to -180 draws a stripe across the world. Keep each ring's longitudes continuous instead, so
// the part past the meridian is drawn just beyond the map's edge.
function unwrap(ring) {
  let shift = 0;
  return ring.map((c, i) => {
    if (i) { const d = c[0] + shift - (ring[i - 1][0] + prevShift); if (d > 180) shift -= 360; else if (d < -180) shift += 360; }
    prevShift = shift;
    return [c[0] + shift, c[1]];
  });
}
let prevShift = 0;
function fixRings(g) {
  if (g.type === 'Polygon') return { type: g.type, coordinates: g.coordinates.map(unwrap) };
  return { type: g.type, coordinates: g.coordinates.map((p) => p.map(unwrap)) };
}
function round(c) { return typeof c[0] === 'number' ? [Math.round(c[0] * 100) / 100, Math.round(c[1] * 100) / 100] : c.map(round); }

const shapes = feature(small, small.objects.countries).features;
const seen = new Set();
const countries = [];
for (const f of shapes) {
  const id = code(f);
  if (!id) { console.warn('no code for', f.properties.name); continue; }
  if (id === 'AQ') { seen.add(id); continue; }                        // Antarctica: no instruments, and it fills the map's foot
  seen.add(id);
  countries.push({ type: 'Feature', id, properties: { name: iso.getName(id, 'en') || f.properties.name },
    geometry: { type: f.geometry.type, coordinates: round(fixRings(f.geometry).coordinates) } });
}

// Centre of the largest ring, close enough to place a dot on a small country.
function centre(geom) {
  const polys = geom.type === 'Polygon' ? [geom.coordinates] : geom.coordinates;
  let best = null, bestN = -1;
  for (const p of polys) if (p[0].length > bestN) { best = p[0]; bestN = p[0].length; }
  const xs = best.map((c) => c[0]), ys = best.map((c) => c[1]);
  return [Math.round(((Math.min(...ys) + Math.max(...ys)) / 2) * 100) / 100,
          Math.round(((Math.min(...xs) + Math.max(...xs)) / 2) * 100) / 100];
}
const points = [];
for (const f of feature(large, large.objects.countries).features) {
  const id = code(f);
  if (!id || seen.has(id)) continue;
  seen.add(id);
  const [lat, lng] = centre(f.geometry);
  points.push({ id, name: iso.getName(id, 'en') || f.properties.name, lat, lng });
}

const out = join(dirname(fileURLToPath(import.meta.url)), '..', 'map', 'world.json');
writeFileSync(out, JSON.stringify({
  source: 'Natural Earth 1:110m and 1:50m (public domain), via world-atlas 2.0.2',
  countries: { type: 'FeatureCollection', features: countries },
  points,
}));
console.log(out, countries.length, 'shapes', points.length, 'points');
