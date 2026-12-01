// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Accesso all'API REST del backend Django.

export interface Page<T> { count: number; next: string | null; previous: string | null; results: T[] }

export interface Corpus { id: number; slug: string; name: string; area: string; description: string }
export interface Source {
  id: number; slug: string; title: string; portal: string; portal_url: string; connector: string
  kind: string; editor: string; licence: string; corpora: number[]
}
export interface Indicator { code: string; label: string; valore: number | null; livello: string; solo_pubblicazione: boolean }
export interface Evaluation { esito: string; pubblicabile: boolean; indicatori: Indicator[] }
export interface SourceVersion {
  id: number; source: number; label: string; doi: string; sha256: string; retrieved_at: string
  meta: Record<string, unknown>; diagnosis: Record<string, unknown>
  indicators: Record<string, number | null>; evaluation: Evaluation
  outcome: string; outcome_reason: string
}
export interface ExternalId { scheme: string; value: string; cert: string; ignored: boolean }
export interface Entity {
  id: number; kind: string; label: string; attrs: Record<string, unknown>
  latitude: number | null; longitude: number | null; provisional: boolean; merged_into: number | null
  external_ids: ExternalId[]
}
export interface Anomaly {
  id: number; version: number | null; ambito: 'versione' | 'portale'; code: string; level: string; rule: string
  severity: string; target: string; message: string; evidence: Record<string, unknown>
  decision: string; decision_status: string; decided_by: number | null; decided_at: string | null; reason: string
  attiva: boolean; first_run: number | null; last_run: number | null; resolved_at: string | null
}
export interface ValidationRun {
  id: number; scope: 'versione' | 'portale'; version: number | null; trigger: string; requested_by: number | null
  policy_sha256: string; started_at: string; finished_at: string | null; error: string
  stats: { nuove?: number; ancora_presenti?: number; riapparse?: number; non_piu_rilevate?: number; totale?: number
           per_regola?: Record<string, number> }
}
export interface NetworkSpec {
  id?: number; name: string; method: string; unit: string; kinds: string[]
  layers: string[]; filters: Record<string, unknown>; include_inferred: boolean; profile: number | null
}
export interface NetworkParams { metodo: string; unita: string; tipi: string[]; include_inferenze: boolean; versioni: Record<string, string> }
export interface NetworkRunSummary {
  id: number; spec: number; spec_name: string; versions: number[]; created_at: string
  params: NetworkParams; stats: Record<string, number>; sha256: string
}
export interface Confronto { nodi_comuni: number; nodi_persi: number; nodi_nuovi: number;
  forza: { tau: number | null; primi_10: number | null }; betweenness: { tau: number | null; primi_10: number | null } }
export interface Sintesi { osservato: number; media: number; dev: number; z: number | null; p: number }
export interface NetworkCheck {
  id: number; kind: 'robustezza' | 'modello nullo'; params: Record<string, unknown>; created_at: string
  result: {
    varianti?: ({ variante: string } & Confronto)[]
    senza_una_sezione?: ({ sezione: string } & Confronto)[]
    sezione_piu_influente?: string | null
    tolta?: 'sezione' | 'fonte'
    sezioni?: number
    fonti?: number
    campioni?: number
    globali?: Record<string, Sintesi>
    per_nodo?: Record<string, { grado: Sintesi; betweenness: Sintesi }>
    riferimenti?: string[]
  }
}
export interface NetworkRun extends NetworkRunSummary {
  checks?: NetworkCheck[]
  measures: Record<string, Record<string, number>>
  /** [id, etichetta, menzioni, tipo, menzioni inferite] */
  nodes: [number, string, number, string, number][]
  edges: [number, number, number][]
}
export interface Mention { start: number; end: number; surface: string; entity: number; kind: string; label: string; provenance: string; cert: string }
export interface TextDocument { id: number; xml_id: string; title: string; segments: { id: number; index: number; paragraph: number; text: string; mentions: Mention[] }[] }
export interface Project {
  name: string; author: string; email: string; orcid: string; license: string
  plugins: { tipo: string; nome: string; versione: string; descrizione: string; riferimenti: string[] }[]
}

function csrf(): string {
  return document.cookie.split('; ').find(c => c.startsWith('csrftoken='))?.split('=')[1] ?? ''
}

// Versione dimostrativa: l'interfaccia compilata con VITE_STATIC=1 legge un'istantanea in JSON
// (comando `manage.py esporta_demo`) al posto dell'API, e non permette modifiche.
export const STATIC = import.meta.env.VITE_STATIC === '1'
const cache = new Map<string, Promise<unknown>>()

function load<T>(file: string): Promise<T> {
  if (!cache.has(file)) {
    cache.set(file, fetch(`${import.meta.env.BASE_URL}demo/${file}`).then(r => {
      if (!r.ok) throw new Error(`${r.status} – demo/${file}`)
      return r.json()
    }))
  }
  return cache.get(file) as Promise<T>
}

const asPage = <T>(results: T[]): Page<T> => ({ count: results.length, next: null, previous: null, results })

async function staticGet(path: string, params: Record<string, string | number | undefined>): Promise<unknown> {
  const parts = path.replace(/\/$/, '').split('/')
  const [res, id, sub] = parts
  const filters = Object.entries(params).filter(([, v]) => v !== undefined && v !== '')
  if (res === 'progetto') return load('progetto.json')
  if (res === 'versioni' && sub === 'testo') return load(`testo-${id}.json`)
  if (res === 'reti' && id) return load(`rete-${id}.json`)
  if (res === 'entita' && sub === 'menzioni') {
    const all = await load<Record<string, unknown[]>>('menzioni.json')
    return asPage(all[id] ?? [])
  }
  const list = await load<Record<string, unknown>[]>(`${res}.json`)
  if (id) {
    const item = list.find(x => String(x.id) === id)
    if (!item) throw new Error(`404 – ${path}`)
    return item
  }
  return asPage(list.filter(x => filters.every(([k, v]) =>
    k === 'q' ? String(x.label ?? '').toLowerCase().includes(String(v).toLowerCase()) : String(x[k]) === String(v))))
}

export async function get<T>(path: string, params: Record<string, string | number | undefined> = {}): Promise<T> {
  if (STATIC) return staticGet(path, params) as Promise<T>
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== '') qs.set(k, String(v))
  const url = `/api/${path}${qs.size ? `?${qs}` : ''}`
  const res = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} – ${url}`)
  return res.json() as Promise<T>
}

export async function post<T>(path: string, body: unknown): Promise<T> {
  if (STATIC) throw new Error('Nella versione dimostrativa le modifiche sono disattivate.')
  const res = await fetch(`/api/${path}`, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'X-CSRFToken': csrf() },
    body: JSON.stringify(body),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error((data as { errore?: string; detail?: string }).errore ?? (data as { detail?: string }).detail ?? `${res.status}`)
  return data as T
}

export const DECISIONS = ['accettare', 'tenere entrambi', 'adattare', 'rifiutare', 'rinviare'] as const
