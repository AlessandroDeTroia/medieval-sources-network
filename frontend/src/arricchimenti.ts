// Il registro degli arricchimenti in parole (REQ-UI-45): conteggi, parametri e moduli raccolti per gruppo.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import type { Arricchimento, ModuloArricchimento } from './api'

export interface Conteggio { nome: string; valore: string; zero: boolean }

/** I conteggi del modulo, uno per voce, anche quelli annidati: «presenze: luogo non collegato» 1. */
export function conteggi(esito: Record<string, unknown> | null | undefined, prefisso = ''): Conteggio[] {
  return Object.entries(esito ?? {}).flatMap(([k, v]) => {
    const nome = `${prefisso}${k.replace(/_/g, ' ')}`
    if (v && typeof v === 'object') return conteggi(v as Record<string, unknown>, `${nome}: `)
    const valore = typeof v === 'number' ? v.toLocaleString('it-IT') : v === true ? 'sì' : v === false ? 'no' : String(v ?? '—')
    return [{ nome, valore, zero: v === 0 || v == null || v === '' }]
  })
}

/** Quelli da leggere per primi: ciò che il modulo ha aggiunto o proposto, poi gli altri; mai gli zeri. */
const NOVITA = /propost|inferit|nuov|aggiunt/
export function inEvidenza(tutti: Conteggio[], quanti = 3): Conteggio[] {
  const peso = (c: Conteggio) => (NOVITA.test(c.nome) && !/\bgi[aà]\b|rifatte/.test(c.nome) ? 0 : 1)
  return tutti.filter(c => !c.zero).sort((a, b) => peso(a) - peso(b)).slice(0, quanti)
}

/** Le scelte fatte all'avvio, con le etichette del modulo e il titolo della fonte al posto del numero. */
export function parametri(a: Pick<Arricchimento, 'parametri' | 'nome_file'>, m: ModuloArricchimento | undefined, fonti: { id: number; title: string }[]): string[] {
  const voci = Object.entries(a.parametri ?? {}).filter(([, v]) => v !== null && v !== '').map(([k, v]) => {
    const p = m?.parametri.find(x => x.nome === k)
    if (p?.tipo === 'fonte') return fonti.find(f => f.id === Number(v))?.title ?? `fonte ${v}`
    return `${p?.etichetta ?? k}${typeof v === 'boolean' ? ':' : ''} ${v === true ? 'sì' : v === false ? 'no' : v}`
  })
  return [...voci, ...(a.nome_file ? [a.nome_file] : [])]
}

/** I moduli per gruppo, nell'ordine in cui arrivano dal server. */
export function perGruppo(moduli: ModuloArricchimento[]): { nome: string; moduli: ModuloArricchimento[] }[] {
  const g = new Map<string, ModuloArricchimento[]>()
  for (const m of moduli) g.set(m.gruppo || 'Altri moduli', [...(g.get(m.gruppo || 'Altri moduli') ?? []), m])
  return [...g].map(([nome, voci]) => ({ nome, moduli: voci }))
}
