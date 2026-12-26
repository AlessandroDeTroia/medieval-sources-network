// Notifiche (REQ-UI-18), menu dell'utente e navigazione (REQ-UI-19), amministrazione a schede (REQ-UI-20).
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import AttivitaInCorso from '../src/components/AttivitaInCorso.vue'
import CampanellaNotifiche from '../src/components/CampanellaNotifiche.vue'
import MenuUtente from '../src/components/MenuUtente.vue'
import * as n from '../src/notifiche'
import { azzeraSessione, sessione } from '../src/sessione'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const ADESSO = Date.parse('2026-12-14T15:00:00Z')
const NOTIFICHE: api.Notifica[] = [
  { id: 1, tipo: 'segnalazione', esito: 'info', titolo: 'studioso segnala: rifiutare', testo: 'regola – messaggio',
    collegamento: '/revisione?segnalate=true', creata_il: '2026-12-14T14:58:00Z', letta: false },
  { id: 2, tipo: 'arricchimento', esito: 'errore', titolo: 'Wikidata: errore', testo: '', collegamento: '',
    creata_il: '2026-12-10T10:00:00Z', letta: true },
]
const ADMIN = { autenticato: true, utente: 'msn', amministratore: true, accesso_riservato: false }

beforeEach(() => {
  get.mockReset(); post.mockReset(); azzeraSessione(); n.fermaControllo()
  get.mockImplementation(async (path: string) => {
    if (path === 'notifiche/') return { non_lette: 1, notifiche: structuredClone(NOTIFICHE) }
    if (path === 'notifiche/conteggio/') return { non_lette: 3 }
    if (path === 'notifiche/preferenze/') return { spenti: ['versione'], tipi: [{ tipo: 'segnalazione', etichetta: 'Segnalazioni' }, { tipo: 'versione', etichetta: 'Versioni' }] }
    if (path === 'catalogo/') return [{ id: 1, fonte: 3, segui: true }, { id: 2, fonte: null, segui: false }]
    if (path === 'fonti/versioni-in-uso/') return [{ fonte: 1, titolo: 'A', fissata: true, versioni: [] }, { fonte: 2, titolo: 'B', fissata: false, versioni: [] }]
    if (path === 'arricchimenti/') return { results: [{ stato: 'in corso' }, { stato: 'errore' }] }
    if (path === 'proposte/da-decidere/') return { schede: 0, citazioni: 0, date: 0, wikidata: 0, relazioni: 1, totale: 1 }
    if (path === 'proposte/coda/') return { totale: 0, inizio: 0, quante: 40, per_tipo: {}, risultati: [] }
    if (path === 'fonti/') return []
    if (path === 'livelli/') return { livelli: [], tipi: [], regole: {} }
    if (path === 'progetto/') return { name: 'MSN', author: 'A', email: 'a@b', orcid: 'https://orcid.org/x', license: 'AGPL', plugins: [] }
    throw new Error(`404 – ${path}`)
  })
})
afterEach(() => { vi.useRealTimers() })

describe('Funzioni delle notifiche', () => {
  it('REQ-UI-18 tempo relativo, conteggio periodico solo con la pagina visibile, segna lette', async () => {
    expect(n.quando('2026-12-14T14:59:40Z', ADESSO)).toBe('adesso')
    expect(n.quando('2026-12-14T14:57:00Z', ADESSO)).toBe('3 minuti fa')
    expect(n.quando('2026-12-14T12:00:00Z', ADESSO)).toBe('3 ore fa')
    expect(n.quando('2026-12-13T15:00:00Z', ADESSO)).toBe('ieri')
    expect(n.quando('2026-12-01T15:00:00Z', ADESSO)).toBe('il 1 dic')
    vi.useFakeTimers()
    n.avviaControllo(); n.avviaControllo()                                  // una sola volta
    await vi.advanceTimersByTimeAsync(0)
    expect(n.nonLette.value).toBe(3)
    const chiamate = () => get.mock.calls.filter(c => c[0] === 'notifiche/conteggio/').length
    expect(chiamate()).toBe(1)
    await vi.advanceTimersByTimeAsync(n.INTERVALLO_MS)
    expect(chiamate()).toBe(2)
    Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true })
    await vi.advanceTimersByTimeAsync(n.INTERVALLO_MS)
    expect(chiamate()).toBe(2)                                               // pagina nascosta: nessuna richiesta
    Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true })
    get.mockRejectedValueOnce(new Error('rete'))
    await vi.advanceTimersByTimeAsync(n.INTERVALLO_MS)
    expect(n.nonLette.value).toBe(3)                                         // un errore di rete non azzera
    n.fermaControllo()
    expect(n.nonLette.value).toBe(0)
    await n.caricaElenco()
    post.mockResolvedValueOnce({ non_lette: 0 })
    await n.segnaLette([1])
    expect(post).toHaveBeenCalledWith('notifiche/segna-lette/', { ids: [1] })
    expect(n.elenco.value.every(x => x.letta)).toBe(true)
    post.mockResolvedValueOnce({ non_lette: 0 })
    await n.segnaLette()
    expect(post).toHaveBeenLastCalledWith('notifiche/segna-lette/', {})
  })
})

describe('Campanella', () => {
  it('REQ-UI-18 numero delle non lette, pannello a richiesta, apertura del collegamento, Esc e clic fuori', async () => {
    sessione.value = { ...ADMIN }
    n.nonLette.value = 2
    const { wrapper, router } = await monta(CampanellaNotifiche, {}, '/')
    const bottone = wrapper.find('button.icona')
    expect(bottone.attributes('aria-label')).toBe('Notifiche: 2 non lette')
    expect(wrapper.find('.contatore').text()).toBe('2')
    expect(wrapper.find('.pannello').exists()).toBe(false)
    await bottone.trigger('click'); await flushPromises()
    expect(wrapper.findAll('.pannello li')).toHaveLength(2)
    expect(wrapper.find('li.nuova .titolo').text()).toBe('studioso segnala: rifiutare')
    expect(wrapper.find('li.errore').exists()).toBe(true)
    post.mockResolvedValueOnce({ non_lette: 0 })
    await wrapper.findAll('.voce')[0].trigger('click'); await flushPromises()
    expect(post).toHaveBeenCalledWith('notifiche/segna-lette/', { ids: [1] })
    expect(router.currentRoute.value.fullPath).toBe('/revisione?segnalate=true')
    expect(wrapper.find('.pannello').exists()).toBe(false)
    expect(bottone.attributes('aria-label')).toBe('Notifiche: nessuna da leggere')
    // segna tutte, Esc e clic fuori
    await bottone.trigger('click'); await flushPromises()
    n.nonLette.value = 120; await flushPromises()
    expect(wrapper.find('.contatore').text()).toBe('99+')
    post.mockResolvedValueOnce({ non_lette: 0 })
    n.nonLette.value = 1
    await flushPromises()
    await wrapper.find('.leggero').trigger('click'); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('notifiche/segna-lette/', {})
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); await flushPromises()
    expect(wrapper.find('.pannello').exists()).toBe(false)
    await bottone.trigger('click'); await flushPromises()
    document.body.click(); await flushPromises()
    expect(wrapper.find('.pannello').exists()).toBe(false)
    // una notifica senza collegamento e un elenco vuoto o non leggibile
    await bottone.trigger('click'); await flushPromises()
    await wrapper.findAll('.voce')[1].trigger('click'); await flushPromises()
    get.mockResolvedValueOnce({ non_lette: 0, notifiche: [] })
    await bottone.trigger('click'); await flushPromises()
    expect(wrapper.find('.vuoto').text()).toContain('Nessuna notifica')
    await bottone.trigger('click')
    get.mockRejectedValueOnce(new Error('500 – errore'))
    await bottone.trigger('click'); await flushPromises()
    expect(wrapper.find('.pannello .error').text()).toContain('500')
    wrapper.unmount()
  })
})

describe('Pannelli della testata', () => {
  it('REQ-UI-64 si chiudono con la X o toccando fuori dal foglio, e se ne apre uno alla volta', async () => {
    sessione.value = { ...ADMIN }
    const { wrapper } = await monta({ components: { AttivitaInCorso, CampanellaNotifiche, MenuUtente },
      template: '<div><AttivitaInCorso /><CampanellaNotifiche /><MenuUtente /></div>' }, {}, '/')
    document.body.appendChild(wrapper.element)
    const aperti = () => wrapper.findAll('[role=dialog]').map(d => d.attributes('id'))
    const campanella = wrapper.find('.campanella .icona')
    await campanella.trigger('click'); await flushPromises()
    expect(aperti()).toEqual(['pannello-notifiche'])
    expect(document.activeElement?.id).toBe('pannello-notifiche')
    await wrapper.find('.chiudi').trigger('click'); await flushPromises()
    expect(aperti()).toEqual([])
    expect(document.activeElement).toBe(campanella.element)                  // il fuoco torna al pulsante
    await campanella.trigger('click'); await flushPromises()
    await wrapper.find('.velo').trigger('click'); await flushPromises()
    expect(aperti()).toEqual([])
    await campanella.trigger('click'); await flushPromises()
    await wrapper.find('.attivita .icona').trigger('click'); await flushPromises()
    expect(aperti()).toEqual(['pannello-attivita'])
    await wrapper.find('.avatar').trigger('click'); await flushPromises()
    expect(aperti()).toEqual([])                                            // il menu dell'utente chiude il pannello
    expect(wrapper.find('#menu-utente').exists()).toBe(true)
    await campanella.trigger('click'); await flushPromises()
    expect(aperti()).toEqual(['pannello-notifiche'])
    expect(wrapper.find('#menu-utente').exists()).toBe(false)
    wrapper.unmount()
  })
})

describe('Menu dell\'utente', () => {
  it('REQ-UI-19 senza accesso: Accedi e tema; con accesso: ruolo, preferenze, pannello, uscita', async () => {
    let { wrapper } = await monta(MenuUtente)
    expect(wrapper.find('.accedi').text()).toBe('Accedi')
    expect(wrapper.find('.avatar').attributes('aria-label')).toBe('Tema e accesso')
    await wrapper.find('.avatar').trigger('click')
    expect(wrapper.find('select[aria-label="Tema tipografico"]').exists()).toBe(true)
    expect(wrapper.find('.chi').exists()).toBe(false)
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); await flushPromises()
    expect(wrapper.find('.tendina').exists()).toBe(false)
    wrapper.unmount()
    sessione.value = { ...ADMIN };
    ({ wrapper } = await monta(MenuUtente))
    expect(wrapper.find('.avatar').text()).toBe('M')
    await wrapper.find('.avatar').trigger('click')
    expect(wrapper.find('.chi').text()).toContain('amministratore')
    expect(wrapper.find('a[href="/admin/"]').exists()).toBe(true)
    await wrapper.findAll('.voce').find(v => v.text() === 'Esci')!.trigger('click')
    expect(wrapper.emitted('esci')).toHaveLength(1)
    await wrapper.find('.avatar').trigger('click')
    document.body.click(); await flushPromises()
    expect(wrapper.find('.tendina').exists()).toBe(false)
    wrapper.unmount()
  })
})

describe('Amministrazione a schede', () => {
  it('REQ-UI-20 le schede dipendono dal ruolo; panoramica per gli amministratori; frecce e indirizzo', async () => {
    let { wrapper, router } = await monta(AmministrazioneView, {}, '/amministrazione')
    const nomi = () => wrapper.findAll('[role=tab]').map(t => t.text())
    expect(nomi()).toEqual(['Edizioni', 'Arricchimenti', 'Moduli', 'Progetto'])      // senza accesso
    sessione.value = { ...ADMIN, amministratore: false };
    ({ wrapper, router } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=sconosciuta'))
    expect(nomi()).toContain('Notifiche')
    expect(wrapper.find('[role=tab][aria-selected=true]').text()).toBe('Edizioni')    // scheda sconosciuta: la prima
    sessione.value = { ...ADMIN };
    ({ wrapper, router } = await monta(AmministrazioneView, {}, '/amministrazione'))
    expect(nomi()[0]).toBe('Panoramica')
    const r = wrapper.findAll('.riquadro')
    expect(r.map(x => x.find('.cifra').text())).toEqual(['1', '1', '1'])
    expect(r[0].text()).toContain('1 con una versione precedente fissata')
    expect(r[2].text()).toContain('in attesa di decisione, di cui 1 relazione')
    expect(wrapper.find('.attivita').text()).toContain('studioso segnala')
    await r[2].trigger('click'); await flushPromises()
    expect(router.currentRoute.value.query.scheda).toBe('proposte')
    const tab = wrapper.find('[role=tab][aria-selected=true]')
    expect(tab.text()).toBe('Proposte')
    expect(tab.attributes('tabindex')).toBe('0')
    await tab.trigger('keydown', { key: 'ArrowRight' }); await flushPromises()
    expect(router.currentRoute.value.query.scheda).toBe('textor')                       // Verso Textor, solo amministratori
    await wrapper.find('[role=tab][aria-selected=true]').trigger('keydown', { key: 'ArrowRight' }); await flushPromises()
    expect(router.currentRoute.value.query.scheda).toBe('api')                          // Chiavi API, solo amministratori
    await wrapper.find('[role=tab][aria-selected=true]').trigger('keydown', { key: 'ArrowRight' }); await flushPromises()
    expect(router.currentRoute.value.query.scheda).toBe('suggerimenti')                 // solo amministratori (REQ-UI-67)
    await wrapper.find('[role=tab][aria-selected=true]').trigger('keydown', { key: 'ArrowRight' }); await flushPromises()
    expect(router.currentRoute.value.query.scheda).toBe('notifiche')
    expect(wrapper.find('[role=tabpanel]').attributes('aria-labelledby')).toBe('linguetta-notifiche')
    expect(wrapper.findAll('.tipi input')[1].element.checked).toBe(false)            // «Versioni» spente
    post.mockResolvedValueOnce({ spenti: [], tipi: [] })
    await wrapper.findAll('.tipi input')[1].setValue(true); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('notifiche/preferenze/', { spenti: [] })
    expect(wrapper.text()).toContain('Preferenze salvate.')
    await wrapper.find('[role=tab][aria-selected=true]').trigger('keydown', { key: 'End' }); await flushPromises()
    expect(router.currentRoute.value.query.scheda).toBe('progetto')
    await wrapper.find('[role=tab][aria-selected=true]').trigger('keydown', { key: 'ArrowRight' }); await flushPromises()
    expect(router.currentRoute.value.query.scheda).toBe('panoramica')                // si ricomincia
    await wrapper.find('[role=tab][aria-selected=true]').trigger('keydown', { key: 'ArrowLeft' }); await flushPromises()
    await wrapper.find('[role=tab][aria-selected=true]').trigger('keydown', { key: 'Home' }); await flushPromises()
    expect(router.currentRoute.value.query.scheda).toBe('panoramica')
    await wrapper.find('[role=tab][aria-selected=true]').trigger('keydown', { key: 'a' })
    await router.push('/amministrazione?scheda=edizioni&q=ra'); await flushPromises()
    await wrapper.findAll('[role=tab]')[2].trigger('click'); await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ scheda: 'arricchimenti' })           // la ricerca resta al catalogo
  })

  it('REQ-UI-18 preferenze e panoramica con errori', async () => {
    sessione.value = { ...ADMIN }
    get.mockImplementation(async () => { throw new Error('503 – non disponibile') })
    let { wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=notifiche')
    expect(wrapper.find('[role=alert]').text()).toContain('503')
    ;({ wrapper } = await monta(AmministrazioneView, {}, '/amministrazione'))
    expect(wrapper.find('.panoramica .error').text()).toContain('503')
    expect(wrapper.text()).toContain('Nessuna notifica per ora')
    get.mockImplementation(async (path: string) => path === 'notifiche/preferenze/' ? { spenti: [], tipi: [{ tipo: 'versione', etichetta: 'Versioni' }] } : [])
    ;({ wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=notifiche'))
    post.mockRejectedValueOnce(new Error('400 – tipi ammessi'))
    await wrapper.find('.tipi input').setValue(false); await flushPromises()
    expect(wrapper.find('[role=alert]').text()).toContain('400')
  })
})
