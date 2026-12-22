// Attività in corso (REQ-UI-29): contatore accanto alla campanella, elenco con i dettagli, pulsanti che aspettano la fine.
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import type { Attivita } from '../src/api'
import * as att from '../src/attivita'
import AttivitaInCorso from '../src/components/AttivitaInCorso.vue'
import CatalogoEdizioni from '../src/components/CatalogoEdizioni.vue'
import ControlRuns from '../src/components/ControlRuns.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import { routes } from './aiuti'
import { createMemoryHistory, createRouter } from 'vue-router'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const adesso = new Date().toISOString()
function a(over: Partial<Attivita>): Attivita {
  return { id: 1, tipo: 'importazione', titolo: 'Importazione di «Vol. IV»', oggetto: 'edizione:1', collegamento: '/amministrazione?scheda=edizioni',
    stato: 'in corso', esito: '', avviata_da: 'admin', task_id: 't1', creata_il: adesso, iniziata_il: adesso, finita_il: null,
    senza_notizie: false, ...over }
}
/** Risposte dell'API: l'elenco delle attività cambia tra una chiamata e l'altra. */
let elenco: Attivita[] = []
let singola: Attivita[] = []
function api_(altro: Record<string, unknown> = {}) {
  get.mockImplementation(async (path: string, p?: Record<string, string>) => {
    if (path === 'attivita/') {
      if (p?.task) return { attivita: singola.filter(x => x.task_id === p.task) }
      return { in_corso: elenco.filter(att.vive).length, attivita: structuredClone(elenco) }
    }
    if (path in altro) return structuredClone(altro[path])
    throw new Error(`404 – ${path}`)
  })
}
beforeEach(() => { get.mockReset(); post.mockReset(); elenco = []; singola = []; att.fermaAttivita() })
afterEach(() => { att.fermaAttivita(); azzeraSessione(); vi.useRealTimers() })

describe('stato delle attività', () => {
  it('REQ-UI-29 conta quelle vive, segue un lavoro e avvisa quando finisce, anche fuori dall\'elenco', async () => {
    api_()
    elenco = [a({}), a({ id: 2, task_id: 't2', stato: 'in coda', oggetto: 'catalogo' }), a({ id: 3, task_id: 't3', senza_notizie: true })]
    await att.aggiornaAttivita()
    expect(att.inCorso.value).toBe(2)
    expect(att.vivaPer('edizione:1')?.id).toBe(1)
    expect(att.vivaPer('edizione:9')).toBeUndefined()
    const finite: Attivita[] = []
    att.segui('t1', x => finite.push(x))
    att.segui('t9', x => finite.push(x))
    await flushPromises()
    expect(finite).toEqual([])
    elenco = [a({ stato: 'finita', esito: 'Nuova versione 9', finita_il: adesso })]
    singola = [a({ id: 9, task_id: 't9', stato: 'errore', esito: 'OSError: rete' })]
    await att.aggiornaAttivita()
    expect(finite.map(x => [x.task_id, x.stato])).toEqual([['t1', 'finita'], ['t9', 'errore']])
    await att.aggiornaAttivita()
    expect(finite).toHaveLength(2)                                       // si avvisa una volta sola
    get.mockRejectedValueOnce(new Error('rete'))
    await att.aggiornaAttivita()                                          // un errore di rete non rompe nulla
    expect(att.attivita.value).toHaveLength(1)
  })

  it('REQ-UI-29 si controlla spesso mentre qualcosa gira, di rado altrimenti, e si ferma uscendo', async () => {
    vi.useFakeTimers()
    api_()
    elenco = [a({})]
    att.avviaAttivita()
    att.avviaAttivita()                                                   // una volta sola
    await vi.advanceTimersByTimeAsync(0)
    const prima = get.mock.calls.length
    await vi.advanceTimersByTimeAsync(att.VELOCE_MS)
    expect(get.mock.calls.length).toBe(prima + 1)
    elenco = []
    await vi.advanceTimersByTimeAsync(att.VELOCE_MS)
    const dopo = get.mock.calls.length
    await vi.advanceTimersByTimeAsync(att.VELOCE_MS * 2)
    expect(get.mock.calls.length).toBe(dopo)                              // nulla in corso: si aspetta di più
    await vi.advanceTimersByTimeAsync(att.LENTO_MS)
    expect(get.mock.calls.length).toBe(dopo + 1)
    att.fermaAttivita()
    await vi.advanceTimersByTimeAsync(att.LENTO_MS * 2)
    expect(get.mock.calls.length).toBe(dopo + 1)
    expect(att.attivita.value).toEqual([])
  })

  it('REQ-UI-29 durata in secondi, minuti e ore', () => {
    const t = Date.parse('2026-12-15T10:00:00Z')
    expect(att.durata({ creata_il: '2026-12-15T09:59:48Z', iniziata_il: null, finita_il: null }, t)).toBe('12 s')
    expect(att.durata({ creata_il: '2026-12-15T09:00:00Z', iniziata_il: '2026-12-15T09:57:00Z', finita_il: null }, t)).toBe('3 min')
    expect(att.durata({ creata_il: '', iniziata_il: '2026-12-15T07:30:00Z', finita_il: '2026-12-15T09:00:00Z' }, t)).toBe('1 h 30 min')
    expect(att.durata({ creata_il: '2026-12-15T10:00:05Z', iniziata_il: null, finita_il: null }, t)).toBe('0 s')
  })
})

describe('icona e pannello', () => {
  async function monta() {
    const router = createRouter({ history: createMemoryHistory(), routes })
    await router.push('/')
    const w = mount(AttivitaInCorso, { global: { plugins: [router] }, attachTo: document.body })
    return { w, router }
  }

  it('REQ-UI-29 numero delle attività in corso; pannello con dettagli, collegamenti, Esc e clic fuori', async () => {
    api_()
    elenco = [a({}), a({ id: 2, task_id: 't2', stato: 'in coda', avviata_da: null, titolo: 'Controlli su tutta la base', collegamento: '/revisione' }),
      a({ id: 3, task_id: 't3', stato: 'errore', esito: 'OSError: portale irraggiungibile', finita_il: adesso }),
      a({ id: 4, task_id: 't4', senza_notizie: true, titolo: 'Vecchia', collegamento: '' }),
      a({ id: 5, task_id: 't5', stato: 'finita', esito: 'Nuova versione 3', finita_il: adesso })]
    await att.aggiornaAttivita()
    const { w, router } = await monta()
    const icona = w.find('button.icona')
    expect(icona.attributes('aria-label')).toBe('Attività in corso: 2')
    expect(w.find('.contatore').text()).toBe('2')
    expect(w.find('.gira').exists()).toBe(true)
    await icona.trigger('click')
    await flushPromises()
    const voci = w.findAll('li')
    expect(voci.map(v => v.classes()[0])).toEqual(['corso', 'coda', 'errore', 'muto', 'ok'])
    expect(voci[0].text()).toContain('in corso')
    expect(voci[0].text()).toContain('admin')
    expect(voci[1].text()).toContain('automatica')
    expect(voci[1].text()).not.toContain(' s ·')                        // in coda: niente durata
    expect(voci[2].text()).toContain('portale irraggiungibile')
    expect(voci[3].text()).toContain('probabilmente si è interrotta')
    expect(voci[3].find('button').attributes('disabled')).toBeDefined()
    expect(w.find('[role=status]').text()).toBe('2 in corso')
    await voci[1].find('button').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/revisione')
    expect(w.find('.pannello').exists()).toBe(false)
    await icona.trigger('click'); await flushPromises()
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); await flushPromises()
    expect(w.find('.pannello').exists()).toBe(false)
    await icona.trigger('click'); await flushPromises()
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'a' }))
    document.body.click(); await flushPromises()
    expect(w.find('.pannello').exists()).toBe(false)
    await icona.trigger('click'); await flushPromises()
    await icona.trigger('click')                                          // un secondo clic chiude
    expect(w.find('.pannello').exists()).toBe(false)
    w.unmount()
  })

  it('REQ-UI-29 nulla in corso: si può passare ad altro', async () => {
    api_()
    const { w } = await monta()
    expect(w.find('button.icona').attributes('aria-label')).toBe('Attività: nulla in corso')
    expect(w.find('.contatore').exists()).toBe(false)
    await w.find('button.icona').trigger('click'); await flushPromises()
    expect(w.find('[role=status]').text()).toContain('puoi passare ad altre operazioni')
    expect(w.find('.vuoto').text()).toContain('Nessuna attività registrata')
    w.unmount()
  })
})

describe('i pulsanti aspettano la fine del lavoro', () => {
  const edizione = { id: 1, portale: 'mezzogiorno-medievale', codice: 'ra04', titolo: 'Vol. IV', url: 'https://x', gruppo: '', curatori: '',
    periodo: '', consistenza: '', doi: '', dimensione: '', note: '', tipo: 'documentaria', presente: true, fonte: null, fonte_slug: null,
    versioni: 0, segui: false, controllata_il: null, esito: '' }

  it('REQ-UI-29 importazione in coda: il pulsante resta in attesa e alla fine dice com\'è andata', async () => {
    api_({ 'catalogo/': [edizione], 'fonti/versioni-in-uso/': [] })
    const w = mount(CatalogoEdizioni)
    await flushPromises()
    post.mockResolvedValueOnce({ task: 't1' })
    const bottone = () => w.find('.primaria')
    await bottone().trigger('click')
    await flushPromises()
    expect(w.find('p.ok').text()).toContain('Il pulsante resta in attesa')
    expect(bottone().attributes('disabled')).toBeDefined()
    expect(bottone().attributes('aria-label')).toBe('«Vol. IV»: importazione in coda')
    expect(w.find('.lavoro').text()).toBe('Importazione in coda…')
    elenco = [a({})]                                                       // il worker la prende
    await att.aggiornaAttivita()
    expect(w.find('.lavoro').text()).toMatch(/^Importazione in corso da \d+ s…$/)
    elenco = [a({ stato: 'finita', esito: 'Nuova versione 9', finita_il: adesso })]
    await att.aggiornaAttivita(); await flushPromises()
    expect(w.find('p.ok').text()).toBe('«Vol. IV»: Nuova versione 9.')
    expect(bottone().attributes('disabled')).toBeUndefined()
    expect(w.find('.lavoro').exists()).toBe(false)
    // errore
    post.mockResolvedValueOnce({ task: 't2' })
    await bottone().trigger('click'); await flushPromises()
    elenco = [a({ task_id: 't2', stato: 'errore', esito: 'OSError: portale irraggiungibile', finita_il: adesso })]
    await att.aggiornaAttivita(); await flushPromises()
    expect(w.find('p.error').text()).toBe('«Vol. IV»: OSError: portale irraggiungibile')
    // catalogo in coda, e finito senza esito scritto
    post.mockResolvedValueOnce({ task: 't3' })
    await w.find('.aggiorna').trigger('click'); await flushPromises()
    expect(w.find('.aggiorna').text()).toBe('Aggiornamento in coda…')
    elenco = [a({ task_id: 't3', oggetto: 'catalogo', stato: 'finita', finita_il: adesso })]
    await att.aggiornaAttivita(); await flushPromises()
    expect(w.find('p.ok').text()).toBe('Aggiornamento del catalogo: fatto.')
    post.mockResolvedValueOnce({ task: 't4' })
    await bottone().trigger('click'); await flushPromises()
    elenco = [a({ task_id: 't4', stato: 'errore', esito: '', finita_il: adesso })]
    await att.aggiornaAttivita(); await flushPromises()
    expect(w.find('p.error').text()).toBe('«Vol. IV»: il lavoro non è riuscito')
  })

  it('REQ-UI-29 un\'importazione avviata da un altro amministratore tiene occupato il pulsante', async () => {
    api_({ 'catalogo/': [edizione] })
    elenco = [a({ avviata_da: 'collega' }), a({ id: 2, task_id: 'c', oggetto: 'catalogo', stato: 'in coda' })]
    await att.aggiornaAttivita()
    const w = mount(CatalogoEdizioni)
    await flushPromises()
    expect(w.find('.primaria').attributes('disabled')).toBeDefined()
    expect(w.find('.primaria').attributes('title')).toMatch(/^Importazione in corso da/)
    expect(w.find('.aggiorna').text()).toBe('Aggiornamento in coda…')
  })

  it('REQ-UI-29 i controlli in coda tengono «In corso…» fino alla fine', async () => {
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    api_({ 'controlli/': { count: 0, next: null, previous: null, results: [] } })
    const w = mount(ControlRuns)
    await flushPromises()
    post.mockResolvedValueOnce({ task: 'k1' })
    await w.find('button').trigger('click'); await flushPromises()
    expect(w.find('button').text()).toContain('In corso')
    elenco = [a({ task_id: 'k1', stato: 'errore', esito: 'Errore nei controlli', finita_il: adesso })]
    await att.aggiornaAttivita(); await flushPromises()
    expect(w.find('button').text()).toContain('Riesegui')
    expect(w.find('.error').text()).toBe('Errore nei controlli')
    expect(w.emitted('updated')).toHaveLength(1)
    post.mockResolvedValueOnce({ task: 'k2' })
    await w.find('button').trigger('click'); await flushPromises()
    elenco = [a({ task_id: 'k2', stato: 'finita', finita_il: adesso })]
    await att.aggiornaAttivita(); await flushPromises()
    expect(w.emitted('updated')).toHaveLength(2)
  })
})
