// Azioni delle cronache: testo con segno e tentativo, colori dei livelli, traduzione (REQ-ARR-22).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { afterEach, describe, expect, it } from 'vitest'
import { testoAzione } from '../src/api'
import { usaVocabolario } from '../src/lingua'
import en from '../src/lingue/en.json'
import { traduciRisposta } from '../src/lingue/server'
import { coloriDeiLivelli } from '../src/rete'

afterEach(() => usaVocabolario({}, 'it'))

describe('Azioni delle cronache', () => {
  it('REQ-ARR-22 dice che cosa, il tentativo e il segno; il segno zero non si nomina', () => {
    expect(testoAzione({ valore: 'cattura', segno: -1, tentativo: false })).toBe('cattura, ostilità')
    expect(testoAzione({ valore: 'cattura', segno: -1, tentativo: true })).toBe('cattura (tentativo), ostilità')
    expect(testoAzione({ valore: 'consiglio', segno: 0, tentativo: false })).toBe('consiglio')
    expect(testoAzione({ valore: '', segno: 1, tentativo: false })).toBe('aiuto o accordo')       // tipo corretto a mano
  })

  it('REQ-ARR-22 REQ-UI-57 l\'azione arriva dal server in italiano e si traduce', () => {
    usaVocabolario(en, 'en')
    const { azione } = traduciRisposta({ azione: { valore: 'ambasceria', segno: 1, tentativo: true } }) as { azione: Parameters<typeof testoAzione>[0] }
    expect(testoAzione(azione)).toBe('embassy (attempt), help or agreement')
  })

  it('REQ-ARR-22 undici livelli con otto colori non ne hanno due uguali, e i primi restano quelli di prima', () => {
    const tavolozza = ['#b0391d', '#23448c', '#2d6a3a', '#9a6a00', '#6a3f8f', '#1f7a72', '#8a2f5c', '#5b636b']
    const c = coloriDeiLivelli(Array.from({ length: 11 }, (_, i) => `l${i}`), tavolozza, '#1c2127')
    expect(new Set(Object.values(c)).size).toBe(11)
    expect([c.l0, c.l6, c.l7]).toEqual([tavolozza[1], tavolozza[7], tavolozza[0]])
  })
})
