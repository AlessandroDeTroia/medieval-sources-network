// Rete tra luoghi sulla mappa di Esplora (REQ-ANA-04).
import { describe, expect, it } from 'vitest'
import type { LegameLuogo } from '../src/api'
import type { LegamePL } from '../src/esplora'
import {
  LEGAMI_MASSIMI, legamiDaDisegnare, legamiTraLuoghi, luoghiDellePersone, personeInComune, sogliaAutomatica, trattoLegame, type LegameLL,
} from '../src/rete-luoghi'

// persone 1, 2, 3; luoghi 10, 11, 12; il luogo 13 non è sulla mappa
const pl: LegamePL[] = [[1, 10, 5], [1, 11, 1], [1, 12, 1], [2, 11, 2], [2, 10, 1], [3, 13, 1], [3, 12, 1]]
const tipizzati: LegameLuogo[] = [[3, 10, 'ufficio-in', 2, 1, ['f1']], [1, 10, 'signore-di', 1, 1, ['f2']]]
const luoghi = new Set([10, 11, 12])
const tutti = new Set(['copresenza', 'ufficio-in', 'signore-di'])

describe('Rete tra luoghi', () => {
  it('REQ-ANA-04 il legame conta le persone in comune, ciascuna una volta, con i soli tipi accesi e i luoghi sulla mappa', () => {
    expect(legamiTraLuoghi(luoghiDellePersone(pl, tipizzati, tutti, luoghi))).toEqual([[10, 11, 2], [10, 12, 2], [11, 12, 1]])
    // senza gli uffici la persona 3 non è più legata al luogo 10
    expect(legamiTraLuoghi(luoghiDellePersone(pl, tipizzati, new Set(['copresenza']), luoghi))).toEqual([[10, 11, 2], [10, 12, 1], [11, 12, 1]])
    expect(legamiTraLuoghi(luoghiDellePersone(pl, tipizzati, new Set(['ufficio-in']), luoghi))).toEqual([])
  })
  it('REQ-ANA-04 chi unisce due luoghi, da chi è legato a meno luoghi', () => {
    expect(personeInComune(luoghiDellePersone(pl, tipizzati, tutti, luoghi), 10, 11)).toEqual([{ id: 2, luoghi: 2 }, { id: 1, luoghi: 3 }])
  })
  it('REQ-ANA-04 soglia automatica: almeno due persone, e tanto alta da lasciare la mappa leggibile', () => {
    const molti = (pesi: number[]): LegameLL[] => pesi.map((n, i) => [i, 1000 + i, n])
    expect(sogliaAutomatica([])).toBe(1)
    expect(sogliaAutomatica(molti([1, 1]))).toBe(1)                    // nessuna coppia con due persone: si mostra ciò che c'è
    expect(sogliaAutomatica(molti([3, 2, 1]))).toBe(2)
    expect(sogliaAutomatica(molti([9, 5, 5, 4, 4, 2]), 3)).toBe(5)
    expect(sogliaAutomatica(molti([9, 5, 5, 5]), 2)).toBe(6)           // i pari merito stanno dentro o fuori tutti insieme
    expect(sogliaAutomatica(molti([4, 4, 4]), 2)).toBe(4)              // tutti uguali: meglio qualcuno in più che nessuno
  })
  it('REQ-ANA-04 da disegnare: soglia scelta, intorno a un luogo, tra i luoghi di una persona, mai oltre il massimo', () => {
    const l: LegameLL[] = [[10, 11, 5], [10, 12, 2], [11, 12, 1]]
    expect(legamiDaDisegnare(l, null, null, null)).toEqual({ legami: l.slice(0, 2), soglia: 2, totale: 3, tagliati: 0 })
    expect(legamiDaDisegnare(l, 5, null, null).legami).toEqual([[10, 11, 5]])
    expect(legamiDaDisegnare(l, null, 12, null)).toMatchObject({ legami: [[10, 12, 2], [11, 12, 1]], soglia: 1, totale: 2 })
    expect(legamiDaDisegnare(l, null, null, new Set([11, 12])).legami).toEqual([[11, 12, 1]])
    const enorme = Array.from({ length: LEGAMI_MASSIMI + 7 }, (_, i) => [i, 9999, 1] as LegameLL)
    const r = legamiDaDisegnare(enorme, 1, null, null)
    expect([r.legami.length, r.tagliati]).toEqual([LEGAMI_MASSIMI, 7])
  })
  it('REQ-ANA-04 linee leggere, più forti con più persone, più tenui se sono tante', () => {
    const forte = trattoLegame(39, 39, 10, 90), debole = trattoLegame(10, 39, 10, 90)
    expect(forte.weight).toBeGreaterThan(debole.weight)
    expect(forte.opacity).toBeGreaterThan(debole.opacity)
    expect(forte.opacity).toBeLessThan(.3)                           // in trasparenza: richiesta del 23 dicembre 2026
    expect(trattoLegame(39, 39, 1, 1500).opacity).toBeLessThan(forte.opacity)
    expect(trattoLegame(3, 3, 3, 1).weight).toBeGreaterThan(0)
  })
})
