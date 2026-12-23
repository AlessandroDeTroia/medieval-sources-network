// Rete luogo–luogo sulla mappa di Esplora (REQ-ANA-04): due luoghi sono uniti se le stesse persone sono legate a entrambi.
// È la proiezione della rete a due modi persone–luoghi (Borgatti, Everett 1997) e perde informazione: chi è legato a molti
// luoghi li unisce tutti tra loro. Per questo si conta quante persone diverse stanno dietro a un legame, si disegnano i
// legami più forti e la soglia è scritta (docs/persone-e-luoghi.md).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
import type { LegameLuogo } from './api'
import { COPRESENZA_LUOGO, type LegamePL } from './esplora'

/** [luogo, luogo, persone in comune], con il primo identificativo minore del secondo. */
export type LegameLL = [number, number, number]

/** Con la soglia automatica: quanti legami al massimo, perché la mappa e i luoghi si leggano ancora. */
export const LEGAMI_LEGGIBILI = 100
/** Mai più di questi, qualunque soglia si scelga: oltre, il disegno è una macchia e la mappa rallenta. */
export const LEGAMI_MASSIMI = 1500

/** Per ogni persona i luoghi a cui è legata con i tipi accesi, ciascuno una volta. */
export function luoghiDellePersone(pl: LegamePL[], tipizzati: LegameLuogo[], accesi: Set<string>, luoghi: Set<number>): Map<number, Set<number>> {
  const out = new Map<number, Set<number>>()
  const metti = (p: number, l: number) => {
    if (!luoghi.has(l)) return
    const suoi = out.get(p)
    if (suoi) suoi.add(l)
    else out.set(p, new Set([l]))
  }
  if (accesi.has(COPRESENZA_LUOGO)) for (const [p, l] of pl) metti(p, l)
  for (const [p, l, tipo] of tipizzati) if (accesi.has(tipo)) metti(p, l)
  return out
}

/** I legami tra luoghi, dal più forte. Conta le persone, non i passi: chi è citato spesso non pesa più degli altri. */
export function legamiTraLuoghi(perPersona: Map<number, Set<number>>): LegameLL[] {
  const conta = new Map<number, Map<number, number>>()
  for (const suoi of perPersona.values()) {
    const l = [...suoi].sort((a, b) => a - b)
    for (let i = 0; i < l.length - 1; i++) {
      let riga = conta.get(l[i])
      if (!riga) conta.set(l[i], riga = new Map())
      for (let j = i + 1; j < l.length; j++) riga.set(l[j], (riga.get(l[j]) ?? 0) + 1)
    }
  }
  const out: LegameLL[] = []
  for (const [a, riga] of conta) for (const [b, n] of riga) out.push([a, b, n])
  return out.sort((x, y) => y[2] - x[2] || x[0] - y[0] || x[1] - y[1])
}

/** La soglia più bassa che lascia un numero leggibile di legami. Parte da 2 persone, perché una sola che nomina molti luoghi
 *  li unirebbe tutti; scende a 1 solo se nessuna coppia ne ha di più. */
export function sogliaAutomatica(legami: LegameLL[], massimo = LEGAMI_LEGGIBILI): number {
  const forte = legami[0]?.[2] ?? 1
  if (forte < 2) return 1
  let s = 2
  while (s < forte && legami.length > massimo && legami[massimo][2] >= s) s++
  return s
}

export interface ReteLuoghi { legami: LegameLL[]; soglia: number; totale: number; tagliati: number }
/** I legami da disegnare. `scelta`: la soglia di chi guarda, null = automatica. `intorno`: solo quelli di un luogo, che si
 *  mostrano dal primo se sono pochi. `tra`: solo tra questi luoghi, per esempio quelli della persona scelta. */
export function legamiDaDisegnare(tutti: LegameLL[], scelta: number | null, intorno: number | null, tra: Set<number> | null): ReteLuoghi {
  const candidati = tutti.filter(([a, b]) => (intorno === null || a === intorno || b === intorno) && (!tra || (tra.has(a) && tra.has(b))))
  const soglia = scelta ?? (intorno !== null && candidati.length <= LEGAMI_LEGGIBILI ? 1 : sogliaAutomatica(candidati))
  const sopra = candidati.filter(l => l[2] >= soglia)
  return { legami: sopra.slice(0, LEGAMI_MASSIMI), soglia, totale: candidati.length, tagliati: Math.max(0, sopra.length - LEGAMI_MASSIMI) }
}

/** Le persone che uniscono due luoghi: prima chi è legato a meno luoghi, perché il suo legame dice di più. */
export function personeInComune(perPersona: Map<number, Set<number>>, a: number, b: number): { id: number; luoghi: number }[] {
  return [...perPersona].filter(([, l]) => l.has(a) && l.has(b)).map(([id, l]) => ({ id, luoghi: l.size }))
    .sort((x, y) => x.luoghi - y.luoghi || x.id - y.id)
}

/** Spessore e opacità di una linea: leggere, con i legami forti appena più marcati, così la mappa sotto si legge. Se le linee
 *  sono più di quelle leggibili si alleggeriscono ancora, perché sovrapposte si sommano. */
export function trattoLegame(n: number, massimo: number, minimo: number, quante: number): { weight: number; opacity: number } {
  const t = massimo > minimo ? Math.sqrt((n - minimo) / (massimo - minimo)) : .4
  const folla = Math.max(.35, Math.min(1, Math.sqrt(LEGAMI_LEGGIBILI / Math.max(1, quante))))
  return { weight: .7 + 1.8 * t, opacity: (.22 + .26 * t) * folla }
}
