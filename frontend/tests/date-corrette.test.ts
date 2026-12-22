// Leggere le date scritte a mano e spostare il tratto di una data (REQ-UI-41).
import { describe, expect, it } from 'vitest'
import { allargaAParole, leggiData, spostaConfine } from '../src/date-corrette'

describe('Date corrette a mano (REQ-UI-41)', () => {
  it('REQ-UI-41 anno, mese e giorno, all\'italiana o come le scrive il portale', () => {
    expect(leggiData('1258')).toEqual({ dal: '1258-01-01', al: '1258-12-31' })
    expect(leggiData(' 8/1258 ')).toEqual({ dal: '1258-08-01', al: '1258-08-31' })
    expect(leggiData('1260-02')).toEqual({ dal: '1260-02-01', al: '1260-02-29' })
    for (const s of ['10/8/1258', '10.8.1258', '1258-08-10']) expect(leggiData(s)).toEqual({ dal: '1258-08-10', al: '1258-08-10' })
    expect(leggiData('950')).toEqual({ dal: '0950-01-01', al: '0950-12-31' })
    for (const s of ['', 'agosto', '13/1258', '31/4/1258', '1258-00', '1258-08-00', '0/8/1258', '58']) expect(leggiData(s)).toBeNull()
  })

  it('REQ-UI-41 il confine si sposta di una parola e si ferma ai bordi; la selezione prende parole intere', () => {
    const t = 'Actum anno Domini M°CC°, die X.'
    expect(spostaConfine(t, 6, 'inizio', -1)).toBe(0)
    expect(spostaConfine(t, 0, 'inizio', -1)).toBe(0)
    expect(spostaConfine(t, 17, 'fine', 1)).toBe(24)
    expect(spostaConfine(t, t.length, 'fine', 1)).toBe(t.length)
    const [a, b] = allargaAParole(t, 8, 20)!
    expect(t.slice(a, b)).toBe('anno Domini M°CC°')
    expect(allargaAParole(t, 5, 6)).toBeNull()
  })
})
