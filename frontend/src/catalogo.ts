// Catalogo delle edizioni (REQ-UI-20): panoramica, filtri a faccette con i conteggi, ricerca e pagine.
// Prima la panoramica, poi filtro e dettaglio su richiesta (Shneiderman 1996, doi:10.1109/VL.1996.545307); ogni
// faccetta mostra quante edizioni restano scegliendola, così non si finisce in un elenco vuoto
// (Yee et al. 2003, doi:10.1145/642611.642681).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.

export interface Edizione {
  id: number; portale: string; codice: string; titolo: string; url: string; gruppo: string; curatori: string
  periodo: string; consistenza: string; doi: string; dimensione: string; note: string; tipo: string
  presente: boolean; fonte: number | null; fonte_slug: string | null; versioni: number; segui: boolean
  /** la fonte importata è disattivata (REQ-AGG-09): non conta e non si aggiorna di notte */
  fonte_attiva?: boolean | null
  /** la fonte usa una versione precedente fissata a mano (REQ-AGG-08): lo aggiunge il catalogo, da «versioni in uso» */
  versione_fissata?: boolean
  controllata_il: string | null; esito: string
}

export const NOMI_PORTALI: Record<string, string> = { textor: 'Textor', 'mezzogiorno-medievale': 'Mezzogiorno medievale', openmgh: 'openMGH' }
export const PER_PAGINA = 25

const ROMANI: [number, string][] = [[1000, 'M'], [900, 'CM'], [500, 'D'], [400, 'CD'], [100, 'C'], [90, 'XC'], [50, 'L'],
  [40, 'XL'], [10, 'X'], [9, 'IX'], [5, 'V'], [4, 'IV'], [1, 'I']]
export function romano(n: number): string {
  let out = ''
  for (const [v, s] of ROMANI) while (n >= v) { out += s; n -= v }
  return out
}
const VALORE: Record<string, number> = { I: 1, V: 5, X: 10, L: 50, C: 100, D: 500, M: 1000 }
function arabo(r: string): number {
  let t = 0
  for (let i = 0; i < r.length; i++) {
    const v = VALORE[r[i]], w = VALORE[r[i + 1]] ?? 0
    t += v < w ? -v : v
  }
  return t
}

/** I secoli coperti dal periodo dichiarato: «sec. XIII», «sec. XII-XIII», «1265-1269», «1291». */
export function secoli(periodo: string): string[] {
  const p = periodo.trim()
  const r = p.match(/sec(?:\.|oli?)\s*([IVXLC]+)(?:\s*[-–]\s*([IVXLC]+))?/i)
  if (r) {
    const a = arabo(r[1].toUpperCase()), b = r[2] ? arabo(r[2].toUpperCase()) : a
    return Array.from({ length: Math.max(0, b - a) + 1 }, (_, i) => romano(a + i))
  }
  const anni = [...p.matchAll(/\b(\d{3,4})\b/g)].map(m => Number(m[1])).filter(n => n >= 300 && n <= 1700)
  if (!anni.length) return []
  const a = Math.floor((Math.min(...anni) - 1) / 100) + 1, b = Math.floor((Math.max(...anni) - 1) / 100) + 1
  return Array.from({ length: b - a + 1 }, (_, i) => romano(a + i))
}

export type Stato = 'importate' | 'seguite' | 'da-importare' | 'non-elencate' | 'fissate' | 'disattivate'
export const STATI: Record<Stato, string> = {
  importate: 'importate', seguite: 'seguite ogni notte', 'da-importare': 'da importare', 'non-elencate': 'non più elencate',
  fissate: 'con versione fissata', disattivate: 'disattivate',
}
export function stati(e: Edizione): Stato[] {
  const s: Stato[] = [e.fonte !== null ? 'importate' : 'da-importare']
  if (e.segui) s.push('seguite')
  if (!e.presente) s.push('non-elencate')
  if (e.versione_fissata) s.push('fissate')
  if (e.fonte_attiva === false) s.push('disattivate')
  return s
}

export interface Filtri { portale: string; gruppo: string; stato: string; tipo: string; secolo: string; q: string }
export type Faccetta = keyof Omit<Filtri, 'q'>

function valori(e: Edizione, f: Faccetta): string[] {
  switch (f) {
    case 'portale': return [e.portale]
    case 'gruppo': return [e.gruppo || '(senza gruppo)']
    case 'stato': return stati(e)
    case 'tipo': return [e.tipo]
    case 'secolo': { const s = secoli(e.periodo); return s.length ? s : ['non indicato'] }
  }
}

function corrisponde(e: Edizione, filtri: Filtri, salvo?: Faccetta): boolean {
  for (const f of ['portale', 'gruppo', 'stato', 'tipo', 'secolo'] as Faccetta[]) {
    if (f === salvo || !filtri[f]) continue
    if (!valori(e, f).includes(filtri[f])) return false
  }
  const q = filtri.q.trim().toLowerCase()
  return !q || `${e.titolo} ${e.codice} ${e.curatori} ${e.fonte_slug ?? ''}`.toLowerCase().includes(q)
}

export function filtra(edizioni: Edizione[], filtri: Filtri): Edizione[] {
  return edizioni.filter(e => corrisponde(e, filtri))
}

/** Per ogni valore della faccetta, quante edizioni restano con gli altri filtri attivi. */
export function conteggi(edizioni: Edizione[], filtri: Filtri, f: Faccetta): [string, number][] {
  const c = new Map<string, number>()
  for (const e of edizioni) if (corrisponde(e, filtri, f)) for (const v of valori(e, f)) c.set(v, (c.get(v) ?? 0) + 1)
  const ordine = f === 'secolo'
    ? (a: string) => (a === 'non indicato' ? 1e6 : arabo(a))
    : f === 'stato' ? (a: string) => Object.keys(STATI).indexOf(a) : null
  return [...c.entries()].sort((a, b) => (ordine ? ordine(a[0]) - ordine(b[0]) : b[1] - a[1] || a[0].localeCompare(b[0])))
}

export type Ordine = 'importate' | 'titolo' | 'periodo'
/** «importate»: prima le importate e seguite, poi le altre; dentro, per titolo. */
export function ordina(edizioni: Edizione[], ordine: Ordine): Edizione[] {
  const peso = (e: Edizione) => (e.fonte !== null ? 0 : 2) - (e.segui ? 1 : 0)
  const inizio = (e: Edizione) => { const s = secoli(e.periodo); return s.length ? arabo(s[0]) : 99 }
  return [...edizioni].sort((a, b) =>
    (ordine === 'importate' ? peso(a) - peso(b) : ordine === 'periodo' ? inizio(a) - inizio(b) : 0)
    || a.titolo.localeCompare(b.titolo, 'it'))
}

export function pagina<T>(righe: T[], n: number, per = PER_PAGINA): { righe: T[]; pagine: number; n: number } {
  const pagine = Math.max(1, Math.ceil(righe.length / per))
  const k = Math.min(Math.max(1, n), pagine)
  return { righe: righe.slice((k - 1) * per, k * per), pagine, n: k }
}
