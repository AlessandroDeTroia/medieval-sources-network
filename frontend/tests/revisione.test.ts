// Revisione di un'edizione alla volta (REQ-VAL-G4).
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import type { EdizioneRevisione } from '../src/api'
import { azzeraSessione, sessione } from '../src/sessione'
import RevisioneView from '../src/views/RevisioneView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

function ed(over: Partial<EdizioneRevisione>): EdizioneRevisione {
  return { id: 3, fonte: 'Registri angioini IV', slug: 'mm-ra04', portale: 'Mezzogiorno medievale', versione: 'conversione 2026-11-29',
    importata: '2026-12-02T10:00:00Z', esito: 'in quarantena', esito_proposto: 'in quarantena', motivazione: '',
    esito_deciso_da: null, esito_deciso_il: null,
    anomalie: { aperte: 172, alta: 0, media: 21, bassa: 151, da_rivedere: 170, alta_da_rivedere: 0, media_da_rivedere: 20, riviste: 2, non_piu_rilevate: 4 },
    documenti: 1261, ultimo_controllo: '2026-12-06T08:00:00Z', rielaborata_il: '2026-12-06', ...over }
}
const EDIZIONI = [ed({}), ed({ id: 4, fonte: 'Pseudo-Iamsilla, Historia', slug: 'pseudo-iamsilla', portale: 'Textor', versione: 'stato del 2026-12-02',
  esito: 'accettato', esito_proposto: 'accettato con riserva', esito_deciso_da: 'admin', esito_deciso_il: '2026-12-06T09:00:00Z',
  motivazione: 'revisione completata', rielaborata_il: null,
  anomalie: { aperte: 68, alta: 0, media: 3, bassa: 65, da_rivedere: 0, alta_da_rivedere: 0, media_da_rivedere: 0, riviste: 68, non_piu_rilevate: 0 } })]

function api_(edizioni = EDIZIONI) {
  simulaApi(api as never, { 'versioni/revisione/': edizioni, 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
}
const bottone = (w: { findAll: (s: string) => { text: () => string; trigger: (e: string) => Promise<void> }[] }, testo: string) =>
  w.findAll('button').find(b => b.text() === testo)!

beforeEach(() => { get.mockReset(); post.mockReset(); azzeraSessione() })

describe('Revisione per edizione', () => {
  it('REQ-VAL-G4 elenca le edizioni con esito e anomalie da rivedere; sceglie un\'edizione', async () => {
    api_()
    const { wrapper, router } = await monta(RevisioneView, {}, '/revisione')
    const righe = wrapper.findAll('table.edizioni tbody tr')
    expect(righe).toHaveLength(2)
    expect(righe[0].text()).toContain('Registri angioini IV')
    expect(righe[0].text()).toContain('170')
    expect(righe[1].text()).toContain('deciso da admin')
    await righe[0].find('button').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.versione).toBe('3')
    expect(get).toHaveBeenLastCalledWith('anomalie/', expect.objectContaining({ version: 3, ambito: '' }))
    expect(wrapper.find('.edizione h2').text()).toContain('Registri angioini IV')
    expect(wrapper.text()).toContain('1261 documenti')
    expect(wrapper.text()).toContain('rielaborata il 2026-12-06')
    expect(wrapper.text()).toContain('Accedere')                                     // senza accesso
    await wrapper.find('table.edizioni tbody tr').find('button').trigger('click')       // «Tutte»
    await flushPromises()
    expect(router.currentRoute.value.query.versione).toBeUndefined()
    expect(wrapper.find('.edizione').exists()).toBe(false)
  })

  it('REQ-VAL-G4 ricontrolla l\'edizione e decide in blocco con i filtri', async () => {
    api_()
    sessione.value = { autenticato: true, utente: 'studioso', amministratore: false, accesso_riservato: false }
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=3')
    expect(wrapper.text()).toContain('L\'esito dell\'edizione lo decide un amministratore')
    post.mockResolvedValueOnce({ controllo: 9, stats: { nuove: 1, ancora_presenti: 171, non_piu_rilevate: 0 } })
    await bottone(wrapper as never, 'Ricontrolla questa edizione').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('versioni/3/ricontrolla/', {})
    expect(wrapper.find('[role=status]').text()).toContain('1 nuove, 171 ancora presenti')

    const filtro = wrapper.findAll('form').find(f => f.text().includes('Filtra'))!
    await filtro.find('select').setValue('bassa')                                     // filtro gravità della coda
    const blocco = wrapper.findAll('.azioni form')[0]
    expect(blocco.text()).toContain('gravità bassa')
    await blocco.find('input[required]').setValue('Toponimi controllati sul gazetteer')
    post.mockResolvedValueOnce({ decise: 151 })
    await blocco.trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('anomalie/decidi-in-blocco/', {
      version: 3, severity: 'bassa', rule: '', decision: 'conferma', reason: 'Toponimi controllati sul gazetteer' })
    expect(wrapper.find('[role=status]').text()).toBe('151 anomalie segnate come riviste.')
  })

  it('REQ-VAL-G4 l\'amministratore decide l\'esito; avviso se restano anomalie gravi; errori', async () => {
    api_()
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=3')
    const esito = wrapper.findAll('.azioni form')[1]
    expect(esito.text()).toContain('Restano 20 anomalie di gravità alta o media')
    await esito.find('select').setValue('accettato con riserva')
    await esito.find('input[required]').setValue('Toponimi rivisti, persone da identificare')
    post.mockResolvedValueOnce(ed({ esito: 'accettato con riserva' }))
    await esito.trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('versioni/3/esito/', { esito: 'accettato con riserva', motivazione: 'Toponimi rivisti, persone da identificare' })
    expect(wrapper.find('[role=status]').text()).toBe('Esito dell\'edizione: accettato con riserva.')
    post.mockRejectedValueOnce(new Error('la motivazione è obbligatoria'))
    await bottone(wrapper as never, 'Ricontrolla questa edizione').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role=alert]').text()).toContain('obbligatoria')
  })

  it('REQ-VAL-G4 un\'edizione con esito deciso mostra chi e perché', async () => {
    api_()
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=4')
    expect(wrapper.find('.edizione').text()).toContain('proposto dagli indicatori: accettato con riserva')
    expect(wrapper.find('.edizione').text()).toContain('«revisione completata»')
  })
})
