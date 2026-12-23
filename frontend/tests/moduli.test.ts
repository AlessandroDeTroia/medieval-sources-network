// Pannello «Moduli» (REQ-UI-30) e scelta della fonte per il confronto con le schede (REQ-ARR-27).
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import type { SchedaModulo } from '../src/api'
import ArricchimentiPannello from '../src/components/ArricchimentiPannello.vue'
import ModuliPannello from '../src/components/ModuliPannello.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const elimina = api.elimina as unknown as ReturnType<typeof vi.fn>

const ORDINE = [{ valore: 'lingua', etichetta: 'nome nella lingua preferita' }, { valore: 'menzioni', etichetta: 'con più menzioni' },
  { valore: 'anzianita', etichetta: 'creata prima' }]
function regola(over: Partial<SchedaModulo> = {}): SchedaModulo {
  return {
    tipo: 'rule', nome: 'abbinamento-persone', versione: '0.2.0', descrizione: 'Coppie di schede che forse sono la stessa persona',
    riferimenti: ['Fellegi e Sunter 1969, doi:10.1080/01621459.1969.10501049', 'Keats-Rohan 1999', 'Wikidata, https://www.wikidata.org/'],
    documentazione: 'docs/abbinamento.md', aggiornate_da: null, aggiornate_il: null,
    opzioni: [
      { chiave: 'soglia_probabile', tipo: 'numero', etichetta: 'Soglia di «probabile»', aiuto: '', predefinito: .9, valore: .9, cambiata: false, scelte: [], minimo: .5, massimo: .999 },
      { chiave: 'nomi_nudi', tipo: 'scelta', etichetta: 'Nomi senza cognome', aiuto: 'Un nome di battesimo da solo non dice chi è.', predefinito: 'esclusi',
        valore: 'possibili', cambiata: true, scelte: [{ valore: 'esclusi', etichetta: 'mai proposti' }, { valore: 'possibili', etichetta: 'al più possibili' }], minimo: null, massimo: null },
      { chiave: 'verso_unione', tipo: 'ordine', etichetta: 'Quale scheda resta principale', aiuto: '', predefinito: ['lingua', 'menzioni', 'anzianita'],
        valore: ['lingua', 'menzioni', 'anzianita'], cambiata: false, scelte: ORDINE, minimo: null, massimo: null },
      { chiave: 'unione_automatica', tipo: 'si/no', etichetta: 'Unire da sole', aiuto: '', predefinito: false, valore: false, cambiata: false, scelte: [], minimo: null, massimo: null },
      { chiave: 'finestra', tipo: 'intero', etichetta: 'Finestra', aiuto: '', predefinito: 60, valore: 60, cambiata: false, scelte: [], minimo: 10, massimo: 400 },
    ], ...over,
  }
}
const ELENCO = [regola(), { ...regola(), tipo: 'connector' as const, nome: 'textor', descrizione: 'Edizioni Textor', opzioni: [], riferimenti: [], documentazione: '' }]

beforeEach(() => { get.mockReset(); post.mockReset(); elimina.mockReset() })
afterEach(() => azzeraSessione())
const admin = () => { sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false } }

describe('pannello «Moduli»', () => {
  it('REQ-UI-30 elenco per tipo, ricerca, dettaglio con bibliografia e opzioni in sola lettura', async () => {
    get.mockResolvedValue(structuredClone(ELENCO))
    const { wrapper } = await monta(ModuliPannello)
    expect(wrapper.findAll('.tipo h3').map(h => h.text())).toEqual(['Connettori 1', 'Regole e controlli 1'])
    const riga = wrapper.findAll('.riga').find(r => r.text().includes('abbinamento-persone'))!
    expect(riga.text()).toContain('cambiate')
    expect(riga.attributes('aria-expanded')).toBe('false')
    await riga.trigger('click')
    expect(riga.attributes('aria-expanded')).toBe('true')
    const det = wrapper.find('.dettaglio')
    expect(det.find('a[href$="docs/abbinamento.md"]').exists()).toBe(true)
    const link = det.findAll('.bibliografia a')
    expect(link.map(a => a.attributes('href'))).toEqual(['https://doi.org/10.1080/01621459.1969.10501049', 'https://www.wikidata.org/'])
    expect(det.find('.bibliografia').text()).toContain('Keats-Rohan 1999')
    expect(det.findAll('fieldset').every(f => f.attributes('disabled') !== undefined)).toBe(true)   // solo gli amministratori cambiano
    expect(det.find('.azioni').exists()).toBe(false)
    expect(det.text()).toContain('Predefinito: mai proposti')
    expect(det.text()).toContain('Predefinito: nome nella lingua preferita → con più menzioni → creata prima')
    expect(det.text()).toContain('Predefinito: no')
    expect(det.text()).toContain('Un nome di battesimo da solo non dice chi è.')
    await wrapper.findAll('.riga').find(r => r.text().includes('textor'))!.trigger('click')
    expect(wrapper.find('.dettaglio').text()).toContain('non ha opzioni da tarare')
    expect(wrapper.find('.dettaglio').text()).toContain('Nessun riferimento dichiarato')
    await wrapper.findAll('.riga').find(r => r.text().includes('textor'))!.trigger('click')    // si richiude
    expect(wrapper.find('.dettaglio').exists()).toBe(false)
    await wrapper.find('.cerca input').setValue('fellegi')
    expect(wrapper.findAll('.riga')).toHaveLength(1)
    await wrapper.find('.cerca input').setValue('nessuno così')
    expect(wrapper.text()).toContain('Nessun modulo con questa ricerca')
  })

  it('REQ-UI-30 un amministratore cambia le opzioni, le salva e le riporta ai predefiniti', async () => {
    admin()
    get.mockResolvedValueOnce(structuredClone(ELENCO))
    const salvato = regola({ aggiornate_da: 'admin' })
    salvato.opzioni[0] = { ...salvato.opzioni[0], valore: .95, cambiata: true }
    salvato.opzioni[2] = { ...salvato.opzioni[2], valore: ['menzioni', 'lingua', 'anzianita'], cambiata: true }
    post.mockResolvedValueOnce(salvato)
    const { wrapper } = await monta(ModuliPannello)
    await wrapper.findAll('.riga').find(r => r.text().includes('abbinamento'))!.trigger('click')
    const salva = () => wrapper.findAll('.azioni button').find(b => b.text().startsWith('Salva'))!
    expect(salva().attributes('aria-disabled') ?? salva().attributes('disabled')).toBeDefined()
    await wrapper.find('input[type=number]').setValue('0.95')
    await wrapper.find('button[aria-label="Dopo: nome nella lingua preferita"]').trigger('click')
    await wrapper.find('button[aria-label="Prima: creata prima"]').trigger('click')
    await wrapper.find('button[aria-label="Dopo: con più menzioni"]').trigger('click')
    await wrapper.find('input[type=checkbox]').setValue(true)
    await wrapper.find('input[type=checkbox]').setValue(false)
    expect(salva().text()).toBe('Salva (2)')
    await wrapper.find('form.opzioni').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('moduli/rule/abbinamento-persone/', { soglia_probabile: .95, verso_unione: ['anzianita', 'menzioni', 'lingua'] })
    expect(wrapper.find('.ok').text()).toContain('valgono dalla prossima esecuzione')
    expect(wrapper.text()).toContain('Ultimo cambiamento: admin')
    // una sola opzione torna al predefinito
    elimina.mockResolvedValue(undefined)
    get.mockResolvedValueOnce(regola())
    await wrapper.findAll('fieldset')[1].find('.link').trigger('click'); await flushPromises()
    expect(elimina).toHaveBeenCalledWith('moduli/rule/abbinamento-persone/?chiave=nomi_nudi')
    expect(wrapper.find('.ok').text()).toBe('«Nomi senza cognome» è tornata al valore predefinito.')
    // tutte
    get.mockResolvedValueOnce(regola({ opzioni: regola().opzioni.map(o => ({ ...o, valore: o.predefinito, cambiata: false })) }))
    await wrapper.findAll('.azioni button').find(b => b.text() === 'Tutte ai predefiniti')!.trigger('click'); await flushPromises()
    expect(elimina).toHaveBeenLastCalledWith('moduli/rule/abbinamento-persone/')
    expect(wrapper.find('.ok').text()).toBe('Tutte le opzioni sono tornate ai valori predefiniti.')
    expect(wrapper.findAll('.azioni button').some(b => b.text() === 'Tutte ai predefiniti')).toBe(false)
    // errori
    await wrapper.find('select').setValue('possibili')
    post.mockRejectedValueOnce(new Error('Nomi senza cognome: scelta non prevista'))
    await wrapper.find('form.opzioni').trigger('submit'); await flushPromises()
    expect(wrapper.find('.error').text()).toContain('scelta non prevista')
    // ritorno al predefinito che non riesce
    post.mockResolvedValueOnce(regola())
    await wrapper.find('form.opzioni').trigger('submit'); await flushPromises()
    elimina.mockRejectedValueOnce(new Error('403'))
    await wrapper.findAll('fieldset')[1].find('.link').trigger('click'); await flushPromises()
    expect(wrapper.find('.error').text()).toBe('403')
  })

  it('REQ-UI-30 errori di caricamento e moduli senza nulla di cambiato', async () => {
    get.mockRejectedValueOnce(new Error('500'))
    const { wrapper } = await monta(ModuliPannello)
    expect(wrapper.find('.error').text()).toBe('500')
    admin()
    get.mockResolvedValueOnce([regola({ opzioni: regola().opzioni.map(o => ({ ...o, cambiata: false })) })])
    const { wrapper: w2 } = await monta(ModuliPannello)
    await w2.find('.riga').trigger('click')
    await w2.find('form.opzioni').trigger('submit'); await flushPromises()
    expect(post).not.toHaveBeenCalled()                                         // niente di cambiato, niente da salvare
    expect(w2.find('.azioni').exists()).toBe(true)
  })
})

describe('confronto di una fonte con le schede', () => {
  it('REQ-ARR-27 il modulo chiede la fonte e parte solo quando è scelta; i moduli si aprono uno alla volta', async () => {
    admin()
    get.mockImplementation(async (path: string) => {
      if (path === 'arricchimenti/gerarchia/') return { archivi: [], discordi: 0, predefinito: [], aggiornata_da: null, aggiornata_il: null }
      if (path === 'arricchimenti/moduli/') return [{ nome: 'confronto-fonte-schede', titolo: 'Confronto di una fonte con le schede', descrizione: 'Cerca…',
        file: '', avviso: '', documentazione: 'docs/abbinamento.md', versione: '0.1.0', riferimenti: [],
        parametri: [{ nome: 'fonte', tipo: 'fonte', etichetta: 'Fonte', predefinito: null }] }]
      if (path === 'fonti/') return { count: 2, next: null, previous: null, results: [{ id: 3, title: 'Registri IV' }, { id: 4, title: 'Saba' }] }
      if (path === 'arricchimenti/') return { results: [] }
      throw new Error(path)
    })
    post.mockResolvedValue({ id: 1, modulo: 'confronto-fonte-schede', stato: 'in coda', parametri: { fonte: 3 }, nome_file: '', esito: {}, errore: '' })
    const { wrapper } = await monta(ArricchimentiPannello)
    const modulo = wrapper.find('details.modulo')
    expect(modulo.attributes('open')).toBeUndefined()
    expect(modulo.find('summary').text()).toContain('Confronto di una fonte con le schede')
    const avvia = modulo.findAll('button').find(b => b.text() === 'Avvia')!
    expect(avvia.attributes('disabled')).toBeDefined()
    expect(modulo.findAll('select option').map(o => o.text())).toEqual(['scegli una fonte', 'Registri IV', 'Saba'])
    await modulo.find('select').setValue('3')
    expect(avvia.attributes('disabled')).toBeUndefined()
    await avvia.trigger('click'); await flushPromises()
    const dati = post.mock.calls[0][1] as FormData
    expect(dati.get('modulo')).toBe('confronto-fonte-schede')
    expect(dati.get('fonte')).toBe('3')
    expect(modulo.find('a[href="/amministrazione?scheda=moduli&modulo=enricher/confronto-fonte-schede"]').exists()).toBe(true)
  })

  it('REQ-ARR-27 le fonti arrivano anche come elenco semplice', async () => {
    admin()
    get.mockImplementation(async (path: string) => {
      if (path === 'arricchimenti/gerarchia/') return { archivi: [], discordi: 0, predefinito: [], aggiornata_da: null, aggiornata_il: null }
      if (path === 'arricchimenti/moduli/') return [{ nome: 'confronto-fonte-schede', titolo: 'C', descrizione: '', file: '', avviso: '', documentazione: '',
        versione: '0.1.0', riferimenti: [], parametri: [{ nome: 'fonte', tipo: 'fonte', etichetta: 'Fonte', predefinito: null }] }]
      if (path === 'fonti/') return [{ id: 9, title: 'Sola' }]
      return { results: [] }
    })
    const { wrapper } = await monta(ArricchimentiPannello)
    expect(wrapper.findAll('.modulo select option').map(o => o.text())).toEqual(['scegli una fonte', 'Sola'])
  })
})
