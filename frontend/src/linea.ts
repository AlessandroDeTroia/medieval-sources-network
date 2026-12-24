// Linea del tempo di una persona (REQ-UI-11), senza disegno: arco di anni, tratti certi e incerti, righe per archivio.
// Una data imprecisa occupa tutti i suoi anni come tratto incerto, più chiaro e a trama: un valore più chiaro e una trama
// si leggono come «meno certo», un colore diverso no (MacEachren et al. 2012, doi:10.1109/TVCG.2012.279).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import type { FattoLinea, LineaPersona } from './api'
import { tr } from './lingua'
import type { Finestra } from './tempo'

/** Gli anni di una data; null dove è aperta («dopo il 1267»). */
export interface Anni { da: number | null; a: number | null }
/** Un pezzo di barra, anni compresi. */
export interface Tratto { da: number; a: number; certo: boolean }
/** Una barra della linea; `daPrima` e `oltre`: l'inizio o la fine non sono noti. */
export interface Barra { tratti: Tratto[]; daPrima: boolean; oltre: boolean }
export interface Riga {
  chiave: string; tipo: 'vita' | 'floruit' | 'carica' | 'evento'; nome: string; anni: string; archivio: string; elemento: string
  barra: Barra; fatti: FattoLinea[]
}

const nota = (x: Anni | null): x is Anni => !!x && (x.da !== null || x.a !== null)
const primo = (x: Anni) => (x.da ?? x.a)!
const ultimo = (x: Anni) => (x.a ?? x.da)!

/** «1232», «1231–1235», «dopo il 1267», «entro il 1200»; vuoto se la data manca. */
export function scriviAnni(x: Anni | null): string {
  if (!nota(x)) return ''
  if (x.a === null) return tr('dopo il {0}', { 0: x.da })
  if (x.da === null) return tr('entro il {0}', { 0: x.a })
  return x.da === x.a ? String(x.da) : `${x.da}–${x.a}`
}

/** Dall'inizio alla fine: certo dove si è sicuri, incerto negli anni in cui l'inizio o la fine possono cadere. */
export function barra(inizio: Anni | null, fine: Anni | null): Barra {
  const i = nota(inizio) ? inizio : null, f = nota(fine) ? fine : null
  const tratti: Tratto[] = []
  const metti = (da: number, a: number, certo: boolean) => { if (da <= a) tratti.push({ da, a, certo }) }
  if (i && f && ultimo(i) > primo(f)) metti(Math.min(primo(i), primo(f)), Math.max(ultimo(i), ultimo(f)), false)
  else if (i || f) {
    const da = i ? ultimo(i) : primo(f!), a = f ? primo(f) : ultimo(i!)
    if (i) metti(primo(i), da - 1, false)
    metti(da, a, true)
    if (f) metti(a + 1, ultimo(f), false)
  }
  return { tratti, daPrima: !i || i.da === null, oltre: !f || f.a === null }
}
/** Un momento solo: certo se è un anno, incerto se è un intervallo. */
export function momento(x: Anni): Barra {
  return { tratti: nota(x) ? [{ da: primo(x), a: ultimo(x), certo: primo(x) === ultimo(x) }] : [], daPrima: x.da === null, oltre: x.a === null }
}

const insieme = (fatti: FattoLinea[]): Anni | null => {
  const da = fatti.map(f => f.da).filter(x => x !== null), a = fatti.map(f => f.a).filter(x => x !== null)
  return fatti.length ? { da: da.length ? Math.min(...da) : null, a: a.length ? Math.max(...a) : null } : null
}

/** Nascita e morte in una riga per archivio, poi il floruit, poi cariche ed eventi nell'ordine in cui cominciano. */
export function righe(fatti: FattoLinea[]): Riga[] {
  const datati = fatti.filter(f => f.da !== null || f.a !== null)
  const out: Riga[] = []
  for (const archivio of new Set(datati.filter(f => f.tipo === 'nascita' || f.tipo === 'morte').map(f => f.archivio))) {
    const suoi = datati.filter(f => f.archivio === archivio && (f.tipo === 'nascita' || f.tipo === 'morte'))
    const n = insieme(suoi.filter(f => f.tipo === 'nascita')), m = insieme(suoi.filter(f => f.tipo === 'morte'))
    out.push({ chiave: `vita-${archivio}`, tipo: 'vita', nome: n && m ? tr('Nascita e morte') : n ? tr('Nascita') : tr('Morte'),
      anni: n && m ? `${scriviAnni(n)} – ${scriviAnni(m)}` : scriviAnni(n ?? m), archivio, elemento: suoi[0].elemento, barra: barra(n, m), fatti: suoi })
  }
  for (const tipo of ['floruit', 'fatto'] as const) {
    for (const f of datati.filter(x => tipo === 'floruit' ? x.tipo === 'floruit' : x.tipo === 'carica' || x.tipo === 'evento')) {
      const { inizio, fine } = f.tempo
      const periodo = !!(inizio || fine)
      out.push({ chiave: String(f.id), tipo: f.tipo as Riga['tipo'], nome: f.tipo === 'floruit' ? tr('Floruit') : f.etichetta,
        anni: periodo ? `${scriviAnni(inizio ?? null) || '?'} – ${scriviAnni(fine ?? null) || '?'}` : scriviAnni(f),
        archivio: f.archivio, elemento: f.elemento, barra: periodo ? barra(inizio ?? null, fine ?? null) : momento(f), fatti: [f] })
    }
  }
  return out
}

/** Cariche ed eventi che l'archivio non data: si elencano, non si disegnano. */
export const senzaData = (fatti: FattoLinea[]) => fatti.filter(f => (f.tipo === 'carica' || f.tipo === 'evento') && f.da === null && f.a === null)

/** L'arco della linea: tutte le date, con un po' di margine; null se non ce n'è nessuna. */
export function arco(l: LineaPersona): Finestra | null {
  const anni = [...l.menzioni.serie.map(x => x.anno), ...l.fatti.flatMap(f => [f.da, f.a]).filter(x => x !== null)]
  if (!anni.length) return null
  const da = Math.min(...anni), a = Math.max(...anni)
  const margine = Math.max(2, Math.round((a - da) * 0.04))
  return { da: da - margine, a: a + margine }
}

/** Gli anni con menzioni fuori dalla vita, uniti in un segno solo quando sono a meno di `vicini` anni. */
export function trattiFuori(serie: LineaPersona['menzioni']['serie'], vicini: number): Finestra[] {
  const out: Finestra[] = []
  for (const { anno } of serie.filter(x => x.fuori > 0)) {
    const u = out[out.length - 1]
    if (u && anno - u.a <= vicini) u.a = anno
    else out.push({ da: anno, a: anno })
  }
  return out
}
