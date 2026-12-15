// Stato dell'aggiornamento in Esplora (REQ-UI-21), icone con suggerimento (REQ-UI-22), che cosa si può fare (REQ-UI-23).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises, mount } from '@vue/test-utils'
import { Gauge } from 'lucide-vue-next'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import CosaPuoiFare from '../src/components/CosaPuoiFare.vue'
import IconaAzione from '../src/components/IconaAzione.vue'
import { esitoAggiornamento, improntaDi, reteSuperata } from '../src/esplora'
import { PERMESSI_FONTI, PERMESSI_REVISIONE, chiPuo, motivoBlocco, ruoloDi } from '../src/permessi'
import { azzeraSessione, sessione } from '../src/sessione'
import EsploraView from '../src/views/EsploraView.vue'
import FontiView from '../src/views/FontiView.vue'
import { aggiungiFonte, monta, routes, simulaApi } from './aiuti'
import * as d from './dati'
import { createMemoryHistory, createRouter } from 'vue-router'

const get = api.get as unknown as ReturnType<typeof vi.fn>
beforeEach(() => { get.mockReset(); try { localStorage.clear() } catch { /* jsdom */ } })
afterEach(() => { azzeraSessione(); vi.useRealTimers() })

describe('REQ-UI-21 esito dell\'aggiornamento', () => {
  const imp = (sha: string, nodi: number, legami: number) => ({ sha, nodi, legami })
  const nomi: [string, string] = ['persona', 'persone']

  it('REQ-UI-21 dice che cosa è cambiato, anche quando non è cambiato nulla', () => {
    expect(esitoAggiornamento(imp('a', 3, 2), imp('a', 3, 2), nomi)).toEqual({ fase: 'uguale', testo: 'Nessun cambiamento: con queste scelte la rete è la stessa di prima.' })
    expect(esitoAggiornamento(imp('a', 3, 2), imp('b', 1, 1), nomi).testo).toBe('Aggiornata: 1 persona (prima 3), 1 legame (prima 2).')
    expect(esitoAggiornamento(imp('a', 12000, 2), imp('b', 15000, 2), nomi).testo).toBe('Aggiornata: 15.000 persone (prima 12.000), 2 legami.')
    expect(esitoAggiornamento(imp('a', 3, 2), imp('b', 3, 2), nomi).testo).toContain('stessi numeri')
    expect(esitoAggiornamento(null, imp('b', 1, 2), nomi).testo).toBe('Aggiornata: 1 persona, 2 legami.')
    expect(esitoAggiornamento(imp('a', 3, 2), null, nomi).testo).toBe('Aggiornata: nessuna rete con queste scelte.')
    expect(improntaDi(null)).toBeNull()
    expect(improntaDi(d.esplorazione())).toEqual({ sha: 'e'.repeat(64), nodi: 3, legami: 2 })
  })

  it('REQ-UI-21 la rete è superata mentre si aspetta, si calcola o dopo un errore', () => {
    expect(['in-attesa', 'calcolo', 'errore'].every(f => reteSuperata(f as never))).toBe(true)
    expect(['fermo', 'fatto', 'uguale', 'mancante'].some(f => reteSuperata(f as never))).toBe(false)
  })
})

describe('REQ-UI-21 Esplora durante l\'aggiornamento', () => {
  const risposte = (esplora: (p: Record<string, string>) => unknown) => ({
    'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni), 'esplora/': esplora,
  })

  it('REQ-UI-21 vela grafo e lettura subito, poi dice che cosa è cambiato', async () => {
    let risolvi: ((x: unknown) => void) | null = null
    simulaApi(api as never, risposte(p => p.fonti
      ? new Promise(r => { risolvi = r })
      : d.esplorazione()))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(wrapper.find('.stato-calcolo').text()).toBe('')                       // primo caricamento: nessun annuncio
    await aggiungiFonte(wrapper as never, 'codice')                              // una fonte sola
    expect(wrapper.find('.stato-calcolo').text()).toContain('Ricalcolo la rete')  // subito, prima del calcolo
    expect(wrapper.find('.stato-calcolo').text()).toContain('mostrano ancora quella di prima')
    expect(wrapper.find('.viste-corpo').classes()).toContain('superata')
    expect(wrapper.find('.viste-corpo').attributes('inert')).toBeDefined()
    expect(wrapper.find('.riquadro-lettura .corpo').classes()).toContain('superata')
    await new Promise(r => setTimeout(r, 300)); await flushPromises()
    expect(risolvi).not.toBeNull()
    risolvi!(d.esplorazione({ sha256: 'f'.repeat(64), nodes: d.esplorazione().nodes.slice(0, 2), edges: d.esplorazione().edges.slice(0, 1) }))
    await flushPromises()
    expect(wrapper.find('.stato-calcolo.fatto').text()).toContain('(prima 3)')
    expect(wrapper.find('.viste-corpo').classes()).not.toContain('superata')
    expect(wrapper.find('.conteggio').classes()).toContain('appena')
  })

  it('REQ-UI-21 dice quando la rete non cambia, e offre di riprovare dopo un errore', async () => {
    let falla = false
    simulaApi(api as never, risposte(() => { if (falla) throw new Error('500 – esplora/'); return d.esplorazione() }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    await aggiungiFonte(wrapper as never, 'codice')
    await new Promise(r => setTimeout(r, 300)); await flushPromises()
    expect(wrapper.find('.stato-calcolo.uguale').text()).toContain('Nessun cambiamento')
    falla = true
    await wrapper.find('.scegli-fonti .togli').trigger('click')                   // di nuovo tutte le fonti
    await new Promise(r => setTimeout(r, 300)); await flushPromises()
    const errore = wrapper.find('.stato-calcolo.errore')
    expect(errore.text()).toContain('Rete non aggiornata')
    expect(errore.text()).toContain('Si vede ancora quella di prima')
    expect(wrapper.find('.viste-corpo').classes()).toContain('superata')
    falla = false
    await errore.find('button').trigger('click')
    await flushPromises()
    expect(wrapper.find('.stato-calcolo.errore').exists()).toBe(false)
    expect(wrapper.find('.viste-corpo').classes()).not.toContain('superata')
  })

  it('REQ-UI-21 l\'esito si spegne da solo', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    simulaApi(api as never, risposte(p => p.fonti ? d.esplorazione({ sha256: 'f'.repeat(64) }) : d.esplorazione()))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    await aggiungiFonte(wrapper as never, 'codice')
    await vi.advanceTimersByTimeAsync(300); await flushPromises()
    expect(wrapper.find('.stato-calcolo.fatto').exists()).toBe(true)
    await vi.advanceTimersByTimeAsync(6100)
    expect(wrapper.find('.stato-calcolo.fermo').exists()).toBe(true)
    expect(wrapper.find('.conteggio').classes()).not.toContain('appena')
  })
})

describe('REQ-UI-22 icone con suggerimento', () => {
  const router = createRouter({ history: createMemoryHistory(), routes })

  it('REQ-UI-22 nome accessibile, suggerimento al fuoco e al passaggio, Esc lo chiude', async () => {
    vi.useFakeTimers()
    const w = mount(IconaAzione, { props: { icona: Gauge, etichetta: 'Indicatori di qualità' }, global: { plugins: [router] } })
    const b = w.find('button')
    expect(b.attributes('aria-label')).toBe('Indicatori di qualità')
    expect(b.attributes('aria-pressed')).toBeUndefined()                         // non è un interruttore
    expect(w.find('[role=tooltip]').attributes('hidden')).toBeDefined()
    await w.find('.icona-azione').trigger('focusin')
    expect(w.find('[role=tooltip]').attributes('hidden')).toBeUndefined()
    expect(w.find('[role=tooltip]').text()).toBe('Indicatori di qualità')
    await w.find('.icona-azione').trigger('keydown', { key: 'Escape' })
    expect(w.find('[role=tooltip]').attributes('hidden')).toBeDefined()
    await w.find('.icona-azione').trigger('mouseenter')
    expect(w.find('[role=tooltip]').attributes('hidden')).toBeDefined()           // con un breve ritardo
    vi.advanceTimersByTime(400); await w.vm.$nextTick()
    expect(w.find('[role=tooltip]').attributes('hidden')).toBeUndefined()
    await w.find('.icona-azione').trigger('mouseleave')
    expect(w.find('[role=tooltip]').attributes('hidden')).toBeDefined()
    await b.trigger('click')
    expect(w.emitted('click')).toHaveLength(1)
    w.unmount()
  })

  it('REQ-UI-22 REQ-UI-23 un\'azione bloccata resta visibile, non agisce e dice perché', async () => {
    const w = mount(IconaAzione, { props: { icona: Gauge, etichetta: 'Ricontrolla', bloccato: 'solo un amministratore', testo: 'Ricontrolla' }, global: { plugins: [router] } })
    const b = w.find('button')
    expect(b.attributes('aria-disabled')).toBe('true')
    expect(b.attributes('aria-label')).toBeUndefined()                             // il nome è il testo visibile
    expect(b.attributes('aria-describedby')).toBe(w.find('[role=tooltip]').attributes('id'))
    await b.trigger('click')
    expect(w.emitted('click')).toBeUndefined()
    expect(w.find('[role=tooltip]').text()).toBe('Ricontrolla — solo un amministratore')
    expect(w.find('[role=tooltip]').attributes('hidden')).toBeUndefined()           // il clic mostra il motivo
    await w.setProps({ bloccato: undefined, disabilitato: true })
    await b.trigger('click')
    expect(w.emitted('click')).toBeUndefined()
  })

  it('REQ-UI-22 come scheda usa aria-selected; come collegamento porta alla pagina', async () => {
    const t = mount(IconaAzione, { props: { icona: Gauge, etichetta: 'Mappa', ruolo: 'tab', premuto: true }, global: { plugins: [router] } })
    expect(t.find('button').attributes('role')).toBe('tab')
    expect(t.find('button').attributes('aria-selected')).toBe('true')
    expect(t.find('button').attributes('aria-pressed')).toBeUndefined()
    await router.push('/'); await router.isReady()
    const l = mount(IconaAzione, { props: { icona: Gauge, etichetta: 'Revisione', to: { name: 'revisione' } }, global: { plugins: [router] } })
    expect(l.find('a').attributes('href')).toBe('/revisione')
    expect(l.find('a').attributes('aria-label')).toBe('Revisione')
  })
})

describe('REQ-UI-23 che cosa si può fare', () => {
  it('REQ-UI-23 ruoli e motivi', () => {
    expect(ruoloDi({ autenticato: false, amministratore: false }, true)).toBe('demo')
    expect(ruoloDi({ autenticato: false, amministratore: false }, false)).toBe('ospite')
    expect(ruoloDi({ autenticato: true, amministratore: false }, false)).toBe('studioso')
    expect(ruoloDi({ autenticato: true, amministratore: true }, false)).toBe('amministratore')
    expect(chiPuo('tutti', 'demo').puoi).toBe(true)
    expect(chiPuo('account', 'demo')).toEqual({ puoi: false, perche: 'nel portale installato, con un account', accedi: false })
    expect(chiPuo('amministratori', 'demo').perche).toBe('nel portale installato, solo agli amministratori')
    expect(chiPuo('account', 'ospite')).toEqual({ puoi: false, perche: 'serve un account', accedi: true })
    expect(chiPuo('amministratori', 'ospite').accedi).toBe(true)
    expect(chiPuo('amministratori', 'studioso')).toEqual({ puoi: false, perche: 'solo un amministratore', accedi: false })
    expect(chiPuo('amministratori', 'amministratore').puoi).toBe(true)
    expect(motivoBlocco('account', 'studioso')).toBeUndefined()
    expect(motivoBlocco('account', 'demo')).toBe('non nella versione dimostrativa')
    expect(motivoBlocco('amministratori', 'studioso')).toBe('solo un amministratore')
  })

  it('REQ-UI-23 il riquadro è piccolo e sempre chiuso all\'inizio; dice il ruolo e conta le azioni possibili', async () => {
    const router = createRouter({ history: createMemoryHistory(), routes })
    await router.push('/revisione'); await router.isReady()
    sessione.value = { autenticato: true, utente: 'studioso', amministratore: false, accesso_riservato: false }
    const w = mount(CosaPuoiFare, { props: { sezione: 'prova', voci: PERMESSI_REVISIONE }, global: { plugins: [router] } })
    expect(w.find('details').attributes('open')).toBeUndefined()                   // chiuso, anche alla prima visita
    expect(w.find('summary').text()).toContain('con accesso · 2 su 6')
    expect(w.findAll('li.no')).toHaveLength(4)
    ;(w.find('details').element as HTMLDetailsElement).open = true
    await w.find('details').trigger('toggle')
    expect(w.find('details').attributes('open')).toBeDefined()
    const di_nuovo = mount(CosaPuoiFare, { props: { sezione: 'prova', voci: PERMESSI_REVISIONE }, global: { plugins: [router] } })
    expect(di_nuovo.find('details').attributes('open')).toBeUndefined()            // ogni pagina riparte chiusa
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const admin = mount(CosaPuoiFare, { props: { sezione: 'fonti', voci: PERMESSI_FONTI }, global: { plugins: [router] } })
    expect(admin.find('summary').text()).toContain('7 su 7')
    expect(admin.find('a[href="/amministrazione?scheda=edizioni"]').exists()).toBe(true)
  })

  it('REQ-UI-23 REQ-UI-22 REQ-AGG-09 Fonti: che cosa si può fare, azioni come icone, qualità che si apre e si chiude', async () => {
    simulaApi(api as never, { 'fonti/panoramica/': d.panoramica, 'versioni/9/': d.versioni[0] })
    const { wrapper } = await monta(FontiView)
    await wrapper.find('button.apri').trigger('click')                                // apre il gruppo
    expect(wrapper.find('.tag.rifiutato.segno').attributes('title')).toBe('Disattivata: da rivedere')   // REQ-AGG-09
    expect(wrapper.find('.cosa-puoi-fare').text()).toContain('senza accesso')
    expect(wrapper.find('.cosa-puoi-fare').text()).toContain('Importare o aggiornare un\'edizione dai portali')
    expect(wrapper.find('button[aria-label^="Cambia il nome"]').exists()).toBe(false)          // solo agli amministratori
    const qualita = wrapper.find('button[aria-label^="Indicatori di qualità"]')
    expect(wrapper.find('a[aria-label^="Leggi il testo"]').attributes('href')).toMatch(/^\/lettore\//)
    expect(wrapper.find('a[aria-label^="Revisione:"]').attributes('href')).toMatch(/^\/revisione\?versione=/)
    await qualita.trigger('click'); await flushPromises()
    expect(qualita.attributes('aria-pressed')).toBe('true')
    expect(wrapper.find('.qualita').exists()).toBe(true)
    await wrapper.find('button[aria-label="Chiudi gli indicatori"]').trigger('click')
    expect(wrapper.find('.qualita').exists()).toBe(false)
    await qualita.trigger('click'); await flushPromises(); await qualita.trigger('click')       // un secondo clic chiude
    expect(wrapper.find('.qualita').exists()).toBe(false)
  })

})
