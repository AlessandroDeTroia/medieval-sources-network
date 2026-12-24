// Grandezza dei cerchi sulla mappa dei luoghi (REQ-ANA-34): dipende dallo zoom, cioè da quanto spazio c'è tra un luogo e
// l'altro sullo schermo. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
import { contrasto } from './rete'

/** Oltre questi luoghi la distanza tipica si stima su un campione: basta l'ordine di grandezza. */
const CAMPIONE = 400

/** Posizione in pixel allo zoom 0 nella proiezione delle mappe web (Mercatore, mondo di 256 pixel); a ogni zoom raddoppia. */
function proietta({ lat, lon }: { lat: number; lon: number }): [number, number] {
  const f = (Math.max(-85, Math.min(85, lat)) * Math.PI) / 180
  return [256 * (lon / 360 + 0.5), 256 * (0.5 - Math.log(Math.tan(Math.PI / 4 + f / 2)) / (2 * Math.PI))]
}
/** La distanza mediana tra un luogo e il più vicino, in pixel allo zoom 0; infinita con meno di due punti diversi. */
export function distanzaTipica(luoghi: { lat: number; lon: number }[]): number {
  const punti = [...new Map(luoghi.map(l => [`${l.lat},${l.lon}`, proietta(l)])).values()]
  if (punti.length < 2) return Infinity
  const passo = Math.max(1, Math.ceil(punti.length / CAMPIONE))
  const vicini: number[] = []
  for (let i = 0; i < punti.length; i += passo) {
    let d = Infinity
    for (let j = 0; j < punti.length; j++) if (j !== i) d = Math.min(d, Math.hypot(punti[i][0] - punti[j][0], punti[i][1] - punti[j][1]))
    vicini.push(d)
  }
  return vicini.sort((a, b) => a - b)[Math.floor((vicini.length - 1) / 2)]
}
/** Raggio dei cerchi in pixel a uno zoom. L'area segue il peso; il massimo cresce con lo spazio tra i luoghi, da 7 pixel
 *  con la mappa larga a 18 da vicino, e si riduce se i pesi sono quasi uguali (come i nodi del grafo, REQ-ANA-32). */
export function raggioLuoghi(pesi: number[], distanza: number, zoom: number): (peso: number) => number {
  const spazio = distanza * 2 ** zoom
  const max = pesi.reduce((m, p) => Math.max(m, p), 0)
  const minimo = Math.max(1.8, Math.min(3.5, 0.3 * spazio))
  const ampio = Math.max(7, Math.min(18, 5 + 0.8 * spazio))
  const tetto = minimo + (ampio - minimo) * (0.4 + 0.6 * contrasto(pesi))
  return p => minimo + (tetto - minimo) * (max > 0 ? Math.sqrt(Math.max(0, p) / max) : 0)
}

/** I luoghi che decidono l'inquadratura: con molti luoghi, i pochi lontanissimi (uno in Etiopia, uno in Persia) farebbero
 *  aprire la mappa così larga che gli altri si leggono male. Restano disegnati, e si trovano allargando (REQ-UI-60). */
export function daInquadrare<T extends { lat: number; lon: number }>(luoghi: T[]): T[] {
  if (luoghi.length < 30) return luoghi
  const limiti = (v: number[]) => { v.sort((a, b) => a - b); return [v[Math.floor(v.length * .02)], v[Math.ceil(v.length * .98) - 1]] }
  const [sud, nord] = limiti(luoghi.map(l => l.lat)), [ovest, est] = limiti(luoghi.map(l => l.lon))
  const dentro = luoghi.filter(l => l.lat >= sud && l.lat <= nord && l.lon >= ovest && l.lon <= est)
  return dentro.length ? dentro : luoghi
}
