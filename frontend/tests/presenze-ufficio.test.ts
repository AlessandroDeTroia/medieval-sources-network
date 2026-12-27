// Presenze d'ufficio in Esplora (REQ-RET-13): riconosciute con il loro perché, tolte solo a comando, con e senza.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (vero) => ({ ...(await vero<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn() }))
import * as api from '../src/api'
import PresenzeUfficio from '../src/components/PresenzeUfficio.vue'
import { usaVocabolario } from '../src/lingua'
import en from '../src/lingue/en.json'
import { traduciRisposta } from '../src/lingue/server'
import { ambitoDeiPassi } from '../src/prove'
import { azzeraSessione } from '../src/sessione'
import { perche } from '../src/ufficio'
import EsploraView from '../src/views/EsploraView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
beforeEach(() => { get.mockReset(); azzeraSessione() })

const presenza = (id: number, label: string, altro: Partial<api.PresenzaUfficio> = {}): api.PresenzaUfficio => ({ id, label, segno: 'ruolo', ruolo: 'scrittore',
  atti: 9, con_ruolo: 10, edizione: 'Carte', documenti: 12, su: 40, quota: 0.3, nominata: 12, stato: 'tolta', ...altro })
const notaio = presenza(11, 'Dragone')
const re = presenza(12, 'Guglielmo', { segno: 'titolo', ruolo: 're', atti: 30, con_ruolo: 33, documenti: 33, quota: 0.825, stato: 'tenuta' })
const riepilogo = { nodi: 20, legami: 60, senza_legami: 1, densita: 0.32, componenti: 1, principale: 19 }
const posto = (legami: number, p: number | null, ponte: number | null = null) => ({ legami, posto: p, ponte })
const confronto = (altro: Partial<api.ConfrontoUfficio> = {}): api.ConfrontoUfficio => ({
  persone: [notaio, re], edizioni: 2, narrative: 1,
  soglie: { atti_minimi: 3, quota_ruolo: 0.5, quota_titolo: 0.5, quota_insieme: 0.25, quota_frequenza: 0.5, documenti_minimi: 20 },
  confronto: { con: riepilogo, senza: { ...riepilogo, nodi: 19, legami: 42, componenti: 3 }, soli: 2, stima: true,
    persone: [{ id: 11, label: 'Dragone', tolta: true, con: posto(18, 1, 1), senza: null }, { id: 12, label: 'Guglielmo', tolta: false, con: posto(9, 2), senza: posto(8, 1, 1) }],
    entrano: [{ id: 13, label: 'Rogerio', tolta: false, con: posto(3, 14), senza: posto(3, 9) }] }, ...altro })
const montaPannello = (props = {}) => mount(PresenzeUfficio, { props: { parametri: { fonti: '1', limite: '500' }, attivo: false, tieni: [], togli: [], ...props } })

describe('presenze d\'ufficio, il pannello', () => {
  it('REQ-RET-13 ogni motivo dice i numeri su cui poggia', () => {
    expect(perche(notaio)).toBe('notaio o scrittore in 9 atti sui 10 in cui ha un ruolo noto, nominata in 12 documenti su 40 di «Carte» (30%)')
    expect(perche(re)).toContain('ha il titolo di re in 30 documenti sui 33 che la nominano')
    expect(perche(presenza(1, 'x', { segno: 'autore', ruolo: 'autore' }))).toContain('emana 9 atti sui 10')
    expect(perche(presenza(1, 'x', { segno: 'frequenza' }))).toBe('nominata in 12 documenti su 40 di «Carte» (30%)')
    expect(perche(presenza(1, 'x', { segno: 'mano', su: 0 }))).toBe('tolta a mano')
  })

  it('REQ-RET-13 si calcola solo quando lo si chiede; il comando non parte da solo', async () => {
    simulaApi(api as never, { 'esplora/ufficio/': confronto() })
    const w = montaPannello()
    expect(get).not.toHaveBeenCalled()
    await w.find('.chiedi').trigger('click'); await flushPromises()
    expect(get.mock.calls).toEqual([['esplora/ufficio/', { fonti: '1' }]])                 // il disegno non conta
    expect(w.emitted('comando')).toBeUndefined()
    expect(w.find('.stato').exists()).toBe(false)                                           // spento: nessuno è stato tolto
    expect(w.find('.comando').text()).toBe('Togli dalla rete (1)')
    await w.find('.comando').trigger('click')
    expect(w.emitted('comando')).toEqual([[true]])
  })

  it('REQ-RET-13 con e senza: rete, primi posti, chi entra, chi resta solo, e la stima dichiarata', async () => {
    simulaApi(api as never, { 'esplora/ufficio/': confronto() })
    const w = montaPannello({ attivo: true }); await flushPromises()
    expect(w.findAll('.con-e-senza tbody tr')[1].text()).toBe('Legami6042')
    expect(w.find('.primi-ufficio tr.tolta').text()).toContain('1° → tolta')
    expect(w.findAll('.primi-ufficio tbody tr')[1].text()).toContain('9 → 8 legami2° → 1°– → 1°')
    expect(w.find('.entrano').text()).toContain('Rogerio 3 → 3 legami14° → 9°')
    expect(w.find('.soli').text()).toBe('2 nodi avevano legami solo con loro e ne restano senza.')
    expect(w.text()).toContain('Qui è una stima')
    expect(w.find('.regole-ufficio').text()).toContain('in almeno 3 atti')
  })

  it('REQ-RET-13 una persona si tiene, si ritoglie, e quella tolta a mano si rimette', async () => {
    simulaApi(api as never, { 'esplora/ufficio/': confronto({ persone: [notaio, re, presenza(20, 'Pietro', { segno: 'mano', su: 0 })] }) })
    const w = montaPannello({ attivo: true, tieni: [12], togli: [20] }); await flushPromises()
    const stato = w.findAll('.stato')
    expect(stato.map(b => b.text())).toEqual(['tolta · tieni', 'tenuta · togli', 'tolta · tieni'])
    for (const b of stato) await b.trigger('click')
    expect(w.emitted('tieni')).toEqual([[[12, 11]], [[]]])
    expect(w.emitted('togli')).toEqual([[[]]])
    expect(w.find('.comando').text()).toBe('Rimettile nella rete')
  })

  it('REQ-RET-13 se non ne riconosce nessuna lo dice, e lo distingue dalle fonti narrative', async () => {
    simulaApi(api as never, { 'esplora/ufficio/': confronto({ persone: [], confronto: null }) })
    let w = montaPannello({ attivo: true }); await flushPromises()
    expect(w.find('.nessuna').text()).toContain('non riconoscono nessuna')
    expect(w.find('.con-e-senza').exists()).toBe(false)
    simulaApi(api as never, { 'esplora/ufficio/': confronto({ persone: [], confronto: null, narrative: 2 }) })
    w = montaPannello({ attivo: true }); await flushPromises()
    expect(w.find('.nessuna').text()).toContain('sono narrative')
  })
})

describe('presenze d\'ufficio, nelle altre lingue', () => {
  it('REQ-RET-13 la traduzione della risposta non tocca il segno, da cui dipende la frase', () => {
    usaVocabolario(en, 'en')
    try {
      const x = traduciRisposta(presenza(1, 'x', { segno: 'ruolo' })) as api.PresenzaUfficio
      expect(x.segno).toBe('ruolo')
      expect(perche(x)).toContain('in which they have a known role')
    } finally { usaVocabolario({}, 'it') }
  })
})

describe('presenze d\'ufficio, in Esplora', () => {
  const risposte = {
    'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni), 'esplora/ufficio/': confronto(),
    'esplora/': (p: Record<string, string>) => {
      const e = d.esplorazione({ ufficio: p.ufficio ? { attivo: true, persone: [notaio, re] } : { attivo: false, persone: [] } })
      e.disponibili.edizioni = [{ id: 2, titolo: 'Carte', portale: 'Prova', tipo: 'documentaria', versione: 7, etichetta: '' }]
      return e
    },
  }
  const ultima = () => get.mock.calls.filter(c => c[0] === 'esplora/').at(-1)![1] as Record<string, string>

  it('REQ-RET-13 spento all\'inizio; acceso sta nell\'indirizzo, nelle scelte e nel foglio esportato, con i nomi di chi manca', async () => {
    simulaApi(api as never, risposte)
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?modo=avanzata')
    expect(ultima().ufficio).toBeUndefined()
    expect(wrapper.find('.nota-ufficio').exists()).toBe(false)
    await wrapper.find('.senza-ufficio.aggiungi').trigger('click')
    await vi.waitFor(() => expect(router.currentRoute.value.query.ufficio).toBe('senza'))
    await vi.waitFor(() => expect(wrapper.find('.nota-ufficio').text()).toContain('1 persona tolta dalla rete'))
    expect(ultima().ufficio).toBe('senza')
    expect(wrapper.find('.nota-ufficio').text()).toContain('Dragone (notaio o scrittore in 9 atti')
    expect(wrapper.find('.nota-ufficio').text()).not.toContain('Guglielmo')
    await vi.waitFor(() => expect(wrapper.find('.presenze-ufficio .riconosciute').exists()).toBe(true))
    await wrapper.find('.presenze-ufficio .stato').trigger('click')
    await vi.waitFor(() => expect(router.currentRoute.value.query.ufficio_tieni).toBe('11'))
    await wrapper.find('button[aria-label^="Esporta"]').trigger('click')
    await vi.waitFor(() => expect(wrapper.find('dl.scheda').text()).toContain('Tolte dalla rete: Dragone'))
    await wrapper.find('.etichette .ufficio .togli').trigger('click')
    await vi.waitFor(() => expect(router.currentRoute.value.query.ufficio).toBeUndefined())
    expect(router.currentRoute.value.query.ufficio_tieni).toBeUndefined()
  })

  it('REQ-RET-13 con il comando acceso si toglie a mano chi le regole non riconoscono', async () => {
    simulaApi(api as never, risposte)
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?modo=avanzata&ufficio=senza')
    await vi.waitFor(() => expect(wrapper.find('.presenze-ufficio .riconosciute').exists()).toBe(true))
    await wrapper.findAll('.riconosciute li > .link:first-child')[1].trigger('click')
    await vi.waitFor(() => expect(wrapper.find('.togli-ufficio').exists()).toBe(true))
    await wrapper.find('.togli-ufficio').trigger('click')
    await vi.waitFor(() => expect(router.currentRoute.value.query.ufficio_togli).toBe('12'))
  })

  it('REQ-RET-13 nella base il filtro e una riga con chi manca; motivi e confronto si aprono nell\'avanzata', async () => {
    simulaApi(api as never, risposte)
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora')
    expect(wrapper.find('.presenze-ufficio').exists()).toBe(false)
    expect(wrapper.find('.ufficio-in-breve').exists()).toBe(false)
    await wrapper.find('.senza-ufficio.aggiungi').trigger('click')
    await vi.waitFor(() => expect(wrapper.find('.ufficio-in-breve').text()).toContain('Fuori dalla rete per la loro funzione: Dragone.'))
    expect(wrapper.find('.nota-ufficio').text()).toContain('Dragone.')
    expect(wrapper.find('.nota-ufficio').text()).not.toContain('atti')
    expect(wrapper.find('.presenze-ufficio').exists()).toBe(false)
    expect(get.mock.calls.some(c => c[0] === 'esplora/ufficio/')).toBe(false)                // la base non fa il conto del confronto
    await wrapper.find('.ufficio-in-breve a').trigger('click')
    await vi.waitFor(() => expect(wrapper.find('.presenze-ufficio .riconosciute').exists()).toBe(true))
    expect(wrapper.find('.ufficio-in-breve').exists()).toBe(false)
    await vi.waitFor(() => expect(router.currentRoute.value.query.modo).toBe('avanzata'))
  })

  it('REQ-RET-13 dall\'indirizzo e ritorno; i passi di un legame non cambiano', () => {
    const q = api.parseExplore({ ufficio: 'senza', ufficio_tieni: '9,3,9', ufficio_togli: '5' })
    expect(api.exploreParams(q)).toEqual({ ufficio: 'senza', ufficio_tieni: '3,9', ufficio_togli: '5' })
    expect(api.exploreParams({ ...q, ufficio: false })).toEqual({})
    expect(ambitoDeiPassi(q)).toEqual({})
  })
})
