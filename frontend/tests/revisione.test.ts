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
  simulaApi(api as never, { 'versioni/revisione/': edizioni, 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli),
    'versioni/3/statistiche/': d.statistiche, 'versioni/4/statistiche/': { ...d.statistiche, versione: 4 } })
}
const bottone = (w: { findAll: (s: string) => { text: () => string; trigger: (e: string) => Promise<void> }[] }, testo: string) =>
  w.findAll('button').find(b => b.text() === testo)!
/** Pulsanti con sola icona: si trovano per nome accessibile (REQ-UI-22). */
const perNome = (w: { find: (s: string) => { trigger: (e: string) => Promise<void>; attributes: (a: string) => string | undefined } }, inizio: string) =>
  w.find(`button[aria-label^="${inizio}"]`)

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
    expect(get).toHaveBeenCalledWith('anomalie/', expect.objectContaining({ version: 3, ambito: '' }))
    expect(get).toHaveBeenCalledWith('versioni/3/statistiche/')
    expect(wrapper.find('.edizione h2').text()).toContain('Registri angioini IV')
    expect(wrapper.text()).toContain('1261 documenti')
    expect(wrapper.text()).toContain('rielaborata il 2026-12-06')
    expect(wrapper.find('.cosa-puoi-fare').text()).toContain('senza accesso')            // senza accesso (REQ-UI-23)
    expect(wrapper.find('.cosa-puoi-fare').text()).toContain('serve un account')
    expect(wrapper.find('.cosa-puoi-fare a[href^="/accedi"]').exists()).toBe(true)
    expect(perNome(wrapper as never, 'Segnala che cosa fare').attributes('aria-disabled')).toBe('true')
    expect(wrapper.find('button[aria-label^="Decidi l\'anomalia"]').exists()).toBe(false)
    expect(wrapper.find('.qualita').text()).toContain('Qualità della fonte')          // statistiche: REQ-VAL-G6
    await wrapper.find('table.edizioni tbody tr').find('button').trigger('click')       // «Tutte»
    await flushPromises()
    expect(router.currentRoute.value.query.versione).toBeUndefined()
    expect(wrapper.find('.edizione').exists()).toBe(false)
  })

  it('REQ-VAL-G4 REQ-VAL-G5 l\'amministratore ricontrolla l\'edizione e decide in blocco con i filtri', async () => {
    api_()
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=3')
    post.mockResolvedValueOnce({ controllo: 9, stats: { nuove: 1, ancora_presenti: 171, non_piu_rilevate: 0 } })
    await bottone(wrapper as never, 'Ricontrolla').trigger('click')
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

  it('REQ-VAL-G5 REQ-UI-28 chi non è amministratore consulta la revisione e segnala che cosa fare, poi ritira la segnalazione', async () => {
    api_()
    sessione.value = { autenticato: true, utente: 'studioso', amministratore: false, accesso_riservato: false }
    const { wrapper, router } = await monta(RevisioneView, {}, '/revisione?versione=3')
    expect(wrapper.find('.azioni').exists()).toBe(false)                              // né blocco, né ricontrollo, né esito
    const schede = wrapper.findAll('.viste button')                                    // la vista «Decidi» resta visibile, con il lucchetto
    expect(schede.map(b => b.text())).toEqual(['Consulta', 'Decidi'])
    expect(schede[0].attributes('aria-selected')).toBe('true')
    expect(schede[1].attributes('aria-disabled')).toBe('true')
    expect(wrapper.find('.viste').text()).toContain('solo un amministratore')
    await schede[1].trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.vista).toBeUndefined()
    expect(wrapper.find('.azioni').exists()).toBe(false)
    expect(post).not.toHaveBeenCalled()
    expect(wrapper.find('button[aria-label^="Decidi l\'anomalia"]').exists()).toBe(false)
    await perNome(wrapper as never, 'Segnala che cosa fare').trigger('click')
    expect(wrapper.text()).toContain('Che cosa fare')
    await wrapper.findAll('select').at(-1)!.setValue('rifiutare')
    await wrapper.find('td input[required]').setValue('È un rinvio corretto')
    const segnalata = { ...d.anomalie[0], segnalazioni: [{ id: 1, autore: 'studioso', decision: 'rifiutare', reason: 'È un rinvio corretto', aggiornata_il: '2026-12-06T10:00:00Z' }] }
    post.mockResolvedValueOnce(segnalata)
    await wrapper.findAll('form').at(-1)!.trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('anomalie/1/segnala/', { decision: 'rifiutare', reason: 'È un rinvio corretto' })
    expect(wrapper.find('ul.segnalazioni').text()).toContain('studioso propone rifiutare')
    expect(wrapper.findAll('ul.segnalazioni button')).toHaveLength(0)                   // «Usa» solo per l'amministratore
    await perNome(wrapper as never, 'Cambia la tua segnalazione').trigger('click')
    expect((wrapper.find('td input[required]').element as HTMLInputElement).value).toBe('È un rinvio corretto')
    post.mockResolvedValueOnce({ ...d.anomalie[0], segnalazioni: [] })
    await perNome(wrapper as never, 'Ritira la tua segnalazione').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('anomalie/1/segnala/', { ritira: true })
    expect(wrapper.find('ul.segnalazioni').exists()).toBe(false)
    post.mockRejectedValueOnce(new Error('la motivazione è obbligatoria'))             // errore del server
    await perNome(wrapper as never, 'Segnala che cosa fare').trigger('click')
    await wrapper.findAll('form').at(-1)!.trigger('submit')
    await flushPromises()
    expect(wrapper.find('[role=alert]').text()).toContain('obbligatoria')
  })

  it('REQ-VAL-G5 l\'amministratore filtra le segnalate e parte da una segnalazione per decidere', async () => {
    const segnalata = { ...d.anomalie[0], segnalazioni: [{ id: 1, autore: 'studioso', decision: 'rifiutare', reason: 'rinvio corretto', aggiornata_il: '2026-12-06T10:00:00Z' }] }
    simulaApi(api as never, { 'versioni/revisione/': [ed({ anomalie: { ...EDIZIONI[0].anomalie, segnalate: 1 } })],
      'anomalie/': d.page([segnalata]), 'controlli/': d.page(d.controlli), 'versioni/3/statistiche/': d.statistiche })
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const { wrapper } = await monta(RevisioneView, {}, '/revisione')
    const intestazioni = wrapper.findAll('table.edizioni th').map(t => t.text())
    expect(wrapper.find('table.edizioni tbody tr').findAll('td')[intestazioni.indexOf('Segnalate')].text()).toBe('1')
    const filtro = wrapper.findAll('form').find(f => f.text().includes('Filtra'))!
    const sel = filtro.findAll('select').find(x => x.text().includes('segnalate, da decidere'))!
    await sel.setValue('true')
    await filtro.trigger('submit')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', expect.objectContaining({ segnalate: 'true' }))
    await wrapper.find('ul.segnalazioni button').trigger('click')                         // «Usa»
    expect((wrapper.find('td input[required]').element as HTMLInputElement).value).toBe('Come segnalato da studioso: rinvio corretto')
    post.mockResolvedValueOnce({ ...segnalata, decision: 'rifiutare', decision_status: 'rivista', decisa_da: 'admin' })
    await wrapper.findAll('form').at(-1)!.trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('anomalie/1/decide/', { decision: 'rifiutare', reason: 'Come segnalato da studioso: rinvio corretto' })
    expect(wrapper.text()).toContain('rivista da admin')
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
    await bottone(wrapper as never, 'Ricontrolla').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role=alert]').text()).toContain('obbligatoria')
  })

  it('REQ-VAL-G4 un\'edizione con esito deciso mostra chi e perché', async () => {
    api_()
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=4')
    expect(wrapper.find('.edizione').text()).toContain('proposto dagli indicatori: accettato con riserva')
    expect(wrapper.find('.edizione').text()).toContain('«revisione completata»')
  })

  it('REQ-UI-28 l\'amministratore parte da «Decidi» e può consultare come gli altri', async () => {
    api_()
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const { wrapper, router } = await monta(RevisioneView, {}, '/revisione?versione=3')
    const schede = () => wrapper.findAll('.viste button')
    expect(schede()[1].attributes('aria-selected')).toBe('true')
    expect(wrapper.find('.nota-vista').exists()).toBe(true)
    expect(wrapper.find('.azioni').exists()).toBe(true)
    await schede()[0].trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ versione: '3', vista: 'consulta' })
    expect(wrapper.find('.azioni').exists()).toBe(false)
    expect(wrapper.find('ul.segnalazioni button').exists()).toBe(false)
    const vai = wrapper.find('a[aria-label^="Decidi l\'anomalia"]')                  // in «Consulta» si passa a «Decidi»
    expect(vai.attributes('href')).toBe('/revisione?versione=3')
    await wrapper.find('table.edizioni button').trigger('click')                       // scegliere un'altra edizione tiene la vista
    await flushPromises()
    expect(router.currentRoute.value.query.vista).toBe('consulta')
    await router.replace({ query: { versione: '3', vista: 'consulta' } })
    await flushPromises()
    await schede()[1].trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ versione: '3' })
    expect(wrapper.find('.azioni').exists()).toBe(true)
  })
})

describe('Unire un duplicato candidato', () => {
  it('REQ-ARR-28 «unire» c\'è solo per i duplicati candidati e dice che cosa succede', async () => {
    const doppio = { ...d.anomalie[0], id: 30, code: 'DUP-1', rule: 'duplicato_candidato', message: 'forse la stessa persona' }
    simulaApi(api as never, { 'versioni/revisione/': EDIZIONI, 'anomalie/': d.page([doppio, { ...d.anomalie[0], id: 31, code: 'A-2' }]), 'controlli/': d.page(d.controlli),
      'versioni/3/statistiche/': d.statistiche })
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    post.mockResolvedValue({})
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=3')
    await wrapper.find('button[aria-label^="Decidi l\'anomalia DUP-1"]').trigger('click')
    const opzioni = () => wrapper.findAll('tr form select option').map(o => o.text())
    expect(opzioni()).toContain('unire')
    await wrapper.find('tr form select').setValue('unire')
    expect(wrapper.find('.unire').text()).toContain('le due schede si uniscono subito')
    expect(wrapper.find('.unire a').attributes('href')).toBe('/amministrazione?scheda=moduli')
    await wrapper.find('tr form input').setValue('stessa persona')
    await wrapper.find('tr form').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('anomalie/30/decide/', { decision: 'unire', reason: 'stessa persona' })
    await wrapper.find('button[aria-label^="Decidi l\'anomalia A-2"]').trigger('click')
    expect(opzioni()).not.toContain('unire')                                        // altre regole: niente «unire»
    expect(wrapper.findAll('select').filter(s => !s.element.closest('tr')).some(s => s.text().includes('unire'))).toBe(false)   // non in blocco
  })

  it('REQ-ARR-28 chi segnala può chiedere di unire', async () => {
    const doppio = { ...d.anomalie[0], id: 30, code: 'DUP-1', rule: 'duplicato_candidato' }
    simulaApi(api as never, { 'versioni/revisione/': EDIZIONI, 'anomalie/': d.page([doppio]), 'controlli/': d.page(d.controlli),
      'versioni/3/statistiche/': d.statistiche })
    sessione.value = { autenticato: true, utente: 'studioso', amministratore: false, accesso_riservato: false }
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=3')
    await wrapper.find('button[aria-label^="Segnala"]').trigger('click')
    await wrapper.find('tr form select').setValue('unire')
    expect(wrapper.find('.unire').text()).toContain('Chiedi agli amministratori di unire le due schede')
  })
})
