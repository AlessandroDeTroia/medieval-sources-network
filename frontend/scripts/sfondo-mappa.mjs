// Genera src/assets/terre-mediterraneo.json, lo sfondo semplice della mappa dei luoghi: le terre emerse di Natural Earth
// (1:50 milioni, pubblico dominio, dal pacchetto world-atlas) ritagliate attorno al Mediterraneo, senza confini moderni.
// Si usa dove le tessere di OpenStreetMap non si possono caricare (versione dimostrativa, installazioni senza rete).
// Uso: node scripts/sfondo-mappa.mjs. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
import { readFileSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { feature } from 'topojson-client'
import { clipPolygon } from 'lineclip'

const require = createRequire(import.meta.url)
const BBOX = [-45, 0, 115, 80]                  // ovest, sud, est, nord: ben oltre Europa e Mediterraneo, i bordi non si vedono
const PRECISIONE = 1e3                            // tre decimali: circa 100 m, più che sufficienti a questa scala
const topo = JSON.parse(readFileSync(require.resolve('world-atlas/land-50m.json'), 'utf8'))
const terre = feature(topo, topo.objects.land)
const arrotonda = ring => {
  const r = ring.map(([x, y]) => [Math.round(x * PRECISIONE) / PRECISIONE, Math.round(y * PRECISIONE) / PRECISIONE])
  const [a, z] = [r[0], r[r.length - 1]]
  return a[0] === z[0] && a[1] === z[1] ? r : [...r, a]   // anelli chiusi, come vuole GeoJSON
}
const poligoni = []
for (const f of terre.features) {
  const multi = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates
  for (const poly of multi) {
    const esterno = clipPolygon(poly[0], BBOX)
    if (esterno.length < 4) continue
    const buchi = poly.slice(1).map(r => clipPolygon(r, BBOX)).filter(r => r.length >= 4)
    poligoni.push([esterno, ...buchi].map(arrotonda))
  }
}
const out = {
  type: 'FeatureCollection',
  features: [{ type: 'Feature', properties: { fonte: 'Natural Earth 1:50m, pubblico dominio (world-atlas 2.0.2)' },
    geometry: { type: 'MultiPolygon', coordinates: poligoni } }],
}
writeFileSync(new URL('../src/assets/terre-mediterraneo.json', import.meta.url), JSON.stringify(out))
console.log(`${poligoni.length} poligoni, ${JSON.stringify(out).length} byte`)
