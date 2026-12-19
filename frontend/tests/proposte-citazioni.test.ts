// Proposte sulla marcatura dei passi (REQ-MOD-13) e numero delle proposte da decidere nel menu e nelle schede di
// Amministrazione (REQ-UI-32).
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import ProponiCitazione from '../src/components/ProponiCitazione.vue'
import ProposteCitazioni from '../src/components/ProposteCitazioni.vue'
import * as pr from '../src/proposte'
import { azzeraSessione, sessione } from '../src/sessione'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import LettoreView from '../src/views/LettoreView.vue'
import SchedaView from '../src/views/SchedaView.vue'
import { monta, routes } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const elimina = api.elimina as unknown as ReturnType<typeof vi.fn>
const ADMIN = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
const STUDIOSO = { autenticato: true, utente: 'studioso', amministratore: false, accesso_riservato: false }
const attesa = (ms = 300) => new Promise(r => setTimeout(r, ms))

const SEGMENTO = { id: 5, text: 'Tunc Federicus Lancee comes venit Luceriam.', mentions: [
  { id: 40, start: 5, end: 14, surface: 'Federicus', entity: 3, kind: 'person', label: 'Federico', provenance: 'prov-edition', cert: 'high' },
] }
const LANCIA: api.Entity = { id: 8, kind: 'person', label: 'Federico Lancia', attrs: {}, latitude: null, longitude: null,
  provisional: false, merged_into: null, external_ids: [], mention_count: 12 }
const PROPOSTA: api.PropostaCitazione = {
  id: 31, autore_nome: 'studioso', mia: true, versione: 7, fonte: 'Pseudo-Iamsilla, Historia', documento: 1, documento_xml_id: 'book 1',
  segmento: 5, start: 5, end: 21, testo: 'Federicus Lancee', contesto: { prima: 'Tunc ', testo: 'Federicus Lancee', dopo: ' comes venit' },
  entita: 8, entita_scheda: { id: 8, label: 'Federico Lancia', kind: 'person' }, nuova_label: '', nuova_kind: '',
  prima: [{ id: 40, start: 5, end: 14, surface: 'Federicus', entita: 3, label: 'Federico', kind: 'person', provenance: 'prov-edition' }],
  avvisi: [{ codice: 'sostituisce', livello: 'info', messaggio: 'Prende il posto di «Federicus» → Federico.' }],
  nota: 'il cognome è nel testo', stato: 'in attesa', motivazione: '', sostituite: [], menzione_creata: null,
  decisa_da_nome: null, decisa_il: null, creata_il: '2026-12-18T10:00:00Z',
}
const pagina = <T>(r: T[]) => ({ count: r.length, next: null, previous: null, results: r })

beforeEach(() => {
  get.mockReset(); post.mockReset(); elimina.mockReset(); azzeraSessione(); pr.fermaDaDecidere()
  sessione.value = { ...ADMIN }
  get.mockImplementation(async (path: string) => {
    if (path === 'proposte-citazioni/') return pagina([structuredClone(PROPOSTA)])
    if (path === 'entita/') return pagina([LANCIA])
    if (path === 'proposte/da-decidere/') return { schede: 2, citazioni: 3, date: 0, totale: 5 }
    if (path === 'sessione/') return { ...sessione.value }
    if (path === 'versioni/7/testo/') return structuredClone(d.testo)
    if (path === 'versioni/7/indice/') return structuredClone(d.indice)
    if (path === 'notifiche/conteggio/') return { non_lette: 0 }
    if (path === 'date-nel-testo/') return pagina([])
    if (['proposte/', 'decisioni/'].includes(path)) return []
    throw new Error(`404 – ${path}`)
  })
})
afterEach(() => { vi.useRealTimers(); pr.fermaDaDecidere() })

describe('Proporre una marcatura (REQ-MOD-13)', () => {
  const proponi = (props: Record<string, unknown> = {}) =>
    monta(ProponiCitazione, { segmento: SEGMENTO, start: 5, end: 14, menzione: SEGMENTO.mentions[0], ...props })
  const bottone = (w: { findAll: (s: string) => { text: () => string }[] }, t: string) =>
    (w.findAll('button') as unknown as import('@vue/test-utils').DOMWrapper<HTMLButtonElement>[]).find(b => b.text() === t)!

  it('REQ-MOD-13 il tratto si allarga e si stringe di una parola; si sceglie la scheda e si vede che cosa cambierebbe', async () => {
    post.mockImplementation(async (_p: string, c: Record<string, unknown>) => c.anteprima
      ? { start: c.start, end: c.end, testo: 'Federicus Lancee', prima: PROPOSTA.prima, entita: PROPOSTA.entita_scheda, nuova: null, avvisi: PROPOSTA.avvisi }
      : { ...PROPOSTA })
    const { wrapper } = await proponi()
    expect(wrapper.find('mark').text()).toBe('Federicus')
    expect(wrapper.text()).toContain('Ora: «Federicus» → Federico (persona)')
    await wrapper.find('[aria-label="Una parola in più dopo"]').trigger('click')
    expect(wrapper.find('mark').text()).toBe('Federicus Lancee')
    await wrapper.find('[aria-label="Una parola in più prima"]').trigger('click')
    expect(wrapper.find('mark').text()).toBe('Tunc Federicus Lancee')
    await wrapper.find('[aria-label="Una parola in meno all\'inizio"]').trigger('click')
    expect(wrapper.find('mark').text()).toBe('Federicus Lancee')

    // un passo alla volta: la ricerca della scheda non c'è finché il tratto non è deciso
    expect(wrapper.find('input[aria-label="Cerca la scheda"]').exists()).toBe(false)
    expect(wrapper.find('[aria-current="step"]').text()).toBe('1. Il tratto')
    await bottone(wrapper, 'Avanti: la scheda').trigger('click')
    expect(wrapper.find('[aria-current="step"]').text()).toBe('2. La scheda')
    expect(wrapper.find('.riassunto mark').text()).toBe('Federicus Lancee')
    expect(wrapper.find('[aria-label="Una parola in più dopo"]').exists()).toBe(false)
    expect(wrapper.find('textarea').exists()).toBe(false)

    await wrapper.find('input[aria-label="Cerca la scheda"]').setValue('Federico Lancia')
    await attesa(); await flushPromises()
    expect(get).toHaveBeenCalledWith('entita/', { q: 'Federico Lancia' })
    expect(bottone(wrapper, 'Avanti: controlla e invia').attributes('disabled')).toBeDefined()   // prima si sceglie la scheda
    await wrapper.find('.trovate button').trigger('click')
    expect(wrapper.find('.trovate button').attributes('aria-pressed')).toBe('true')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('proposte-citazioni/', { segmento: 5, start: 5, end: 21, menzione: 40, entita: 8, anteprima: true })
    await bottone(wrapper, 'Avanti: controlla e invia').trigger('click')
    expect(wrapper.find('.riassunto').text()).toContain('Federicus Lancee → Federico Lancia')
    expect(wrapper.find('.riassunto').text()).toContain('(persona)')
    expect(wrapper.find('.avvisi').text()).toContain('Prende il posto di «Federicus»')

    // si torna indietro dal percorso o con «Indietro», e le scelte restano
    await bottone(wrapper, '1. Il tratto').trigger('click')
    expect(wrapper.find('mark').text()).toBe('Federicus Lancee')
    await bottone(wrapper, 'Avanti: la scheda').trigger('click')
    expect(wrapper.find('.trovate button').attributes('aria-pressed')).toBe('true')
    await bottone(wrapper, 'Indietro').trigger('click')
    expect(wrapper.find('[aria-current="step"]').text()).toBe('1. Il tratto')
    await bottone(wrapper, 'Avanti: la scheda').trigger('click')
    await bottone(wrapper, 'Avanti: controlla e invia').trigger('click')

    const invia = () => bottone(wrapper, 'Invia la proposta')
    await wrapper.find('textarea').setValue('il cognome è nel testo')
    await invia().trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('proposte-citazioni/', { segmento: 5, start: 5, end: 21, menzione: 40, entita: 8, nota: 'il cognome è nel testo' })
    expect(wrapper.find('[role="status"]').text()).toContain('Proposta inviata: «Federicus Lancee» → Federico Lancia')
    expect(wrapper.emitted('inviata')).toHaveLength(1)
  })

  it('REQ-MOD-13 una scheda nuova, di qualunque tipo; l\'errore del server si legge e blocca l\'invio', async () => {
    post.mockImplementation(async (_p: string, c: Record<string, unknown>) => {
      if ((c.nuova as { kind: string }).kind === 'place') throw new Error('400 – «Federicus» è già marcato così')
      return { start: 5, end: 14, testo: 'Federicus', prima: [], entita: null, nuova: c.nuova,
        avvisi: [{ codice: 'tipo', livello: 'info', messaggio: 'Il tratto passa a una scheda di tipo gruppo.' }] }
    })
    const { wrapper } = await proponi({ menzione: null })
    await bottone(wrapper, 'Avanti: la scheda').trigger('click')
    await wrapper.find('input[value="nuova"]').setValue(true)
    expect(bottone(wrapper, 'Avanti: controlla e invia').attributes('disabled')).toBeDefined()  // manca il nome
    await wrapper.find('.nuova input').setValue('Lancia')
    await wrapper.find('.nuova select').setValue('group')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('proposte-citazioni/', { segmento: 5, start: 5, end: 14, menzione: null, nuova: { label: 'Lancia', kind: 'group' }, anteprima: true })
    expect([...wrapper.findAll('.nuova option')].map(o => o.text())).toContain('istituzione')
    await bottone(wrapper, 'Avanti: controlla e invia').trigger('click')
    expect(wrapper.find('.riassunto').text()).toContain('(gruppo, nuova)')
    expect(wrapper.find('.avvisi').text()).toContain('tipo gruppo')
    await bottone(wrapper, 'Indietro').trigger('click')
    await wrapper.find('.nuova select').setValue('place')
    await flushPromises()
    await bottone(wrapper, 'Avanti: controlla e invia').trigger('click')
    expect(wrapper.find('[role="alert"]').text()).toContain('è già marcato così')
    expect(bottone(wrapper, 'Invia la proposta').attributes('disabled')).toBeDefined()
    await bottone(wrapper, '1. Il tratto').trigger('click')
    await bottone(wrapper, 'Annulla').trigger('click')
    expect(wrapper.emitted('chiudi')).toHaveLength(1)
  })

  it('REQ-MOD-13 dal Lettore: da una menzione o da un tratto selezionato; senza accesso si invita ad accedere', async () => {
    const { wrapper } = await monta(LettoreView, { version: '7' }, '/lettore/7')
    expect(wrapper.text()).toContain('seleziona il tratto nel testo')
    await wrapper.find('article span.m-person').trigger('click')
    await wrapper.findAll('aside button').find(b => b.text() === 'Proponi una correzione')!.trigger('click')
    expect(wrapper.find('aside .proponi mark').text()).toBe('Manfredus')
    expect(wrapper.find('aside h2').exists()).toBe(false)                       // mentre si propone, il pannello mostra solo il modulo
    expect(wrapper.findAll('aside button').some(b => b.text() === 'Proponi una correzione')).toBe(false)
    await wrapper.find('aside .proponi').findAll('button').find(b => b.text() === 'Annulla')!.trigger('click')
    expect(wrapper.find('aside .proponi').exists()).toBe(false)
    expect(wrapper.find('aside h2').text()).toBe('Manfredus')                  // chiuso il modulo, torna la menzione
    // sul telefono il pannello con qualcosa da mostrare diventa un foglio in basso, che si chiude
    expect(wrapper.find('aside').classes()).toContain('foglio')
    await wrapper.find('aside button[aria-label="Chiudi il pannello"]').trigger('click')
    expect(wrapper.find('aside').classes()).not.toContain('foglio')
    expect(wrapper.find('aside .chiudi-foglio').exists()).toBe(false)
    expect(wrapper.text()).toContain('Nessuna menzione selezionata.')

    // una selezione dentro il passo, da «princeps» a «venit» (la selezione vale solo nel documento)
    const ospite = document.body.appendChild(document.createElement('div'))
    ospite.appendChild(wrapper.element)
    const p = wrapper.find('p[data-segmento="1"]').element
    const testi = [...p.childNodes].flatMap(n => n.nodeType === 3 ? [n] : [...n.childNodes])
    const r = document.createRange()
    r.setStart(testi.find(n => n.textContent === 'princeps')!, 2)                 // a metà parola: si allarga alla parola intera
    const dopo = testi.find(n => n.textContent?.includes('venit'))!
    r.setEnd(dopo, dopo.textContent!.indexOf('venit') + 3)
    window.getSelection()!.removeAllRanges()
    window.getSelection()!.addRange(r)
    document.dispatchEvent(new Event('selectionchange'))
    await flushPromises()
    expect(wrapper.find('.selezionato').text()).toContain('Selezionato: «princeps venit»')
    await wrapper.find('.selezionato button').trigger('click')
    expect(wrapper.find('aside .proponi mark').text()).toBe('princeps venit')
    window.getSelection()!.removeAllRanges()
    wrapper.unmount(); ospite.remove()

    sessione.value = { ...ADMIN, autenticato: false, amministratore: false }
    get.mockImplementation(async (path: string) => path === 'sessione/' ? { ...sessione.value }
      : path === 'versioni/7/testo/' ? structuredClone(d.testo) : path === 'versioni/7/indice/' ? structuredClone(d.indice) : [])
    const anonimo = (await monta(LettoreView, { version: '7' }, '/lettore/7')).wrapper
    await anonimo.find('article span.m-person').trigger('click')
    expect(anonimo.findAll('aside button').some(b => b.text() === 'Proponi una correzione')).toBe(false)
    expect(anonimo.find('aside a[href^="/accedi"]').text()).toBe('Accedi')
  })
})

describe('Proporre una marcatura dalle menzioni della scheda (REQ-MOD-13)', () => {
  const MENZIONE: api.Menzione = { id: 40, segmento: 5, start: 5, end: 14, surface: 'Federicus', provenance: 'prov-edition', cert: 'high',
    fonte: 'Historia', fonte_id: 1, versione: 7, documento: 1, titolo: 'Libro I', data: null, testo: 'Tunc Federicus Lancee comes venit Luceriam.' }
  const VECCHIA = { ...MENZIONE, id: undefined, segmento: undefined, start: undefined, end: undefined }  // da un server più vecchio
  function rispondi(voci: api.Menzione[]) {
    const prima = get.getMockImplementation()!
    get.mockImplementation(async (path: string, p?: unknown) => {
      if (path === 'entita/11/') return { ...d.manfredi }
      if (path === 'entita/11/profilo/') return structuredClone(d.profilo)
      if (path === 'entita/11/menzioni/') return pagina(voci)
      if (path === 'segmenti/5/') return { ...structuredClone(SEGMENTO), index: 0, paragraph: 0, documento: 1, versione: 7 }
      return prima(path, p)
    })
  }

  it('REQ-MOD-13 dalla menzione si apre lo stesso modulo del Lettore, sul passo intero; uno alla volta', async () => {
    rispondi([MENZIONE, VECCHIA])
    sessione.value = { ...STUDIOSO }
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11?vista=menzioni')
    const voci = wrapper.findAll('.voce')
    expect(voci[1].find('button.correggi').exists()).toBe(false)              // senza la posizione non si propone
    await voci[0].find('button.correggi').trigger('click'); await flushPromises()
    expect(get).toHaveBeenCalledWith('segmenti/5/')
    const modulo = wrapper.find('.voce section.proponi')
    expect(modulo.find('mark').text()).toBe('Federicus')
    expect(modulo.text()).toContain('Ora: «Federicus» → Federico (persona)')
    expect(voci[0].find('button.correggi').exists()).toBe(false)              // il modulo è già aperto qui
    await modulo.find('[aria-label="Una parola in più dopo"]').trigger('click')
    expect(modulo.find('mark').text()).toBe('Federicus Lancee')                // il passo intero, non il contesto tagliato
    await modulo.findAll('button').find(b => b.text() === 'Annulla')!.trigger('click')
    expect(wrapper.find('.voce section.proponi').exists()).toBe(false)
  })

  it('REQ-MOD-13 senza accesso nessun pulsante; un errore del server si legge', async () => {
    rispondi([MENZIONE])
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11?vista=menzioni')
    expect(wrapper.find('button.correggi').exists()).toBe(true)
    sessione.value = { autenticato: false, utente: null, amministratore: false, accesso_riservato: false } as never
    await flushPromises()
    expect(wrapper.find('button.correggi').exists()).toBe(false)
    sessione.value = { ...STUDIOSO }; await flushPromises()
    get.mockImplementationOnce(async () => { throw new Error('404 – passo non trovato') })
    await wrapper.find('button.correggi').trigger('click'); await flushPromises()
    expect(wrapper.find('.error').text()).toContain('passo non trovato')
    expect(wrapper.find('.voce section.proponi').exists()).toBe(false)
  })
})

describe('Decidere le proposte sulle citazioni (REQ-MOD-13)', () => {
  it('REQ-MOD-13 l\'amministratore vede passo, marcatura di prima e proposta, e decide; «tutte» toglie il filtro', async () => {
    post.mockResolvedValue({ ...PROPOSTA, stato: 'accettata' })
    const { wrapper } = await monta(ProposteCitazioni)
    expect(get).toHaveBeenCalledWith('proposte-citazioni/', { stato: 'in attesa' })
    expect(wrapper.find('mark').text()).toBe('Federicus Lancee')
    expect(wrapper.find('.da').text()).toBe('«Federicus» Federico')
    expect(wrapper.find('.cambio a').attributes('href')).toBe('/schede/8')
    expect(wrapper.text()).toContain('studioso, ')
    expect(wrapper.text()).toContain('il cognome è nel testo')
    await wrapper.find('input[aria-label="Motivazione per la proposta «Federicus Lancee»"]').setValue('cognome esplicito')
    await wrapper.findAll('button').find(b => b.text() === 'Accetta')!.trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('proposte-citazioni/31/esito/', { esito: 'accettata', motivazione: 'cognome esplicito' })
    await wrapper.find('input[value=""]').setValue(true)
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('proposte-citazioni/', {})
  })

  it('REQ-MOD-13 chi propone non decide: vede l\'attesa o l\'esito e ritira le sue', async () => {
    sessione.value = { ...STUDIOSO }
    const { wrapper } = await monta(ProposteCitazioni)
    expect(wrapper.find('h2').text()).toBe('Le mie proposte sulle citazioni')
    expect(wrapper.findAll('button').some(b => b.text() === 'Accetta')).toBe(false)
    expect(wrapper.text()).toContain('In attesa di decisione.')
    await wrapper.findAll('button').find(b => b.text() === 'Ritira')!.trigger('click')
    await flushPromises()
    expect(elimina).toHaveBeenCalledWith('proposte-citazioni/31/')

    get.mockImplementation(async () => pagina([{ ...PROPOSTA, stato: 'rifiutata', motivazione: 'è il padre', decisa_da_nome: 'admin', decisa_il: '2026-12-18T12:00:00Z' }]))
    const deciso = (await monta(ProposteCitazioni)).wrapper
    expect(deciso.find('.esito').text()).toContain('rifiutata')
    expect(deciso.find('.esito').text()).toContain('è il padre')
  })
})

describe('Proposte da decidere nel menu (REQ-UI-32)', () => {
  it('REQ-UI-32 cifra, descrizione accessibile, controllo periodico solo con la pagina in vista', async () => {
    expect(pr.cifra(7)).toBe('7')
    expect(pr.cifra(140)).toBe('99+')
    expect(pr.descrivi({ schede: 0, citazioni: 0, date: 0, totale: 0 })).toBe('nessuna proposta da decidere')
    expect(pr.descrivi({ schede: 0, citazioni: 1, date: 0, totale: 1 })).toBe('1 proposta da decidere: 1 sulle citazioni')
    expect(pr.descrivi({ schede: 2, citazioni: 3, date: 1, totale: 6 })).toBe('6 proposte da decidere: 2 sulle schede, 3 sulle citazioni, 1 di date nel testo')

    const chiamate = () => get.mock.calls.filter(c => c[0] === 'proposte/da-decidere/').length
    await pr.aggiornaDaDecidere()                                            // senza controllo avviato non chiede nulla
    expect(chiamate()).toBe(0)
    vi.useFakeTimers()
    pr.avviaDaDecidere(); pr.avviaDaDecidere()
    await vi.advanceTimersByTimeAsync(0)
    expect(pr.daDecidere.value.totale).toBe(5)
    expect(chiamate()).toBe(1)
    await vi.advanceTimersByTimeAsync(pr.INTERVALLO_MS)
    expect(chiamate()).toBe(2)
    Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true })
    await vi.advanceTimersByTimeAsync(pr.INTERVALLO_MS)
    expect(chiamate()).toBe(2)
    Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true })
    pr.fermaDaDecidere()
    expect(pr.daDecidere.value.totale).toBe(0)
    await vi.advanceTimersByTimeAsync(pr.INTERVALLO_MS)
    expect(chiamate()).toBe(2)
  })

  it('REQ-UI-32 il numero sulla voce Amministrazione, solo per gli amministratori e solo se ce ne sono', async () => {
    const App = (await import('../src/App.vue')).default
    const router = createRouter({ history: createMemoryHistory(), routes })
    await router.push('/'); await router.isReady()
    const app = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    await flushPromises()
    const voce = () => app.findAll('nav.principale a').find(a => a.attributes('href') === '/amministrazione')!
    expect(voce().find('.contatore-voce').text()).toBe('5')
    expect(voce().attributes('aria-label')).toBe('Amministrazione: 5 proposte da decidere: 2 sulle schede, 3 sulle citazioni')
    expect(app.findAll('.contatore-voce')).toHaveLength(1)

    pr.daDecidere.value = { schede: 150, citazioni: 0, date: 0, totale: 150 }
    await flushPromises()
    expect(voce().find('.contatore-voce').text()).toBe('99+')
    pr.daDecidere.value = { schede: 0, citazioni: 0, date: 0, totale: 0 }
    await flushPromises()
    expect(voce().find('.contatore-voce').exists()).toBe(false)
    expect(voce().attributes('aria-label')).toBe('Amministrazione')

    sessione.value = { ...STUDIOSO }                                          // chi non decide non vede il numero
    await flushPromises()
    expect(get.mock.calls.filter(c => c[0] === 'proposte/da-decidere/')).toHaveLength(1)
    pr.daDecidere.value = { schede: 1, citazioni: 0, date: 0, totale: 1 }
    await flushPromises()
    expect(voce().find('.contatore-voce').exists()).toBe(false)
    app.unmount()
  })

  it('REQ-UI-32 il numero sulla scheda «Proposte» di Amministrazione, con il dettaglio per chi usa un lettore di schermo', async () => {
    pr.avviaDaDecidere()
    const { wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=proposte')
    const scheda = wrapper.findAll('[role="tab"]').find(t => t.text().startsWith('Proposte'))!
    expect(scheda.find('.contatore-scheda [aria-hidden="true"]').text()).toBe('5')
    expect(scheda.find('.sr-only').text()).toContain('5 proposte da decidere')
    expect(scheda.attributes('title')).toContain('3 sulle citazioni')
    expect(wrapper.findAll('.contatore-scheda')).toHaveLength(1)
    expect(wrapper.find('.proposte-citazioni').exists()).toBe(true)
  })
})
