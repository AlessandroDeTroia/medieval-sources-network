// Comunità per livello confrontate, in parole (REQ-ANA-16): quanto i gruppi di un livello somigliano a quelli di un
// altro sulle schede presenti in entrambi, e come i gruppi più grandi di un livello si dividono nell'altro.
// Le soglie delle frasi sono indicative; i numeri restano accanto. L'informazione mutua normalizzata è quella di
// Danon et al. (2005), l'indice di Rand corretto quello di Hubert e Arabie (1985). L'informazione mutua cresce con il
// numero dei gruppi anche quando l'accordo è casuale (Vinh, Epps, Bailey 2010): la frase segue il più prudente dei due.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import { decimali, LOCALE, tr } from './lingua'
import type { ComunitaLivelli, ConfrontoComunita, GruppoDiviso } from './api'

/** Soglie indicative: sopra la prima i gruppi «coincidono in gran parte», sotto la seconda «dicono cose diverse». */
export const SOGLIE = { nmi: [0.7, 0.3], ari: [0.5, 0.1] } as const

/** 2 = coincidono, 1 = in parte, 0 = diversi, secondo un indice. */
const grado = (v: number, [alta, bassa]: readonly [number, number]) => (v >= alta ? 2 : v >= bassa ? 1 : 0)

const due = (n: number) => decimali(n, 2)
const num = (n: number) => n.toLocaleString(LOCALE)

/** Quanto somigliano i gruppi di due livelli, in una frase. */
export function letturaConfronto(c: ConfrontoComunita, etichetta: Record<string, string>): string {
  const a = `«${etichetta[c.a] ?? c.a}»`, b = `«${etichetta[c.b] ?? c.b}»`
  if (c.nmi === null)
    return c.comuni < 2
      ? tr('{a} e {b}: nessuna scheda in comune, i gruppi non si confrontano.', { a, b })
      : tr('{a} e {b}: sulle {2} schede in comune entrambi i livelli formano un gruppo solo.', { a, b, 2: num(c.comuni) })
  if (c.pochi) return tr('{a} e {b}: solo {2} schede in entrambi, troppo poche per confrontare i gruppi.', { a, b, 2: num(c.comuni) })
  const g = Math.min(grado(c.nmi, SOGLIE.nmi), c.ari === null ? 2 : grado(c.ari, SOGLIE.ari))
  const giudizio = g === 2 ? tr('i gruppi coincidono in gran parte')
    : g === 1 ? tr('i gruppi si sovrappongono in parte')
      : tr('i gruppi dicono cose diverse: chi sta insieme in un livello di solito non sta insieme nell\'altro')
  return tr('{a} e {b}: sulle {2} schede presenti in entrambi {giudizio} (informazione mutua normalizzata {4}{5}).', { a, b, 2: num(c.comuni), giudizio, 4: due(c.nmi), 5: c.ari === null ? '' : tr('; Rand corretto {0}', { 0: due(c.ari) }) })
}

/** Un gruppo di un livello seguito nell'altro. */
export function letturaDiviso(d: GruppoDiviso, etichetta: Record<string, string>): string {
  const x = `«${etichetta[d.livello] ?? d.livello}»`, y = `«${etichetta[d.altro] ?? d.altro}»`
  const testa = tr('Il gruppo di {0} in {x} ({2} schede, {3} anche in {y})', { 0: d.capo.nome, x, 2: num(d.dimensione), 3: num(d.comuni), y })
  return d.gruppi_nell_altro === 1
    ? tr('{testa} sta tutto in un gruppo di {y}.', { testa, y })
    : tr('{testa} si divide in {1} gruppi di {y}; il più numeroso ne raccoglie {3}.', { testa, 1: num(d.gruppi_nell_altro), y, 3: num(d.nel_maggiore) })
}

/** Le divisioni più marcate prima: più gruppi nell'altro livello, poi gruppi più grandi. Solo confronti leggibili. */
export function divisiNotevoli(c: ComunitaLivelli, quanti = 6): GruppoDiviso[] {
  return c.confronti.filter(x => !x.pochi).flatMap(x => x.divisi)
    .sort((p, q) => q.gruppi_nell_altro - p.gruppi_nell_altro || q.comuni - p.comuni).slice(0, quanti)
}
