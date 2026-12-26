// Quanto dura un legame (REQ-RET-10): le regole e gli anni di una relazione, in parole. Il conto lo fa il server
// (docs/durata-legami.md).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import type { DurataLegame, RegolaDurata, StatoDurate } from './api'
import { tr } from './lingua'

export const NOMI_REGOLE: Record<RegolaDurata, string> = {
  interazione: tr('solo gli anni attestati'),
  'fino-alla-fine': tr('fino alla morte o alla rottura'),
  'tutta-la-vita': tr('finché sono in vita entrambi'),
}
const ESTREMI: Record<string, string> = {
  attestazione: tr('dalle fonti'), nascita: tr('nascita'), archivio: tr('da un archivio moderno'), studioso: tr('data da uno studioso'),
  morte: tr('morte di uno dei due'), rottura: tr('rottura'),
}
/** Origini che non sono un passo delle fonti: archivi compilati oggi. */
export const ARCHIVI_MODERNI = new Set(['wikidata', 'norman-sicily', 'esterno'])

const perche = (k: string) => ESTREMI[k] ? ` (${ESTREMI[k]})` : ''
/** «dal 1240 (dalle fonti) al 1250 (morte di uno dei due)»; ciò che non si sa si dice. */
export function descriviDurata(d: DurataLegame): string {
  if (d.da === null) return tr('inizio non noto, finito entro il {0}{1}', { 0: d.fino, 1: perche(d.fine) })
  if (d.a === null) return tr('dal {0}{1}; fine non nota, contato fino al {2}', { 0: d.da, 1: perche(d.inizio), 2: d.fino })
  if (d.fine === 'attestazione') return d.da === d.a ? tr('attestato nel {0}', { 0: d.da }) : tr('attestato tra il {0} e il {1}', { 0: d.da, 1: d.a })
  return tr('dal {0}{1} al {2}{3}', { 0: d.da, 1: perche(d.inizio), 2: d.a, 3: perche(d.fine) })
}
/** Le regole in vigore, per la scheda che accompagna la rete esportata. */
export function regoleInParole(s: StatoDurate): string {
  const per = (Object.keys(NOMI_REGOLE) as RegolaDurata[]).map(r => [r, s.regole.filter(x => x.regola === r).map(x => x.etichetta)] as const).filter(([, t]) => t.length)
  return [...per.map(([r, t]) => `${NOMI_REGOLE[r]}: ${t.join(', ')}`),
    ...(s.interazioni === 2 ? [tr('le interazioni valgono anche nell\'anno seguente')] : [])].join('; ')
}
