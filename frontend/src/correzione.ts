// Quanto cambia la rete dopo aver unito o diviso delle schede (REQ-VAL-22): le frasi, a parole semplici e fisse.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import type { EffettoCorrezione, SchedaCorretta } from './api'

export const contati = (n: number, uno: string, molti: string) => `${n.toLocaleString('it-IT')} ${n === 1 ? uno : molti}`

/** Il posto per betweenness; chi non sta su nessun percorso non ha un posto. */
export const postoIntermediario = (s: SchedaCorretta) => s.betweenness > 0 ? `${s.posti.betweenness}º` : 'nessuno'

/** Che cosa succede ai gruppi della rete, tenendo conto che l'algoritmo varia già da sé. */
export function fraseComunita(e: EffettoCorrezione): string[] {
  const c = e.comunita
  const n = (x: number) => x.toLocaleString('it-IT', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  const out = [`I gruppi ${c.cambiano ? 'cambiano' : 'restano in sostanza gli stessi'}: ripetendo il calcolo, prima e dopo si somigliano ${n(c.somiglianza)}, `
    + `quelli di prima tra loro ${n(c.stabilita)} (1 = identici).`]
  if (c.insieme_prima !== null) out.push(`Prima dell'unione le schede stavano nello stesso gruppo in ${contati(c.insieme_prima, 'prova', 'prove')} su ${c.prove}.`)
  if (c.insieme_dopo !== null) out.push(`Dopo la divisione le schede stanno nello stesso gruppo in ${contati(c.insieme_dopo, 'prova', 'prove')} su ${c.prove}.`)
  return out
}

/** Su quale rete è fatto il confronto. */
export function fraseRete(e: EffettoCorrezione): string {
  const fonti = e.fonti_totali > e.fonti.length ? `nelle ${e.fonti.length} fonti che citano di più queste schede, su ${e.fonti_totali}`
    : e.fonti.length === 1 ? `in «${e.fonti[0].titolo}»` : `nelle ${e.fonti.length} fonti che citano queste schede`
  return `Co-presenza nella stessa frase ${fonti}${e.inferenze ? ', con le menzioni riconosciute in automatico' : ''}: ${contati(e.dopo.nodi, 'scheda', 'schede')}.`
    + (e.pivot ? ` Il ruolo di intermediario è una stima su ${e.pivot} punti di partenza, gli stessi prima e dopo.` : '')
}
