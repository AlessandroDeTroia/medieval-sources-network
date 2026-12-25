// La gerarchia dei tipi di relazione negli elenchi (REQ-MOD-05): un tipo generale comprende i più specifici, che gli stanno
// sotto con un rientro. Il server decide che cosa un tipo comprende e quante coppie; qui si mettono solo in ordine.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import type { LivelloDisponibile, TipoRelazione } from './api'

/** Il nome con il rientro della sua profondità: in una tendina gli spazi semplici si perdono. */
export const rientrato = (etichetta: string, profondita: number) => `${'\u2003'.repeat(profondita)}${etichetta}`

/** I tipi del vocabolario, ognuno dopo il suo padre, con la profondità. Un padre che non c'è nell'elenco non conta. */
export function inGerarchia(tipi: TipoRelazione[]): (TipoRelazione & { profondita: number })[] {
  const noti = new Set(tipi.map(t => t.codice))
  const padre = (t: TipoRelazione) => t.padre && noti.has(t.padre) ? t.padre : null
  const sotto = (p: string | null, profondita: number): (TipoRelazione & { profondita: number })[] =>
    tipi.filter(t => padre(t) === p).flatMap(t => [{ ...t, profondita }, ...sotto(t.codice, profondita + 1)])
  return sotto(null, 0)
}

/** Quante coppie lega un livello nell'ambito, con il tipo a cui è ristretto se ce n'è uno. */
export const coppieDi = (l: LivelloDisponibile, tipo?: string) =>
  tipo ? l.tipi?.find(t => t.codice === tipo)?.coppie ?? 0 : l.coppie

/** Il nome di un livello, con il tipo a cui è ristretto tra parentesi. */
export function nomeRistretto(l: LivelloDisponibile, tipo?: string): string {
  return tipo ? `${l.etichetta} (${nomeTipoIn(l, tipo)})` : l.etichetta
}
/** Il nome di un tipo; senza coppie nell'ambito il server non lo elenca, e resta il codice in parole. */
export const nomeTipoIn = (l: LivelloDisponibile, tipo: string) => l.tipi?.find(t => t.codice === tipo)?.etichetta ?? tipo.replace(/-/g, ' ')
