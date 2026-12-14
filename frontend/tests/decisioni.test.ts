// Decisioni personali sulle schede e proposte per la base comune (REQ-MOD-08, REQ-MOD-09, REQ-MOD-10).
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import DecisioniScheda from '../src/components/DecisioniScheda.vue'
import ProposteSchede from '../src/components/ProposteSchede.vue'
import { azzeraSessione } from '../src/sessione'
import EsploraView from '../src/views/EsploraView.vue'
import SchedaView from '../src/views/SchedaView.vue'
import { monta } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const elimina = api.elimina as unknown as ReturnType<typeof vi.fn>
const attendi = async (ms = 260) => { await new Promise(r => setTimeout(r, ms)); await flushPromises() }

const CARLO: api.Entity = { id: 1, kind: 'person', label: 'Carlo I d\'Angiò', attrs: {}, latitude: null, longitude: null,
  provisional: false, merged_into: null, external_ids: [] }
const UTENTE = { autenticato: true, utente: 'studiosa', amministratore: false, accesso_riservato: false }
const scheda = (e: Partial<api.SchedaBreve>) => ({ id: 2, label: 'Karolus', kind: 'person', ...e })
function decisione(over: Partial<api.Decisione>): api.Decisione {
  return { id: 10, entita: 1, entita_scheda: scheda({ id: 1, label: 'Carlo I d\'Angiò' }), tipo: 'unisci', bersaglio: 2,
    bersaglio_scheda: scheda({}), nota: '', avvisi: [], creata_il: '2026-12-06T10:00:00Z', aggiornata_il: '2026-12-06T10:00:00Z',
    proposta: null, ...over }
}

let mie: api.Decisione[] = []
let sessioneServer: Record<string, unknown> = UTENTE
beforeEach(() => {
  get.mockReset(); post.mockReset(); elimina.mockReset(); azzeraSessione()
  mie = []
  sessioneServer = UTENTE
  get.mockImplementation(async (path: string, params: Record<string, unknown> = {}) => {
    if (path === 'sessione/') return { ...sessioneServer }
    if (path === 'decisioni/') return mie.filter(x => !params.entita || x.entita === params.entita)
    if (path === 'entita/') return { count: 2, next: null, previous: null, results: [CARLO, { ...CARLO, id: 2, label: 'Karolus', mention_count: 3 }] }
    if (path === 'proposte/') return []
    throw new Error(`404 – ${path}`)
  })
})

describe('Le mie decisioni nella scheda', () => {
  it('REQ-MOD-08 senza accesso: solo l\'invito ad accedere', async () => {
    sessioneServer = { ...UTENTE, autenticato: false, utente: null }
    const { wrapper } = await monta(DecisioniScheda, { entity: CARLO })
    expect(wrapper.text()).toContain('Accedi per unire, separare o escludere')
    expect(wrapper.find('a').attributes('href')).toBe('/accedi?dopo=/schede/1')
  })

  it('REQ-MOD-08 unire: si cerca la scheda, i problemi si mostrano e si conferma', async () => {
    const { wrapper } = await monta(DecisioniScheda, { entity: CARLO })
    expect(wrapper.text()).toContain('Valgono solo per te')
    expect(wrapper.find('button').text()).toBe('Unisci a un\'altra scheda…')
    expect(wrapper.text()).not.toContain('Separa per me')                     // niente unione comune da separare
    await wrapper.findAll('button').find(b => b.text().startsWith('Unisci a'))!.trigger('click')
    const cerca = wrapper.find('input[aria-label="Cerca la scheda a cui unire"]')
    await cerca.setValue('k')
    await attendi()
    expect(wrapper.find('.trovate').exists()).toBe(false)
    await cerca.setValue('karo')
    await attendi()
    expect(get).toHaveBeenCalledWith('entita/', { kind: 'person', q: 'karo' })
    expect(wrapper.findAll('.trovate li').map(l => l.text())).toEqual(['Karolus scheda 2 · 3 menzioni'])  // non se stessa
    // il server trova un problema: compaiono nella stessa frase
    const avviso = { codice: 'stessa_frase', livello: 'alto', messaggio: 'compaiono insieme in 2 frasi', valore: 2 }
    post.mockRejectedValueOnce(new api.ErroreApi(409, '409', { avvisi: [avviso] }))
    await wrapper.find('input[placeholder^="perché"]').setValue('stesso re nei regesti')
    await wrapper.find('.trovate button').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('decisioni/', { entita: 1, tipo: 'unisci', bersaglio: 2, nota: 'stesso re nei regesti', conferma: false })
    expect(wrapper.find('[role=alertdialog]').text()).toContain('compaiono insieme in 2 frasi')
    await wrapper.findAll('[role=alertdialog] button').find(b => b.text() === 'Lascia perdere')!.trigger('click')
    expect(wrapper.find('[role=alertdialog]').exists()).toBe(false)
    post.mockRejectedValueOnce(new api.ErroreApi(409, '409', { avvisi: [avviso] }))
    await wrapper.find('.trovate button').trigger('click')
    await flushPromises()
    post.mockImplementationOnce(async () => { mie = [decisione({ avvisi: [avviso], nota: 'stesso re nei regesti' })]; return mie[0] })
    await wrapper.findAll('[role=alertdialog] button').find(b => b.text() === 'Unisci comunque')!.trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('decisioni/', { entita: 1, tipo: 'unisci', bersaglio: 2, nota: 'stesso re nei regesti', conferma: true })
    expect(wrapper.find('[role=status]').text()).toBe('Decisione salvata: vale solo nella tua vista.')
    expect(wrapper.find('.elenco').text()).toContain('ricondotta a Karolus')
    expect(wrapper.find('.elenco').text()).toContain('compaiono insieme in 2 frasi')
    expect(wrapper.emitted('cambiate')).toHaveLength(1)
    expect(wrapper.text()).not.toContain('Unisci a un\'altra scheda')       // una decisione d'identità per volta
  })

  it('REQ-MOD-08 REQ-MOD-10 separare, escludere, annullare e proporre', async () => {
    mie = [decisione({ id: 11, tipo: 'escludi', bersaglio: null, bersaglio_scheda: null, proposta: { id: 5, stato: 'rifiutata', motivazione: 'è storico' } })]
    const unito = { ...CARLO, merged_into: 9 }
    const { wrapper } = await monta(DecisioniScheda, { entity: unito })
    const bottone = (t: string) => wrapper.findAll('button').find(b => b.text() === t)!
    expect(wrapper.text()).toContain('esclusa dalle reti')
    expect(wrapper.text()).toContain('(rifiutata: è storico)')
    expect(bottone('Rimetti nelle mie reti').exists()).toBe(true)
    post.mockResolvedValue({})
    await bottone('Separa per me dall\'unione').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('decisioni/', { entita: 1, tipo: 'separa', bersaglio: null, nota: '', conferma: false })
    await bottone('Rimetti nelle mie reti').trigger('click')
    expect(post).toHaveBeenLastCalledWith('decisioni/', expect.objectContaining({ tipo: 'includi' }))
    await bottone('Proponi per la base comune').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('decisioni/11/proponi/', { nota: '' })
    expect(wrapper.find('[role=status]').text()).toContain('la decide un amministratore')
    mie = []
    await bottone('Annulla').trigger('click')
    await flushPromises()
    expect(elimina).toHaveBeenCalledWith('decisioni/11/')
    expect(wrapper.find('[role=status]').text()).toBe('Decisione annullata.')
    // errori del server: si mostrano
    post.mockRejectedValueOnce(new api.ErroreApi(400, 'la scheda è già esclusa dalle tue reti'))
    await bottone('Escludi dalle mie reti').trigger('click')
    await flushPromises()
    expect(wrapper.find('.error').text()).toBe('la scheda è già esclusa dalle tue reti')
    elimina.mockRejectedValueOnce(new Error('rete assente'))
    mie = [decisione({ id: 12, entita: 3, proposta: { id: 6, stato: 'in attesa', motivazione: '' } })]
    await wrapper.setProps({ entity: { ...CARLO, id: 3, attrs: { escluso_dalle_reti: true } } })
    await flushPromises()
    expect(wrapper.text()).toContain('proposta in attesa')
    expect(bottone('Rimetti nelle mie reti').exists()).toBe(true)               // esclusa nella base comune
    await bottone('Annulla').trigger('click')
    await flushPromises()
    expect(wrapper.find('.error').text()).toBe('rete assente')
    post.mockRejectedValueOnce(new Error('proposta già in attesa'))
    mie = [decisione({ id: 13, entita: 4 })]
    await wrapper.setProps({ entity: { ...CARLO, id: 4, label: 'Carlo' } })
    await flushPromises()
    await bottone('Proponi per la base comune').trigger('click')
    await flushPromises()
    expect(wrapper.find('.error').text()).toBe('proposta già in attesa')
  })

  it('REQ-MOD-09 nella scheda: menzioni comprese quelle delle schede ricondotte', async () => {
    const base = get.getMockImplementation()!
    get.mockImplementation(async (path: string, params: Record<string, unknown> = {}) => {
      if (path === 'entita/1/') return CARLO
      if (path === 'entita/1/menzioni/') return { ...d.menzioni, count: params.vista === 'personale' ? 7 : 2 }
      return base(path, params)
    })
    const { wrapper } = await monta(SchedaView, { id: '1' }, '/schede/1?vista=menzioni')
    expect(wrapper.find('.filtri [role=status]').text()).toBe('2 menzioni')
    await wrapper.find('label.check input').setValue(true)
    await flushPromises()
    expect(wrapper.find('.filtri [role=status]').text()).toBe('7 menzioni')
  })
})

describe('Proposte per la base comune', () => {
  const proposta = (over: Partial<api.Proposta>): api.Proposta => ({
    id: 5, autore_nome: 'studiosa', entita: 1, entita_scheda: scheda({ id: 1, label: 'Carlo I d\'Angiò' }), tipo: 'unisci',
    bersaglio: 2, bersaglio_scheda: scheda({}), nota: 'regesti', avvisi: [{ codice: 'stessa_frase', livello: 'alto', messaggio: 'stessa frase', valore: 1 }],
    stato: 'in attesa', motivazione: '', decisa_da_nome: null, decisa_il: null, creata_il: '2026-12-06T10:00:00Z', ...over })

  it('REQ-MOD-10 l\'amministratore accetta o rifiuta con motivazione', async () => {
    sessioneServer = { ...UTENTE, amministratore: true }
    mie = [decisione({})]
    const base = get.getMockImplementation()!
    let elenco = [proposta({}), proposta({ id: 6, stato: 'rifiutata', motivazione: 'persone diverse', decisa_da_nome: 'admin', decisa_il: '2026-12-06T11:00:00Z', avvisi: [] })]
    get.mockImplementation(async (path: string, params: Record<string, unknown> = {}) => path === 'proposte/' ? elenco : base(path, params))
    const { sessione } = await import('../src/sessione')
    sessione.value = { ...UTENTE, amministratore: true }
    const { wrapper } = await monta(ProposteSchede)
    expect(wrapper.text()).toContain('Le mie decisioni sulle schede')
    expect(wrapper.findAll('table')[0].text()).toContain('ricondotta a Karolus')
    expect(wrapper.text()).toContain('Proposte per la base comune')
    expect(wrapper.findAll('table')[1].text()).toContain('studiosa')
    expect(wrapper.text()).toContain('persone diverse')
    post.mockResolvedValue({})
    await wrapper.find('input[aria-label="Motivazione per la proposta 5"]').setValue('confermato dai regesti')
    elenco = [proposta({ stato: 'accettata' })]
    await wrapper.findAll('button').find(b => b.text() === 'Accetta')!.trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('proposte/5/esito/', { esito: 'accettata', motivazione: 'confermato dai regesti' })
    expect(wrapper.findAll('button').some(b => b.text() === 'Accetta')).toBe(false)
    expect(wrapper.findAll('table')[1].text()).toContain('accettata')
  })

  it('REQ-MOD-10 chi propone vede le sue proposte; errori del server', async () => {
    const { sessione } = await import('../src/sessione')
    sessione.value = { ...UTENTE }
    const base = get.getMockImplementation()!
    get.mockImplementation(async (path: string, params: Record<string, unknown> = {}) => path === 'proposte/' ? [proposta({ avvisi: [] })] : base(path, params))
    const { wrapper } = await monta(ProposteSchede)
    expect(wrapper.text()).toContain('Le mie proposte per la base comune')
    expect(wrapper.text()).toContain('Nessuna decisione personale.')
    expect(wrapper.find('button').exists()).toBe(false)
    expect(wrapper.text()).toContain('nessuno')
    get.mockRejectedValue(new Error('rete assente'))
    const { wrapper: w2 } = await monta(ProposteSchede)
    expect(w2.find('.error').text()).toBe('rete assente')
  })

  it('REQ-MOD-10 rifiuto senza motivazione: il server lo respinge e lo si dice', async () => {
    const { sessione } = await import('../src/sessione')
    sessione.value = { ...UTENTE, amministratore: true }
    sessioneServer = { ...UTENTE, amministratore: true }
    const base = get.getMockImplementation()!
    get.mockImplementation(async (path: string, params: Record<string, unknown> = {}) => path === 'proposte/' ? [proposta({})] : base(path, params))
    post.mockRejectedValueOnce(new api.ErroreApi(400, 'per rifiutare serve una motivazione'))
    const { wrapper } = await monta(ProposteSchede)
    await wrapper.findAll('button').find(b => b.text() === 'Rifiuta')!.trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('proposte/5/esito/', { esito: 'rifiutata', motivazione: '' })
    expect(wrapper.find('.error').text()).toBe('per rifiutare serve una motivazione')
  })
})

describe('Esplora con le mie decisioni', () => {
  it('REQ-MOD-09 interruttore della vista personale, nell\'indirizzo e nella sintesi', async () => {
    mie = [decisione({})]
    const base = get.getMockImplementation()!
    const chiamate: Record<string, string>[] = []
    get.mockImplementation(async (path: string, params: Record<string, unknown> = {}) => {
      if (path === 'esplora/ambito/') return d.ambito
      if (path === 'reti/' || path === 'versioni/') return { count: 0, next: null, previous: null, results: [] }
      if (path === 'esplora/') {
        chiamate.push(params as Record<string, string>)
        return d.esplorazione(params.vista ? { vista: { tipo: params.fonti ? 'comune' : 'personale', decisioni: params.fonti ? 0 : 1, impronta: null } } : {})
      }
      return base(path, params)
    })
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora')
    await flushPromises()
    const interruttore = wrapper.findAll('label.check').find(l => l.text().includes('con le mie decisioni sulle schede'))!
    expect(interruttore.text()).toContain('(1)')
    await interruttore.find('input').setValue(true)
    await attendi(300)
    expect(chiamate.at(-1)).toEqual({ vista: 'personale' })
    expect(router.currentRoute.value.query.vista).toBe('personale')
    expect(wrapper.find('.etichette li.personale').text()).toContain('con le mie 1 decisioni')
    // nessuna decisione da applicare (qui: ambito in cui il server risponde con la vista comune)
    await router.push('/esplora?fonti=1&vista=personale')
    await attendi(300)
    expect(wrapper.text()).toContain('Non ci sono decisioni personali da applicare')
  })

  it('REQ-MOD-09 senza accesso l\'interruttore non c\'è', async () => {
    sessioneServer = { ...UTENTE, autenticato: false }
    const base = get.getMockImplementation()!
    get.mockImplementation(async (path: string, params: Record<string, unknown> = {}) => {
      if (path === 'esplora/ambito/') return d.ambito
      if (path === 'reti/' || path === 'versioni/') return { count: 0, next: null, previous: null, results: [] }
      if (path === 'esplora/') return d.esplorazione()
      return base(path, params)
    })
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(wrapper.text()).not.toContain('con le mie decisioni sulle schede')
    get.mockImplementation(async (path: string) => { if (path === 'sessione/') return UTENTE; throw new Error('500') })
  })
})
