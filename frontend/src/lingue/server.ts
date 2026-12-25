// Le parole che il server scrive nelle risposte lette da Esplora: nomi dei livelli e dei tipi di relazione, motivi,
// avvertenze. Il server risponde sempre in italiano; nelle altre lingue si traducono qui, per campo, e ciò che non si
// conosce (titoli delle edizioni, nomi, passi) resta com'è (REQ-UI-57, docs/lingue.md).
// Un test del backend controlla che l'elenco segua il codice del server.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { LOCALE, tr } from '../lingua'
import testi from './server.json'

const CAMPI = new Set(['etichetta', 'significato', 'motivo', 'avvertenze', 'regole', 'lettura', 'azione'])
const protetto = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
/** I testi con numeri o elenchi: «{n} legami dedotti…» diventa un'espressione che riconosce la frase già composta. */
const FORME = testi.filter(t => t.includes('{')).map(t => {
  const nomi = [...t.matchAll(/\{(\w+)\}/g)].map(m => m[1])
  return { t, nomi, cerca: new RegExp(`^${t.split(/\{\w+\}/).map(protetto).join('(.+?)')}$`) }
})
/** I numeri arrivano all'italiana (1.234); gli elenchi di livelli si traducono nome per nome. */
function valore(v: string): string {
  if (/^\d{1,3}(\.\d{3})+$/.test(v)) return Number(v.replace(/\./g, '')).toLocaleString(LOCALE)
  return v.replace(/«([^»]*)»/g, (_, nome: string) => tr('«{0}»', { 0: tr(nome) }))
}
export function traduciTesto(s: string): string {
  const intero = tr(s)
  if (intero !== s) return intero
  for (const f of FORME) {
    const m = s.match(f.cerca)
    if (m) return tr(f.t, Object.fromEntries(f.nomi.map((k, i) => [k, valore(m[i + 1])])))
  }
  return s
}
function traduci(v: unknown): unknown {
  if (typeof v === 'string') return traduciTesto(v)
  if (Array.isArray(v)) return v.map(traduci)
  if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, traduci(x)]))
  return v
}
/** Traduce solo i campi che portano parole del portale. */
export function traduciRisposta(v: unknown): unknown {
  if (Array.isArray(v)) return v.map(traduciRisposta)
  if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, CAMPI.has(k) ? traduci(x) : k === 'tipi_fonte' ? tipiFonte(x) : traduciRisposta(x)]))
  return v
}
const tipiFonte = (v: unknown) => Array.isArray(v) ? v.map(t => ({ ...t, nome: traduciTesto(String(t.nome)) })) : v
