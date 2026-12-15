// Periodo coperto e redazione della fonte con l'origine delle date (REQ-ARR-30).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import { datazione } from '../src/fonti'
import { azzeraSessione } from '../src/sessione'
import FontiView from '../src/views/FontiView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

beforeEach(() => { azzeraSessione() })

describe('Datazione della fonte', () => {
  it('REQ-ARR-30 periodo e redazione con l\'origine, in parole brevi', () => {
    const n = [null, null] as [null, null]
    expect(datazione({ copertura: n, redazione: n })).toEqual({ testo: '', nota: '' })
    expect(datazione({ copertura: ['1258-01-01', '1266-12-31'], redazione: n, datazione: { copertura: 'tei', redazione: '', nota: 'N' } }))
      .toEqual({ testo: "1258–1266 (dall'intestazione TEI)", nota: 'N' })
    expect(datazione({ copertura: ['1258-01-01', '1266-12-31'], redazione: ['1285-01-01', '1285-12-31'],
      datazione: { copertura: 'tei', redazione: 'tei', nota: '' } }).testo).toBe("1258–1266 (dall'intestazione TEI), redatta 1285")
    expect(datazione({ copertura: ['1266-01-01', '1270-12-31'], redazione: ['1285-01-01', '1285-12-31'],
      datazione: { copertura: 'documenti', redazione: 'manuale', nota: '' } }).testo)
      .toBe('1266–1270 (dalle date dei documenti), redatta 1285 (scritto a mano)')
    expect(datazione({ copertura: ['1210-01-01', '1258-12-31'], redazione: n }).testo).toBe('1210–1258')
  })

  it('REQ-ARR-30 nell\'elenco delle fonti, con la nota nel suggerimento', async () => {
    const p = structuredClone(d.panoramica)
    p.fonti[0] = { ...p.fonti[0], copertura: ['1250-12-13', '1265-12-31'],
      datazione: { copertura: 'testo', redazione: '', nota: 'Periodo coperto (date marcate nel testo): 10 date' } }
    simulaApi(api as never, { 'fonti/panoramica/': p, 'gruppi/proposte/': [] })
    const { wrapper } = await monta(FontiView)
    const periodo = wrapper.find('.periodo')
    expect(periodo.text()).toBe('1250–1265 (dalle date nel testo)')
    expect(periodo.attributes('title')).toBe('Periodo coperto (date marcate nel testo): 10 date')
    wrapper.unmount()
  })
})
