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
  id: number; version: number; code: string; level: number; rule: string; severity: string
  target: string; message: string; evidence: Record<string, unknown>
  decision: string; decision_status: string; decided_by: number | null; decided_at: string | null; reason: string
}
export interface NetworkSpec {
  id?: number; name: string; method: string; unit: string; kinds: string[]
  layers: string[]; filters: Record<string, unknown>; include_inferred: boolean; profile: number | null
}
export interface NetworkRunSummary { id: number; spec: number; versions: number[]; created_at: string; stats: Record<string, number>; sha256: string }
export interface NetworkRun extends NetworkRunSummary {
  params: Record<string, unknown>
  measures: Record<string, Record<string, number>>
  nodes: [number, string, number][]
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

export async function get<T>(path: string, params: Record<string, string | number | undefined> = {}): Promise<T> {
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== '') qs.set(k, String(v))
  const url = `/api/${path}${qs.size ? `?${qs}` : ''}`
  const res = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} – ${url}`)
  return res.json() as Promise<T>
}

export async function post<T>(path: string, body: unknown): Promise<T> {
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
