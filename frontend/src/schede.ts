// Schede di persone, luoghi e gruppi: filtri, faccette e pagine sull'elenco (REQ-UI-24), parola chiave nel contesto
// per le menzioni (REQ-UI-25). Il server fa lo stesso in backend/apps/prosopography/schede.py; qui servono alla
// versione dimostrativa, che non ha il server, e all'interfaccia per evidenziare le forme nel testo.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { LOCALE } from './lingua'
import type { Entity } from './api'

export const PER_PAGINA = 50
export type StatoScheda = '' | 'rivista' | 'non-rivista' | 'ricondotta' | 'esclusa' | 'tutte'
export interface FiltriSchede { q?: string; kind?: string; stato?: StatoScheda; identificata?: '' | 'si' | 'no'; menzioni?: '' | 'con' | 'senza'; fonte?: string | number; ordine?: '' | 'menzioni' | 'nome' }
export interface FaccetteSchede {
  tipi: Record<string, number>; stati: Record<'rivista' | 'non-rivista' | 'esclusa' | 'ricondotta', number>
  identificata: { si: number; no: number }; menzioni?: { con: number; senza: number }; fonti: { id: number; titolo: string; n: number }[]
}

/** Identificata: collegata ad almeno un archivio di autorità; le chiavi della fonte non contano. */
export const identificata = (e: Entity) => e.external_ids.some(x => !x.ignored && x.scheme !== 'source')
const escluse = (e: Entity) => e.attrs?.escluso_dalle_reti === true
const forme = (e: Entity) => (Array.isArray(e.attrs?.forme) ? e.attrs.forme as string[] : [])

export function filtraSchede(elenco: Entity[], f: FiltriSchede, salta?: keyof FiltriSchede): Entity[] {
  const q = (f.q ?? '').trim().toLowerCase()
  // una variante sta comunque nella sua scheda principale: «con menzioni» non la toglie dalle ricondotte
  const menzioni = salta === 'menzioni' || (f.menzioni === 'con' && f.stato === 'ricondotta' && salta !== 'stato') ? '' : f.menzioni
  return elenco.filter(e => {
    if (salta !== 'kind' && f.kind && e.kind !== f.kind) return false
    if (q && !e.label.toLowerCase().includes(q) && !forme(e).some(x => x.toLowerCase().includes(q))) return false
    if (salta === 'stato') { if (e.merged_into !== null) return false }      // contando gli stati, le varianti a parte
    else {
      const stato = f.stato ?? ''
      if (stato === 'ricondotta') { if (e.merged_into === null) return false }
      else if (stato !== 'tutte') {
        if (e.merged_into !== null) return false
        if (stato === 'rivista' && e.provisional) return false
        if (stato === 'non-rivista' && !e.provisional) return false
        if (stato === 'esclusa' && !escluse(e)) return false
      }
    }
    if (salta !== 'identificata' && f.identificata && identificata(e) !== (f.identificata === 'si')) return false
    if (menzioni && !!e.mention_count !== (menzioni === 'con')) return false
    if (salta !== 'fonte' && f.fonte && !(e.fonti ?? []).some(x => String(x.id) === String(f.fonte))) return false
    return true
  })
}

export function ordinaSchede(elenco: Entity[], ordine?: string): Entity[] {
  const nome = (a: Entity, b: Entity) => a.label.localeCompare(b.label, LOCALE) || a.id - b.id
  return [...elenco].sort(ordine === 'nome' ? nome : (a, b) => (b.mention_count ?? 0) - (a.mention_count ?? 0) || nome(a, b))
}

/** Conteggi di ogni faccetta con gli altri filtri attivi (Yee et al. 2003). */
export function faccetteSchede(elenco: Entity[], f: FiltriSchede): FaccetteSchede {
  const conta = <K extends string>(xs: Entity[], chiave: (e: Entity) => K | null) => {
    const c = {} as Record<K, number>
    for (const e of xs) { const k = chiave(e); if (k !== null) c[k] = (c[k] ?? 0) + 1 }
    return c
  }
  const perStato = filtraSchede(elenco, { ...f, stato: '' }, 'stato')
  const perIdent = filtraSchede(elenco, f, 'identificata')
  const perMenzioni = filtraSchede(elenco, f, 'menzioni')
  const perFonte = filtraSchede(elenco, f, 'fonte')
  const fonti = new Map<number, { id: number; titolo: string; n: number }>()
  for (const e of perFonte) for (const x of e.fonti ?? []) {
    const v = fonti.get(x.id) ?? { id: x.id, titolo: x.titolo, n: 0 }
    v.n += 1
    fonti.set(x.id, v)
  }
  return {
    tipi: conta(filtraSchede(elenco, f, 'kind'), e => e.kind),
    stati: {
      rivista: perStato.filter(e => !e.provisional).length, 'non-rivista': perStato.filter(e => e.provisional).length,
      esclusa: perStato.filter(escluse).length, ricondotta: filtraSchede(elenco, { ...f, stato: 'ricondotta' }).length,
    },
    identificata: { si: perIdent.filter(identificata).length, no: perIdent.filter(e => !identificata(e)).length },
    menzioni: { con: perMenzioni.filter(e => !!e.mention_count).length, senza: perMenzioni.filter(e => !e.mention_count).length },
    fonti: [...fonti.values()].sort((a, b) => b.n - a.n || a.titolo.localeCompare(b.titolo, LOCALE)),
  }
}

// ------------------------------------------------------------------ ciò che si è già caricato (REQ-UI-38)
// Finché la pagina resta aperta: tornando dall'elenco a una scheda e viceversa si mostra subito quello che c'è, e intanto
// lo si rilegge dal server. Non si conserva niente nel browser.
export interface ElencoVisto { chiave: string; schede: Entity[]; totale: number; pagina: number; altre: boolean; faccette: FaccetteSchede | null }
let visto: ElencoVisto | null = null
let indirizzo: Record<string, string> = {}

export function ricordaElenco(v: ElencoVisto) { visto = v }
export const elencoVisto = (chiave: string) => (visto?.chiave === chiave ? visto : null)
/** Ricerca e filtri dell'ultimo elenco, per tornarci dalla scheda. */
export function ricordaIndirizzo(q: Record<string, string>) { indirizzo = q }
export const ultimoIndirizzo = () => indirizzo
/** La scheda come la dava l'elenco: nome, tipo e segni ci sono già. */
export const schedaVista = (id: string | number) => visto?.schede.find(e => String(e.id) === String(id)) ?? null
export function dimenticaSchede() { visto = null; indirizzo = {} }

/** Una pagina dell'elenco, come la pagina del server (`page` da 1). */
export function paginaSchede(elenco: Entity[], pagina: number, quante = PER_PAGINA) {
  const p = Math.max(1, pagina)
  const results = elenco.slice((p - 1) * quante, p * quante)
  return { count: elenco.length, next: p * quante < elenco.length ? String(p + 1) : null, previous: p > 1 ? String(p - 1) : null, results }
}

/** Parola chiave nel contesto (Luhn 1960): il testo diviso in pezzi, con la forma evidenziata ovunque compaia. */
export function evidenzia(testo: string, forma: string): { t: string; m: boolean }[] {
  const f = forma.trim()
  if (!f) return [{ t: testo, m: false }]
  const basso = testo.toLowerCase(), cerca = f.toLowerCase()
  const out: { t: string; m: boolean }[] = []
  let da = 0
  for (let i = basso.indexOf(cerca); i >= 0; i = basso.indexOf(cerca, i + cerca.length)) {
    if (i > da) out.push({ t: testo.slice(da, i), m: false })
    out.push({ t: testo.slice(i, i + f.length), m: true })
    da = i + f.length
  }
  if (da < testo.length) out.push({ t: testo.slice(da), m: false })
  return out.length ? out : [{ t: testo, m: false }]
}

/** Intervallo di anni leggibile. */
export const anniDi = (a: { da: number | null; a: number | null } | null | undefined) =>
  !a || a.da === null ? '' : a.da === a.a ? String(a.da) : `${a.da}–${a.a}`

/** Iniziale per l'avatar, saltando articoli e titoli comuni all'inizio del nome. */
export function iniziale(nome: string): string {
  const parole = nome.trim().split(/\s+/).filter(p => !/^(il|lo|la|i|gli|le|san|santa|santo|beato|frate|frater|dominus|magister)$/i.test(p))
  return ((parole[0] ?? nome).match(/\p{L}/u)?.[0] ?? '?').toUpperCase()
}
