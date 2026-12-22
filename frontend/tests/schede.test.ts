// Filtri, faccette, ordine e pagine delle schede nella versione dimostrativa; parola chiave nel contesto (REQ-UI-24, REQ-UI-25).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { describe, expect, it } from 'vitest'
import type { Entity } from '../src/api'
import { anniDi, evidenzia, faccetteSchede, filtraSchede, identificata, iniziale, ordinaSchede, paginaSchede } from '../src/schede'
import * as d from './dati'

const e = (id: number, label: string, extra: Partial<Entity> = {}): Entity => ({
  ...d.manfredi, id, label, attrs: {}, provisional: true, merged_into: null, external_ids: [], mention_count: 1, fonti: [{ id: 1, titolo: 'A', n: 1 }], ...extra,
})
const ELENCO: Entity[] = [
  e(1, 'Manfredi di Svevia', { mention_count: 40, provisional: false, attrs: { forme: ['Maynfredus'] },
    external_ids: [{ scheme: 'wikidata', value: 'Q1', cert: 'high', ignored: false }], fonti: [{ id: 1, titolo: 'A', n: 30 }, { id: 2, titolo: 'B', n: 10 }] }),
  e(2, 'Galvano Lancia', { mention_count: 9, attrs: { escluso_dalle_reti: true } }),
  e(3, 'Lucera', { kind: 'place', mention_count: 9, external_ids: [{ scheme: 'source', value: 'x', cert: 'high', ignored: false }], fonti: [{ id: 2, titolo: 'B', n: 9 }] }),
  e(4, 'Manfredus princeps', { merged_into: 1 }),
  e(5, 'Ugo', { external_ids: [{ scheme: 'viaf', value: '9', cert: 'high', ignored: true }], fonti: null }),
]
const ids = (xs: Entity[]) => xs.map(x => x.id)

describe('REQ-UI-24 schede nella versione dimostrativa', () => {
  it('REQ-UI-24 filtri: nome e forme, tipo, stato, identificazione, fonte', () => {
    expect(ids(filtraSchede(ELENCO, {}))).toEqual([1, 2, 3, 5])                       // le ricondotte no
    expect(ids(filtraSchede(ELENCO, { q: 'MAYNFR' }))).toEqual([1])
    expect(ids(filtraSchede(ELENCO, { kind: 'place' }))).toEqual([3])
    expect(ids(filtraSchede(ELENCO, { stato: 'rivista' }))).toEqual([1])
    expect(ids(filtraSchede(ELENCO, { stato: 'non-rivista' }))).toEqual([2, 3, 5])
    expect(ids(filtraSchede(ELENCO, { stato: 'esclusa' }))).toEqual([2])
    expect(ids(filtraSchede(ELENCO, { stato: 'ricondotta' }))).toEqual([4])
    expect(ids(filtraSchede(ELENCO, { stato: 'tutte' }))).toEqual([1, 2, 3, 4, 5])
    expect(ids(filtraSchede(ELENCO, { identificata: 'si' }))).toEqual([1])              // chiave della fonte e id ignorati non contano
    expect(ids(filtraSchede(ELENCO, { identificata: 'no' }))).toEqual([2, 3, 5])
    expect(ids(filtraSchede(ELENCO, { fonte: '2' }))).toEqual([1, 3])
    expect(identificata(ELENCO[2])).toBe(false)
  })

  it('REQ-UI-24 ordine, faccette con gli altri filtri, pagine', () => {
    expect(ids(ordinaSchede(filtraSchede(ELENCO, {})))).toEqual([1, 2, 3, 5])           // a pari menzioni, per nome
    expect(ids(ordinaSchede(filtraSchede(ELENCO, {}), 'nome'))).toEqual([2, 3, 1, 5])
    const f = faccetteSchede(ELENCO, { kind: 'person' })
    expect(f.tipi).toEqual({ person: 3, place: 1 })
    expect(f.stati).toEqual({ rivista: 1, 'non-rivista': 2, esclusa: 1, ricondotta: 1 })
    expect(f.identificata).toEqual({ si: 1, no: 2 })
    expect(f.fonti).toEqual([{ id: 1, titolo: 'A', n: 2 }, { id: 2, titolo: 'B', n: 1 }])
    expect(f.menzioni).toEqual({ con: 3, senza: 0 })
    const p = paginaSchede(ELENCO, 2, 2)
    expect(ids(p.results)).toEqual([3, 4])
    expect(p).toMatchObject({ count: 5, next: '3', previous: '1' })
    expect(paginaSchede(ELENCO, 0, 10)).toMatchObject({ next: null, previous: null })
  })
})

describe('REQ-UI-38 schede senza menzioni nella versione dimostrativa', () => {
  const muta = e(6, 'Solo nell\'indice', { mention_count: 0, fonti: [] })
  const varianteMuta = e(7, 'Variante muta', { mention_count: 0, merged_into: 1 })
  const tutte = [...ELENCO, muta, varianteMuta]
  it('REQ-UI-38 si separano con il filtro e si contano; le varianti restano tra le ricondotte', () => {
    expect(ids(filtraSchede(tutte, { menzioni: 'con' }))).toEqual([1, 2, 3, 5])
    expect(ids(filtraSchede(tutte, { menzioni: 'senza' }))).toEqual([6])
    expect(ids(filtraSchede(tutte, { menzioni: 'con', stato: 'ricondotta' }))).toEqual([4, 7])
    const f = faccetteSchede(tutte, { menzioni: 'con' })
    expect(f.menzioni).toEqual({ con: 4, senza: 1 })
    expect(f.tipi).toEqual({ person: 3, place: 1 })
  })
})

describe('REQ-UI-25 parola chiave nel contesto', () => {
  it('REQ-UI-25 evidenzia ogni comparsa della forma, senza badare alle maiuscole', () => {
    expect(evidenzia('Manfredus venit; manfredus rex', 'Manfredus')).toEqual([
      { t: 'Manfredus', m: true }, { t: ' venit; ', m: false }, { t: 'manfredus', m: true }, { t: ' rex', m: false }])
    expect(evidenzia('nulla qui', 'Corradinus')).toEqual([{ t: 'nulla qui', m: false }])
    expect(evidenzia('testo', '  ')).toEqual([{ t: 'testo', m: false }])
    expect(evidenzia('', 'x')).toEqual([{ t: '', m: false }])
  })

  it('REQ-UI-25 anni e iniziale', () => {
    expect(anniDi({ da: 1258, a: 1266 })).toBe('1258–1266')
    expect(anniDi({ da: 1258, a: 1258 })).toBe('1258')
    expect(anniDi(null)).toBe('')
    expect(anniDi({ da: null, a: null })).toBe('')
    expect(iniziale('Manfredi di Svevia')).toBe('M')
    expect(iniziale('frater Iohannes')).toBe('I')
    expect(iniziale('«Ugo»')).toBe('U')
    expect(iniziale('123')).toBe('?')
  })
})
