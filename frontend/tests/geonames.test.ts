// Luoghi proposti da GeoNames (REQ-ARR-16): riquadro nella scheda del luogo e voce nella casella delle proposte.
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import DatiWikidata from '../src/components/DatiWikidata.vue'
import VoceProposta from '../src/components/VoceProposta.vue'
import { titoloVoce } from '../src/proposte'
import { azzeraSessione } from '../src/sessione'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const TROIA = { id: 7, label: 'Troia', kind: 'place' }
const DATO: api.DatoEsterno = {
  id: 21, entita: 7, entita_scheda: TROIA, archivio: 'geonames', elemento: '3165071', revisione: null,
  letto_il: '2026-12-23T10:00:00Z', proprieta: 'geonameId', tipo: 'luogo', rapporto: 'luogo di GeoNames', oggetto_qid: '',
  oggetto: null, oggetto_scheda: null, etichetta: 'Troia (Provincia di Foggia, Italia)', anno_da: null, anno_a: null,
  tempo: { lat: 41.36, lon: 15.31, codice: 'PPLA3', nome_cercato: 'Troia', certezza: 'medium', distanza_km: 17.2,
    contesto: 'passo', luoghi_vicini: 2, vicini: ['Foggia', 'Lucera'], altri: [{ id: '99', etichetta: 'Troia (Molise)' }] },
  rango: '', riferimenti: 0, stato: 'proposta', motivazione: '', decisa_da: null, decisa_il: null,
}

beforeEach(() => {
  get.mockReset(); post.mockReset(); azzeraSessione()
  get.mockImplementation(async (path: string) => path === 'sessione/'
    ? { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false } : [DATO])
})

describe('Luoghi da GeoNames', () => {
  it('REQ-ARR-16 la scheda mostra il luogo proposto con le prove, e un amministratore lo accetta', async () => {
    post.mockResolvedValue({})
    const { wrapper } = await monta(DatiWikidata, { entita: 7 })
    const t = wrapper.text()
    expect(t).toContain('Da GeoNames')
    expect(t).toContain('Proposte per la base comune: 1 luogo (decidi qui sotto)')
    expect(t).toContain('17,2 km dal centro dei luoghi citati')
    expect(t).toContain('Foggia, Lucera')
    expect(wrapper.find('a[href="https://www.geonames.org/3165071"]').text()).toBe('Troia (Provincia di Foggia, Italia)')
    expect(wrapper.find('a[href="https://www.geonames.org/99"]').text()).toBe('Troia (Molise)')
    expect(wrapper.find('a[href="https://creativecommons.org/licenses/by/4.0/"]').exists()).toBe(true)
    await wrapper.find('.decidi input').setValue('sede vescovile')
    await wrapper.findAll('button').find(b => b.text() === 'Accetta')!.trigger('click')
    expect(post).toHaveBeenCalledWith('dati-esterni/21/decidi/', { esito: 'accettato', motivazione: 'sede vescovile' })
  })

  it('REQ-ARR-16 REQ-UI-36 nella casella delle proposte si vedono le stesse prove', async () => {
    const voce = { voce: 'wikidata:21', id: 21, tipo: 'wikidata', stato: 'attesa', stato_proprio: 'proposta', autore: 'GeoNames',
      quando: DATO.letto_il, fonte: null, contesto: null, schede: [TROIA], avvisi: [], nota: '', motivazione: '',
      decisa_da: null, decisa_il: null, dettaglio: DATO } as unknown as api.VoceCoda
    expect(titoloVoce(voce)).toBe('Troia: luogo di GeoNames Troia (Provincia di Foggia, Italia)')
    const { wrapper } = await monta(VoceProposta, { voce, amministratore: true })
    expect(wrapper.find('.fatti').text()).toContain('Nome cercato')
    expect(wrapper.find('.fatti').text()).toContain('Certezzamedia')
    expect(wrapper.find('.fatti').text()).not.toContain('riferimenti')
    expect(wrapper.text()).toContain('identificativo e coordinate')
  })
})
