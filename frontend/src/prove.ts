// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Letture verificabili (REQ-CMP-10): su che cosa poggia una frase di Esplora. Ogni frase dice la misura, la soglia che ne
// ha scelto le parole, che cosa è incerto, e indica i legami da cui viene: di ognuno si leggono i passi delle fonti.
import { exploreParams, get, type ExploreQuery, type GraphData, type Page, type PassiInsieme, type Relazione } from './api'
import { formatoNumeri, tr } from './lingua'

/** Due schede unite da un legame della rete. */
export type Coppia = [number, number]
export interface Base {
  misura?: string
  /** la soglia che ha scelto le parole, con il valore di questa rete */
  soglia?: string
  incerto?: string
  /** i legami da cui viene la frase, dal più forte: di ognuno si leggono i passi */
  coppie?: Coppia[]
  /** la scheda che elenca le menzioni contate dalla frase */
  scheda?: { id: number; label: string }
}
export interface Frase extends Base { testo: string }
/** Quanti legami si aprono sotto una frase: gli altri si leggono dal grafo. */
export const LEGAMI_PER_FRASE = 3
/** Quanti passi si leggono per ogni legame. */
export const PASSI_PER_LEGAME = 2

const n0 = formatoNumeri({ maximumFractionDigits: 0 })

/** I legami più forti della rete, o tra quelli che passano il filtro. */
export function legamiForti(rete: Pick<GraphData, 'edges'>, tieni: (a: number, b: number) => boolean = () => true, quanti = LEGAMI_PER_FRASE): Coppia[] {
  return rete.edges.filter(([a, b]) => a !== b && tieni(a, b)).sort((x, y) => y[2] - x[2]).slice(0, quanti).map(([a, b]) => [a, b])
}
/** I legami più forti di un nodo, con il nodo al primo posto. */
export function legamiDi(rete: Pick<GraphData, 'edges'>, id: number, tieni: (altro: number) => boolean = () => true, quanti = LEGAMI_PER_FRASE): Coppia[] {
  return legamiForti(rete, (a, b) => (a === id && tieni(b)) || (b === id && tieni(a)), quanti).map(([a, b]) => (a === id ? [a, b] : [b, a]))
}
/** Quante menzioni dei nodi nominati sono inferite, cioè dedotte e non scritte nel testo. */
export function menzioniInferite(rete: Pick<GraphData, 'nodes'>, ids: number[]): string | undefined {
  const voci = rete.nodes.filter(n => ids.includes(n[0]) && n[4] > 0)
    .map(n => tr('{0}, menzioni inferite: {1} su {2}', { 0: n[1], 1: n0(n[4]), 2: n0(n[2]) }))
  return voci.length ? voci.join('; ') : undefined
}

/** Ciò che rende incerta l'intera lettura: nodi nascosti, menzioni inferite, date larghe più del periodo. */
export interface Limiti {
  /** la rete calcolata, quando il disegno ne mostra solo una parte per i filtri della vista */
  intera?: { nodi: number; legami: number } | null
  /** la rete dell'ambito, quando il server l'ha ridotta ai nodi più legati */
  ridotta?: { nodi: number; legami: number } | null
  /** il nodo tolto per prova */
  senza?: string | null
  /** con un periodo scelto: documenti senza data, rimasti fuori, e quota del peso che viene da date ereditate */
  periodo?: { senzaData: number; ereditate: number } | null
}
export function limitiLettura(rete: Pick<GraphData, 'nodes' | 'edges'>, l: Limiti): string[] {
  const out: string[] = []
  const qui = { 0: n0(rete.nodes.length), 1: n0(rete.edges.length) }
  if (l.intera) out.push(tr('Nodi nascosti: le frasi contano solo ciò che è disegnato, nodi {0} su {2} e legami {1} su {3}; il resto lo lasciano fuori i filtri del disegno.', { ...qui, 2: n0(l.intera.nodi), 3: n0(l.intera.legami) }))
  if (l.ridotta) out.push(tr('Rete ridotta ai nodi più legati: l\'ambito ha {0} nodi e {1} legami, chi ne ha pochi non è contato.', { 0: n0(l.ridotta.nodi), 1: n0(l.ridotta.legami) }))
  if (l.senza) out.push(tr('{0} è fuori dalla rete per prova.', { 0: l.senza }))
  const inferiti = rete.nodes.filter(n => n[4] > 0).length
  if (inferiti) out.push(tr('Menzioni inferite, cioè dedotte e non scritte nel testo: i nodi che ne hanno almeno una sono {0} su {1}.', { 0: n0(inferiti), 1: qui[0] }))
  if (l.periodo) {
    out.push(tr('Date incerte: un documento datato a più anni conta per la sola parte che cade nel periodo, come se ogni giorno fosse ugualmente probabile (Ratcliffe 2000).'))
    if (l.periodo.senzaData) out.push(tr('Documenti senza data, fuori dal periodo: {0}.', { 0: n0(l.periodo.senzaData) }))
    if (l.periodo.ereditate > 0) out.push(tr('Date ereditate dalla fonte o dalla raccolta: portano il {0} del peso.', { 0: formatoNumeri({ style: 'percent', maximumFractionDigits: 0 })(l.periodo.ereditate) }))
  }
  return out
}

/** La frase con la sua base, come testo semplice: per la scheda esportata. */
export const conBase = (f: Frase) => {
  const base = [f.misura && tr('misura: {0}', { 0: f.misura }), f.soglia && tr('soglia: {0}', { 0: f.soglia }), f.incerto].filter(Boolean).join('; ')
  return base ? `${f.testo} [${base}]` : f.testo
}

// ------------------------------------------------------------------ i passi di un legame
/** I parametri di Esplora che scelgono i passi: fonti, periodo, unità, inferenze. Rete ego, limite e livelli riguardano il disegno. */
export function ambitoDeiPassi(q: ExploreQuery): Record<string, string> {
  const { persona: _p, raggio: _r, limite: _l, livelli: _v, copresenza: _c, pesi: _w, relazioni: _t, durate: _d, legami: _g, ufficio: _u, ufficio_tieni: _ut, ufficio_togli: _uo, ...ambito } = exploreParams(q)
  return ambito
}
/** I passi in cui le due schede sono citate nella stessa unità. */
export const passiInsieme = (ambito: Record<string, string>, a: number, b: number) =>
  get<PassiInsieme>('esplora/legame/', { ...ambito, a: String(a), b: String(b) })
/** Le relazioni dichiarate tra le due schede, ognuna con il suo passo. */
export const relazioniTra = async (a: number, b: number) =>
  (await get<Page<Relazione>>('esplora/relazioni/', { entita: String(a), con: String(b) })).results
    .filter(r => r.status !== 'rifiutato' && r.status !== 'rinviato')
