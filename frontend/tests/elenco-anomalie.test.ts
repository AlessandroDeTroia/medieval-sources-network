// Molte anomalie insieme (REQ-UI-35): righe scelte, intervalli, pagina, tutte quelle dei filtri, gruppi per regola,
// anteprima e conferma, segnalazioni in blocco.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import type { Anomaly } from '../src/api'
import ElencoAnomalie from '../src/components/ElencoAnomalie.vue'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

const riga = (id: number, over: Partial<Anomaly> = {}): Anomaly => ({ ...d.anomalie[0], id, code: `A${id}`, message: `anomalia ${id}`, ...over })
const RIGHE = [1, 2, 3, 4, 5].map(i => riga(i))
const GRUPPI = { count: 130, results: [
  { rule: 'omonimi', severity: 'media', n: 100, da_rivedere: 100, edizioni: 3, esempio: 'omonimo Ugo' },
  { rule: 'schema', severity: 'alta', n: 30, da_rivedere: 20, edizioni: 0, esempio: 'schema non valido' },
] }
const ANTEPRIMA = { totale: 5, azione: 'decide', prova: true, stima: false, fatte: 0, saltate: 1, etichetta: 'escludi',
  per_tipo: [{ tipo: 'scheda', n: 4, effetto: 'la scheda non conta più in reti' }], saltate_per_tipo: [{ tipo: 'coppia', n: 1 }] }

async function monta(props: Record<string, unknown> = {}) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div/>' } }] })
  const wrapper = mount(ElencoAnomalie, { props: { versione: null, puoDecidere: true, puoSegnalare: false, ...props }, global: { plugins: [router] } })
  await flushPromises()
  return wrapper
}
type W = Awaited<ReturnType<typeof monta>>
const bottone = (w: W | ReturnType<W['find']>, testo: string) => w.findAll('button').find(b => b.text() === testo)!
const caselle = (w: W) => w.findAll('li.anomalia input.casella')

beforeEach(() => {
  get.mockReset(); post.mockReset()
  get.mockImplementation(async (p: string, q: Record<string, unknown> = {}) => {
    if (p === 'anomalie/gruppi/') return GRUPPI
    if (q.rule) return { count: 2, next: null, previous: null, results: [riga(41, { rule: String(q.rule) }), riga(42)] }
    return { count: 120, next: '/api/anomalie/?page=2', previous: null, results: RIGHE }
  })
})

describe('Scegliere molte righe', () => {
  it('REQ-UI-35 una riga, un intervallo con Maiuscolo, la pagina e poi tutte quelle dei filtri', async () => {
    const w = await monta()
    expect(get).toHaveBeenCalledWith('anomalie/', { in_uso: 'true', decision_status: 'automatica, non rivista', attiva: 'true' })
    expect(w.text()).toContain('120 anomalie · 5 in questa pagina')
    expect(w.find('.barra').exists()).toBe(false)
    await caselle(w)[0].trigger('click')
    expect(w.find('.barra').text()).toContain('1 scelte')
    await caselle(w)[3].trigger('click', { shiftKey: true })             // intervallo: dalla prima alla quarta
    expect(w.find('.barra').text()).toContain('4 scelte')
    expect(w.findAll('li.anomalia.spuntata')).toHaveLength(4)
    await caselle(w)[1].trigger('click')                                // toglierne una
    expect(w.find('.barra').text()).toContain('3 scelte')
    await w.find('.intestazione input').setValue(true)                   // tutta la pagina
    expect(w.find('.barra').text()).toContain('5 scelte')
    expect(w.find('.tutte').text()).toContain('Scelte le 5 anomalie di questa pagina.')
    await w.find('.tutte button').trigger('click')
    expect(w.find('.barra').text()).toContain('120 scelte')
    expect(w.find('.tutte').text()).toContain('Scelte tutte le 120 anomalie che rispondono ai filtri.')
    expect(caselle(w).every(c => (c.element as HTMLInputElement).disabled)).toBe(true)
    await w.find('.tutte button').trigger('click')                       // annulla
    expect(w.find('.barra').exists()).toBe(false)
  })

  it('REQ-UI-35 REQ-VAL-G9 anteprima per tipo, poi conferma con la motivazione', async () => {
    const w = await monta({ versione: 7 })
    await w.find('.intestazione input').setValue(true)
    post.mockResolvedValueOnce(ANTEPRIMA)
    await bottone(w.find('.barra'), 'Escludi').trigger('click'); await flushPromises()
    expect(post).toHaveBeenCalledWith('anomalie/selezione/', { ids: [1, 2, 3, 4, 5], decision: 'rifiutare', prova: true })
    const anteprima = w.find('.anteprima')
    expect(anteprima.text()).toContain('Escludi su 5 anomalie')
    expect(anteprima.text()).toContain('4 schede: la scheda non conta più in reti')
    expect(anteprima.text()).toContain('1 saltate, perché questa scelta non vale per loro: 1 coppie di schede')
    expect(bottone(anteprima, 'Conferma').attributes('aria-disabled')).toBe('true')
    await anteprima.find('input').setValue('omonimi')
    post.mockResolvedValueOnce({ ...ANTEPRIMA, prova: false, fatte: 4 })
    await anteprima.trigger('submit'); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('anomalie/selezione/', { ids: [1, 2, 3, 4, 5], decision: 'rifiutare', reason: 'omonimi' })
    expect(w.find('.ok').text()).toBe('4 anomalie decise «escludi»; 1 saltate, perché questa scelta non vale per loro.')
    expect(w.find('.barra').exists()).toBe(false)
    expect(w.emitted('cambiate')).toHaveLength(1)
  })

  it('REQ-UI-35 tutte quelle dei filtri: si mandano i filtri; tante vanno in coda', async () => {
    const w = await monta({ gruppo: 5, versione: 3 })
    expect(get).toHaveBeenCalledWith('anomalie/', expect.objectContaining({ gruppo: 5, in_uso: 'true' }))
    await w.find('.intestazione input').setValue(true)
    await w.find('.tutte button').trigger('click')
    post.mockResolvedValueOnce({ ...ANTEPRIMA, totale: 120, stima: true, saltate: 0, saltate_per_tipo: [] })
    await bottone(w.find('.barra'), 'Va bene').trigger('click'); await flushPromises()
    const [, corpo] = post.mock.calls.at(-1)!
    expect(corpo.filtri).toEqual({ in_uso: 'true', gruppo: 5, decision_status: 'automatica, non rivista', attiva: 'true' })
    expect(corpo).not.toHaveProperty('ids')
    expect(w.find('.anteprima').text()).toContain('(stima da un campione)')
    await w.find('.anteprima input').setValue('vanno bene')
    post.mockResolvedValueOnce({ task: 't1', totale: 120, in_coda: true })
    await w.find('.anteprima').trigger('submit'); await flushPromises()
    expect(w.find('.ok').text()).toBe('120 anomalie in coda: si segue tra le attività in corso.')
    expect(w.find('a[href="/amministrazione?scheda=attivita"]').exists()).toBe(true)
  })

  it('REQ-UI-35 nessuna ammette la scelta: niente conferma; errori mostrati; togli la scelta', async () => {
    const w = await monta()
    await caselle(w)[0].trigger('click')
    post.mockResolvedValueOnce({ ...ANTEPRIMA, per_tipo: [], saltate: 1 }).mockRejectedValueOnce(new Error('troppe'))
    await bottone(w.find('.barra'), 'Unire').trigger('click'); await flushPromises()
    expect(w.find('.anteprima').text()).toContain('Nessuna delle anomalie scelte ammette questa scelta.')
    expect(bottone(w.find('.anteprima'), 'Conferma')).toBeUndefined()
    await w.find('.anteprima button[aria-label="Annulla"]').trigger('click')
    expect(w.find('.anteprima').exists()).toBe(false)
    await bottone(w.find('.barra'), 'Escludi').trigger('click'); await flushPromises()
    expect(w.find('[role=alert]').text()).toBe('troppe')
    await w.find('.barra button[aria-label="Togli la scelta"]').trigger('click')
    expect(w.find('.barra').exists()).toBe(false)
  })

  it('REQ-UI-35 cambiare i filtri svuota la scelta; pagine successive', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ json: () => Promise.resolve({ count: 120, next: null, previous: '/x', results: [riga(9)] }) })
    vi.stubGlobal('fetch', fetchMock)
    const w = await monta()
    await caselle(w)[0].trigger('click')
    await w.findAll('select')[0].setValue('alta'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', expect.objectContaining({ severity: 'alta' }))
    expect(w.find('.barra').exists()).toBe(false)
    await w.find('button[aria-label="Anomalie successive"]').trigger('click'); await flushPromises()
    expect(fetchMock).toHaveBeenCalledWith('/api/anomalie/?page=2', { credentials: 'same-origin' })
    expect(w.text()).toContain('anomalia 9')
    vi.unstubAllGlobals()
  })

  it('REQ-UI-35 REQ-VAL-G5 chi ha un account segnala per tutte; senza permessi niente caselle', async () => {
    const w = await monta({ puoDecidere: false, puoSegnalare: true })
    await caselle(w)[0].trigger('click')
    expect(w.find('.barra').text()).toContain('Segnala per tutte:')
    post.mockResolvedValueOnce({ ...ANTEPRIMA, azione: 'segnala' }).mockResolvedValueOnce({ ...ANTEPRIMA, azione: 'segnala', fatte: 1, saltate: 0 })
    await bottone(w.find('.barra'), 'Va bene').trigger('click'); await flushPromises()
    expect(w.find('.anteprima').text()).toContain('Decide un amministratore')
    await w.find('.anteprima input').setValue('giuste')
    await w.find('.anteprima').trigger('submit'); await flushPromises()
    expect(w.find('.ok').text()).toBe('1 anomalie segnalate «escludi».')
    const anonimo = await monta({ puoDecidere: false, puoSegnalare: false })
    expect(anonimo.findAll('li.anomalia input.casella')).toHaveLength(0)
    expect(anonimo.find('.intestazione input').exists()).toBe(false)
  })
})

describe('Per regola', () => {
  it('REQ-UI-35 gruppi con esempio, un gruppo intero scelto, aperto per rivederlo, anteprima con le regole', async () => {
    const w = await monta({ versione: 7 })
    await bottone(w, 'Per regola').trigger('click'); await flushPromises()
    expect(get).toHaveBeenCalledWith('anomalie/gruppi/', expect.objectContaining({ version: 7 }))
    expect(w.text()).toContain('130 anomalie in 2 gruppi per regola e gravità')
    const righe = w.findAll('table.gruppi tbody tr')
    expect(righe[0].text()).toContain('omonimi')
    expect(righe[0].text()).toContain('es. omonimo Ugo')
    expect(righe[1].text()).toContain('30 (20 da rivedere)')
    expect(righe[1].text()).toContain('intera base')
    await righe[0].find('input').setValue(true)
    expect(w.find('.barra').text()).toContain('100 scelte')
    await righe[0].find('button').trigger('click'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', expect.objectContaining({ rule: 'omonimi', severity: 'media', version: 7 }))
    const dentro = w.findAll('tr.dentro li.anomalia input.casella')
    expect(dentro).toHaveLength(2)
    expect(dentro.every(c => (c.element as HTMLInputElement).checked && (c.element as HTMLInputElement).disabled)).toBe(true)
    post.mockResolvedValueOnce(ANTEPRIMA)
    await bottone(w.find('.barra'), 'Escludi').trigger('click'); await flushPromises()
    expect(post.mock.calls.at(-1)![1]).toEqual({ ids: [], filtri: { version: 7, decision_status: 'automatica, non rivista', attiva: 'true',
      regole: ['omonimi'], severity: 'media' }, decision: 'rifiutare', prova: true })
    await w.find('table.gruppi thead input').setValue(true)              // tutti i gruppi
    expect(w.find('.barra').text()).toContain('130 scelte')
    post.mockResolvedValueOnce(ANTEPRIMA)
    await bottone(w.find('.barra'), 'Escludi').trigger('click'); await flushPromises()
    expect(post.mock.calls.at(-1)![1].filtri.regole).toEqual(['omonimi', 'schema'])
    expect(post.mock.calls.at(-1)![1].filtri).not.toHaveProperty('severity')        // due gravità: si mandano le regole
    await righe[0].find('button').trigger('click')                       // richiude
    expect(w.find('tr.dentro').exists()).toBe(false)
  })

  it('REQ-UI-35 righe scelte dentro un gruppo aperto, pagine del gruppo, decisione su una riga', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ json: () => Promise.resolve({ count: 2, next: null, previous: '/y', results: [riga(43)] }) })
    vi.stubGlobal('fetch', fetchMock)
    get.mockImplementation(async (p: string, q: Record<string, unknown> = {}) => p === 'anomalie/gruppi/' ? GRUPPI
      : { count: 2, next: q.rule ? '/api/anomalie/?rule=omonimi&page=2' : null, previous: null, results: [riga(41), riga(42)] })
    const w = await monta()
    await bottone(w, 'Per regola').trigger('click'); await flushPromises()
    await w.findAll('table.gruppi tbody tr')[0].find('button').trigger('click'); await flushPromises()
    await w.findAll('tr.dentro li.anomalia input.casella')[1].trigger('click')
    expect(w.find('.barra').text()).toContain('1 scelte')
    await w.find('tr.dentro li.anomalia .messaggio').trigger('click')
    post.mockResolvedValueOnce({ ...riga(41), decision: 'accettare', decision_status: 'rivista', decisa_da: 'admin', reason: 'ok' })
    await bottone(w.find('tr.dentro li.anomalia'), 'Va bene').trigger('click')
    await w.find('tr.dentro .conferma input').setValue('ok')
    await w.find('tr.dentro .conferma').trigger('submit'); await flushPromises()
    expect(w.find('tr.dentro li.anomalia .stato').text()).toBe('Va bene')
    expect(w.emitted('cambiate')).toHaveLength(1)
    await w.find('button[aria-label="Successive nel gruppo"]').trigger('click'); await flushPromises()
    expect(fetchMock).toHaveBeenCalledWith('/api/anomalie/?rule=omonimi&page=2', { credentials: 'same-origin' })
    expect(w.find('tr.dentro').text()).toContain('anomalia 43')
    vi.unstubAllGlobals()
  })
})

describe('Rinviare (REQ-VAL-D7)', () => {
  it('REQ-VAL-D7 le rinviate si ritrovano con il loro stato, e «Rinvia» si propone per tutte le scelte', async () => {
    const w = await monta()
    const stato = w.findAll('select')[1]
    await stato.setValue('rinviate')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', { in_uso: 'true', decision_status: 'rivista', decision: 'rinviare' })
    await caselle(w)[0].trigger('click')
    post.mockResolvedValueOnce({ ...ANTEPRIMA, etichetta: 'rinvia' })
    await bottone(w, 'Rinvia').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('anomalie/selezione/', { ids: [1], decision: 'rinviare', prova: true })
  })

  it('REQ-VAL-D7 dopo «va bene» dice quali anomalie trattengono ancora il dato', async () => {
    const w = await monta()
    await w.find('li.anomalia .messaggio').trigger('click')
    await bottone(w, 'Va bene').trigger('click')
    await w.find('form.conferma input').setValue('torna')
    post.mockResolvedValueOnce({ ...RIGHE[0], decision: 'accettare', decision_status: 'rivista',
      effetto: { tipo: 'documento', ids: [9], cambiati: 0, trattenuto_da: ['A7', 'A9'] } })
    await w.find('form.conferma').trigger('submit')
    await flushPromises()
    expect(w.find('.trattenuto').text()).toBe('Il dato resta fuori dalle reti: lo trattengono ancora le anomalie A7, A9.')
  })
})

describe('Adattare e tenere entrambi (REQ-VAL-D1)', () => {
  it('REQ-VAL-D1 si propongono per tutte le scelte, con l\'anteprima dell\'effetto', async () => {
    const w = await monta()
    await caselle(w)[0].trigger('click')
    for (const [testo, decision] of [['Adattare', 'adattare'], ['Tenere entrambi', 'tenere entrambi']]) {
      post.mockResolvedValueOnce({ ...ANTEPRIMA, etichetta: decision, per_tipo: [{ tipo: 'coppia', n: 1, effetto: 'le schede cambiano' }] })
      await bottone(w.find('.barra'), testo).trigger('click')
      await flushPromises()
      expect(post).toHaveBeenLastCalledWith('anomalie/selezione/', { ids: [1], decision, prova: true })
      expect(w.find('.anteprima').text()).toContain('coppie di schede: le schede cambiano')
    }
  })

  it('REQ-VAL-D1 su una riga compaiono con le altre scelte e mandano la decisione', async () => {
    const scelte = ['accettare', 'adattare', 'tenere entrambi'].map(x => ({ decisione: x, etichetta: x, effetto: `effetto di ${x}` }))
    get.mockResolvedValue({ count: 1, next: null, previous: null, results: [riga(1, { scelte })] })
    const w = await monta()
    await w.find('li.anomalia .messaggio').trigger('click')
    expect(w.findAll('li.anomalia button.scelta').map(b => b.text())).toEqual(['Va bene', 'Adattare', 'Tenere entrambi'])
    await bottone(w.find('li.anomalia'), 'Tenere entrambi').trigger('click')
    expect(w.find('.effetto').text()).toContain('effetto di tenere entrambi')
    await w.find('form.conferma input').setValue('sono due')
    post.mockResolvedValueOnce(riga(1, { scelte, decision: 'tenere entrambi', decision_status: 'rivista' }))
    await w.find('form.conferma').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('anomalie/1/decide/', { decision: 'tenere entrambi', reason: 'sono due' })
    expect(w.find('li.anomalia .stato').text()).toBe('Tenere entrambi')
  })
})
