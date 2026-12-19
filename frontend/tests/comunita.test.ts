// Comunità per livello confrontate, in parole (REQ-ANA-16).
import { describe, expect, it } from 'vitest'
import type { ConfrontoComunita, GruppoDiviso } from '../src/api'
import { divisiNotevoli, letturaConfronto, letturaDiviso } from '../src/comunita'

const ET = { parentela: 'parentela e matrimonio', politico: 'politico-istituzionale' }
const conf = (x: Partial<ConfrontoComunita>): ConfrontoComunita =>
  ({ a: 'parentela', b: 'politico', comuni: 40, nmi: 0.8, ari: 0.6, pochi: false, divisi: [], ...x })
const diviso = (x: Partial<GruppoDiviso>): GruppoDiviso => ({
  livello: 'parentela', altro: 'politico', gruppo: 0, capo: { id: 1, nome: 'Galvano Lancia', grado: 5 },
  dimensione: 12, comuni: 9, gruppi_nell_altro: 3, nel_maggiore: 5, ...x })

describe('Comunità per livello in parole', () => {
  it('REQ-ANA-16 quanto somigliano i gruppi di due livelli, con le soglie e i numeri', () => {
    expect(letturaConfronto(conf({}), ET)).toBe('«parentela e matrimonio» e «politico-istituzionale»: sulle 40 schede presenti in '
      + 'entrambi i gruppi coincidono in gran parte (informazione mutua normalizzata 0.80; Rand corretto 0.60).')
    expect(letturaConfronto(conf({ nmi: 0.45, ari: null }), ET)).toContain('si sovrappongono in parte (informazione mutua normalizzata 0.45).')
    expect(letturaConfronto(conf({ nmi: 0.1 }), ET)).toContain('dicono cose diverse')
    // informazione mutua alta per i molti gruppi piccoli, ma Rand corretto vicino a 0: vale il più prudente
    expect(letturaConfronto(conf({ nmi: 0.75, ari: 0.01 }), ET)).toContain('dicono cose diverse')
    expect(letturaConfronto(conf({ nmi: 0.75, ari: 0.3 }), ET)).toContain('si sovrappongono in parte')
    expect(letturaConfronto(conf({ pochi: true, comuni: 6 }), ET)).toContain('solo 6 schede in entrambi, troppo poche')
    expect(letturaConfronto(conf({ nmi: null, comuni: 0 }), ET)).toContain('nessuna scheda in comune')
    expect(letturaConfronto(conf({ nmi: null, comuni: 5, a: 'militare' }), ET)).toBe('«militare» e «politico-istituzionale»: sulle 5 '
      + 'schede in comune entrambi i livelli formano un gruppo solo.')
  })

  it('REQ-ANA-16 un gruppo seguito nell\'altro livello; le divisioni più marcate prima, solo nei confronti leggibili', () => {
    expect(letturaDiviso(diviso({}), ET)).toBe('Il gruppo di Galvano Lancia in «parentela e matrimonio» (12 schede, 9 anche in '
      + '«politico-istituzionale») si divide in 3 gruppi di «politico-istituzionale»; il più numeroso ne raccoglie 5.')
    expect(letturaDiviso(diviso({ gruppi_nell_altro: 1, nel_maggiore: 9 }), ET)).toContain('sta tutto in un gruppo di «politico-istituzionale».')
    const a = diviso({ gruppo: 0, gruppi_nell_altro: 2, comuni: 9 }), b = diviso({ gruppo: 1, gruppi_nell_altro: 4, comuni: 3 })
    const c = diviso({ gruppo: 2, gruppi_nell_altro: 2, comuni: 20 }), nascosto = diviso({ gruppo: 3, gruppi_nell_altro: 9 })
    const scelti = divisiNotevoli({ livelli: [], confronti: [conf({ divisi: [a, b, c] }), conf({ pochi: true, divisi: [nascosto] })] }, 2)
    expect(scelti).toEqual([b, c])
  })
})
