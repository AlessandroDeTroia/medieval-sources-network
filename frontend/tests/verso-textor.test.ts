// Proposte verso Textor (REQ-CON-11) e il loro esito (REQ-CON-13): si sceglie che cosa inviare, si vede l'anteprima,
// si conferma ogni volta. API simulata: nessuna proposta parte davvero.
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import VersoTextor from '../src/components/VersoTextor.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const elimina = api.elimina as unknown as ReturnType<typeof vi.fn>
type W = Awaited<ReturnType<typeof monta>>['wrapper']
const bottone = (w: W, t: string) => w.findAll('button').find(b => b.text().startsWith(t))!

const VOCE = { type: 'markup', document: 'cronaca/testo', ref: '1', find: 'rex', replace: '<persName ref="#persona-4">rex</persName>', occurrence: 1, note: 'Nome non marcato' }
const RIGHE = [
  { chiave: 'menzione:1@cronaca', origine: 'menzione', descrizione: '«rex» → Davide', edizione: 'cronaca', fonte: { id: 7, titolo: 'Cronaca', slug: 'cronaca' },
    versione: 3, passo: { prima: 'Sicut ', tratto: 'rex', dopo: ' David dixit', riferimento: '1', documento: 1 }, tipo: 'markup', voce: VOCE, motivo: '' },
  { chiave: 'data:2@cronaca', origine: 'data', descrizione: '«venit»: 1255', edizione: 'cronaca', fonte: { id: 7, titolo: 'Cronaca', slug: 'cronaca' },
    versione: 3, passo: null, tipo: 'suggestion', voce: { ...VOCE, type: 'suggestion', find: 'venit', replace: undefined }, motivo: '' },
  { chiave: 'menzione:3@cronaca', origine: 'menzione', descrizione: '«Manfredus» → Manfredi', edizione: 'cronaca', fonte: { id: 7, titolo: 'Cronaca', slug: 'cronaca' },
    versione: 3, passo: null, tipo: null, voce: null, motivo: 'il nome è già marcato nell\'edizione' },
]
const CANDIDATE = (chiave = true) => ({ totale: 3, inizio: 0, quante: 30, origini: ['citazione', 'menzione', 'data', 'unione', 'wikidata'],
  per_origine: { citazione: 0, menzione: 2, data: 1, unione: 0, wikidata: 0, marcatura: 1, voce: 0, tipo: 0, relazione: 0, anomalia: 0 }, fonti: [{ id: 7, titolo: 'Cronaca', edizione: 'cronaca', candidate: 3 }],
  fonti_textor: 1, chiave, risultati: structuredClone(RIGHE) })
const ANTEPRIMA = (chiave = true) => ({ impronta: 'abc123', voci: 1, chiave, escluse: [{ chiave: 'data:2@cronaca', descrizione: '«venit»: 1255', motivo: 'il passo non si trova più' }],
  richieste: [{ edizione: 'cronaca', corpo: { edition: 'cronaca', id: 'msn-0123456789abcdef0123', note: 'Proposte da MSN', items: [VOCE] },
    voci: [{ chiave: 'menzione:1@cronaca', origine: 'menzione', descrizione: '«rex» → Davide', controllo: { esito: 'confermato', perche: 'compare 1 volta' } }] }] })
const INVIO = (stato = 'inviato') => ({ id: 5, edizione: 'cronaca', id_esterno: 'msn-0123456789abcdef0123', id_textor: '77', stato,
  stato_nome: stato === 'inviato' ? 'inviato' : 'non inviato', codice_http: stato === 'inviato' ? 201 : null,
  messaggio: stato === 'inviato' ? '' : 'Textor non risponde: si può riprovare.', tentativi: 1, inviato_da: 'admin', creato_il: '2026-12-20T10:00:00Z',
  inviato_il: stato === 'inviato' ? '2026-12-20T10:00:00Z' : null, stato_letto_il: null, richiesta: ANTEPRIMA().richieste[0].corpo, risposta: {},
  esiti: { pending: 1 }, voci: [{ posizione: 0, origine: 'menzione', origine_id: 1, tipo: 'markup', descrizione: '«rex» → Davide', esito: 'pending',
    esito_nome: 'in attesa', nota_textor: '', esito_il: null, modificata: false, decisa_il: '' }], chiusa: false })

function api_(invii: unknown[] = [], chiave = true) {
  get.mockImplementation(async (p: string) => p === 'textor/candidate/' ? CANDIDATE(chiave) : p === 'textor/invii/' ? { risultati: structuredClone(invii) }
    : p === 'proposte/da-decidere/' ? { totale: 0 } : [])
}

beforeEach(() => {
  get.mockReset(); post.mockReset(); elimina.mockReset(); azzeraSessione()
  sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
})

describe('Verso Textor (REQ-CON-11, REQ-CON-13)', () => {
  it('REQ-CON-11 candidate con il passo, la voce esatta e il perché delle escluse; filtri per tipo, fonte e testo', async () => {
    api_()
    const { wrapper } = await monta(VersoTextor)
    expect(get).toHaveBeenCalledWith('textor/candidate/', { origine: '', fonte: '', q: '', inizio: 0, quante: 30 })
    const righe = wrapper.findAll('.candidate li')
    expect(righe).toHaveLength(3)
    expect(righe[0].find('mark').text()).toBe('rex')
    expect(righe[0].find('pre').text()).toContain('<persName ref=\\"#persona-4\\">rex</persName>')
    expect(righe[0].find('.tag').text()).toBe('marcatura')
    expect(righe[2].find('input').attributes('disabled')).toBeDefined()
    expect(righe[2].text()).toContain('Non si invia: il nome è già marcato')
    expect(wrapper.find('.origini').text()).toContain('Nomi non marcati 2')
    expect(wrapper.find('.origini').text()).toContain('Nomi da correggere 1')
    await bottone(wrapper, 'Date nel testo').trigger('click')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('textor/candidate/', expect.objectContaining({ origine: 'data' }))
    await wrapper.find('select').setValue(7)
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('textor/candidate/', expect.objectContaining({ origine: 'data', fonte: '7' }))
    expect(post).not.toHaveBeenCalled()
  })

  it('REQ-CON-11 una voce sola: anteprima, conferma esplicita, poi l\'invio con l\'impronta dell\'anteprima', async () => {
    api_()
    const { wrapper } = await monta(VersoTextor)
    expect(bottone(wrapper, 'Anteprima delle scelte').attributes('disabled')).toBeDefined()
    await wrapper.find('#c-menzione\\:1\\@cronaca').setValue(true)
    post.mockResolvedValueOnce(ANTEPRIMA())
    await bottone(wrapper, 'Anteprima delle scelte').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('textor/anteprima/', { voci: ['menzione:1@cronaca'] })
    const a = wrapper.find('.anteprima')
    expect(a.find('h3').text()).toBe('Anteprima: 1 voci in una proposta')
    expect(a.find('code').text()).toBe('msn-0123456789abcdef0123')
    expect(a.find('.tag.ok').text()).toBe('DTS: confermato')
    expect(a.find('.escluse').text()).toContain('il passo non si trova più')
    // senza la spunta non parte nulla
    expect(bottone(wrapper, 'Invia a Textor').attributes('disabled')).toBeDefined()
    await a.find('.conferma input').setValue(true)
    post.mockResolvedValueOnce({ invii: [INVIO()] })
    api_([INVIO()])
    await bottone(wrapper, 'Invia a Textor').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('textor/invia/', { voci: ['menzione:1@cronaca'], conferma: 'abc123' })
    expect(wrapper.find('[role="status"]').text()).toBe('Inviate a Textor una proposta.')
    expect(wrapper.find('.anteprima').exists()).toBe(false)               // il prossimo invio chiede una nuova anteprima
    expect(wrapper.find('.invii').text()).toContain('msn-0123456789abcdef0123')
  })

  it('REQ-CON-11 tutte quelle dei filtri; senza chiave si vede l\'anteprima ma non si invia; 409 la fa rifare', async () => {
    api_([], false)
    const { wrapper } = await monta(VersoTextor)
    expect(wrapper.find('.avviso').text()).toContain('Moduli → textor')
    await bottone(wrapper, 'Nomi non marcati').trigger('click')
    await flushPromises()
    post.mockResolvedValueOnce(ANTEPRIMA(false))
    await bottone(wrapper, 'Anteprima di tutte').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('textor/anteprima/', { filtri: { origine: 'menzione' } })
    expect(wrapper.find('.conferma input').attributes('disabled')).toBeDefined()
    expect(bottone(wrapper, 'Invia a Textor').attributes('disabled')).toBeDefined()
    // con la chiave: una richiesta cambiata nel frattempo non parte e l'anteprima va rifatta
    api_([], true)
    post.mockResolvedValueOnce(ANTEPRIMA(true))
    await bottone(wrapper, 'Anteprima di tutte').trigger('click')
    await flushPromises()
    await wrapper.find('.conferma input').setValue(true)
    post.mockRejectedValueOnce(new api.ErroreApi(409, 'la richiesta non è più quella dell\'anteprima'))
    await bottone(wrapper, 'Invia a Textor').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').text()).toContain('non è più quella')
    expect(wrapper.find('.anteprima').exists()).toBe(false)
  })

  it('REQ-CON-11 un invio non arrivato si riprova o si annulla, chiedendo conferma ogni volta', async () => {
    api_([INVIO('non_inviato')])
    const { wrapper } = await monta(VersoTextor)
    const i = wrapper.find('.invii > li')
    expect(i.find('.tag.attenzione').text()).toBe('non inviato')
    expect(i.text()).toContain('Textor non risponde')
    await bottone(wrapper, 'Riprova').trigger('click')
    expect(post).not.toHaveBeenCalled()
    expect(wrapper.find('.invii').text()).toContain('Inviare di nuovo a Textor la proposta msn-0123456789abcdef0123 (1 voci, stesso identificativo)?')
    await wrapper.findAll('button').find(b => b.text() === 'No')!.trigger('click')
    await bottone(wrapper, 'Riprova').trigger('click')
    post.mockResolvedValueOnce(INVIO())
    await bottone(wrapper, 'Sì, invia di nuovo').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('textor/invii/5/', {})
    expect(wrapper.find('[role="status"]').text()).toContain('arrivata a Textor')
    api_([INVIO('non_inviato')])
    await bottone(wrapper, 'Annulla l\'invio').trigger('click')
    expect(elimina).not.toHaveBeenCalled()
    await bottone(wrapper, 'Sì, annulla').trigger('click')
    await flushPromises()
    expect(elimina).toHaveBeenCalledWith('textor/invii/5/')
  })

  it('REQ-CON-13 l\'esito delle voci letto da Textor, con la reimportazione delle edizioni applicate', async () => {
    const letto = { ...INVIO(), esiti: { applied: 1 }, stato_letto_il: '2026-12-20T12:00:00Z',
      voci: [{ ...INVIO().voci[0], esito: 'applied', esito_nome: 'applicata', nota_textor: 'marcato', modificata: true, decisa_il: '2026-12-22' }], chiusa: true }
    api_([INVIO()])
    const { wrapper } = await monta(VersoTextor)
    post.mockResolvedValueOnce({ letti: 1, cambiate: 1, applicate: 1, reimportate: ['cronaca'], non_trovati: 0 })
    api_([letto])
    await bottone(wrapper, 'Leggi l\'esito da Textor').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('textor/stato/', {})
    expect(wrapper.find('[role="status"]').text()).toBe('Lette 1 proposte: 1 voci con un esito nuovo, 1 applicate; reimportazione avviata per cronaca.')
    expect(wrapper.find('.esiti .tag.ok').text()).toBe('applied 1')
    expect(wrapper.find('.voci').text()).toContain('applicata')
    expect(wrapper.find('.voci').text()).toContain('Textor: «marcato»')
    expect(wrapper.find('.voci').text()).toContain('decisa il 22/12/2026 · modificata dai curatori')
    expect(wrapper.find('.invii').text()).toContain('chiusa dai curatori')
  })

  it('REQ-CON-10 passi senza riferimento DTS: l\'avviso lo spiega e il pulsante li aggiorna in coda, seguendo il lavoro', async () => {
    vi.useFakeTimers()
    const SENZA = { fonte: { id: 7, titolo: 'Saba Malaspina', slug: 'saba' }, versione: 3, passi: 2033, lavoro: null as unknown }
    let fase = 0
    get.mockImplementation(async (p: string) => p === 'textor/candidate/' ? {
      ...CANDIDATE(), senza_riferimento: fase === 0 ? [SENZA] : fase === 1 ? [{ ...SENZA, lavoro: { task: 't1', stato: 'in corso', esito: '', il: '2026-12-21T10:00:00Z' } }] : [],
    } : p === 'textor/invii/' ? { risultati: [] } : [])
    const { wrapper } = await monta(VersoTextor)
    const avviso = wrapper.find('.riferimenti')
    expect(avviso.text()).toContain('Saba Malaspina: 2033 passi sono stati importati prima che il portale conservasse il riferimento DTS')
    expect(avviso.text()).toContain('non si possono scegliere né inviare')
    post.mockResolvedValueOnce({ task: 't1' })
    fase = 1
    await bottone(wrapper, 'Aggiorna i riferimenti dei passi').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('textor/riferimenti/', { fonte: 'saba' })
    expect(wrapper.find('[role="status"]').text()).toContain('avviato: si segue nelle Attività')
    expect(bottone(wrapper, 'Aggiorna i riferimenti dei passi').attributes('disabled')).toBeDefined()
    expect(wrapper.find('.riferimenti').text()).toContain('In corso, nelle Attività')
    fase = 2
    await vi.advanceTimersByTimeAsync(4000)
    await flushPromises()
    expect(wrapper.find('.riferimenti').exists()).toBe(false)
    expect(wrapper.find('[role="status"]').text()).toBe('Riferimenti aggiornati: le candidate si possono scegliere.')
    vi.useRealTimers()
  })

  it('REQ-CON-10 dopo un aggiornamento che non basta si dice come rielaborare la versione', async () => {
    get.mockImplementation(async (p: string) => p === 'textor/candidate/' ? {
      ...CANDIDATE(), senza_riferimento: [{ fonte: { id: 7, titolo: 'Saba Malaspina', slug: 'saba' }, versione: 3, passi: 12,
        lavoro: { task: 't1', stato: 'finita', esito: '0 passi con il riferimento; 12 passi con un testo diverso dall\'originale', il: '2026-12-21T10:00:00Z' } }],
    } : p === 'textor/invii/' ? { risultati: [] } : [])
    const { wrapper } = await monta(VersoTextor)
    const t = wrapper.find('.riferimenti').text()
    expect(t).toContain('12 passi con un testo diverso')
    expect(t).toContain('manage.py rielabora_versione --fonte saba')
  })

  it('REQ-CON-11 la scheda c\'è solo per gli amministratori', async () => {
    api_()
    const { wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=textor')
    await flushPromises()
    expect(wrapper.find('#linguetta-textor').attributes('aria-selected')).toBe('true')
    expect(wrapper.find('.verso-textor').exists()).toBe(true)
    sessione.value = { autenticato: true, utente: 'studioso', amministratore: false, accesso_riservato: false }
    get.mockClear()
    const s = (await monta(AmministrazioneView, {}, '/amministrazione?scheda=textor')).wrapper
    await flushPromises()
    expect(s.find('#linguetta-textor').exists()).toBe(false)
    expect(s.find('.verso-textor').exists()).toBe(false)
    expect(get).not.toHaveBeenCalledWith('textor/candidate/', expect.anything())
  })
})
