// Schede, fonti e lettore aperti a chi non ha un account: si legge, senza comandi (REQ-NF-23).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({ ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn() }))
import * as api from '../src/api'
import type { FonteInElenco, Panoramica } from '../src/api'
import { licenza } from '../src/fonti'
import { azzeraSessione, sessione, sezionePubblica, type Sessione } from '../src/sessione'
import AccediView from '../src/views/AccediView.vue'
import FontiView from '../src/views/FontiView.vue'
import LettoreView from '../src/views/LettoreView.vue'
import SchedaView from '../src/views/SchedaView.vue'
import SchedeView from '../src/views/SchedeView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const CC = 'https://creativecommons.org/licenses/by-nc-sa/4.0/'
const ospite = (...sezioni: string[]): Sessione =>
  ({ autenticato: false, utente: null, amministratore: false, accesso_riservato: true, sezioni_pubbliche: sezioni })
const TUTTE = ospite('esplora', 'schede', 'fonti')
const robots = () => document.head.querySelector('meta[name="robots"]')?.getAttribute('content') ?? null

/** Le fonti come le dà il server a un visitatore: senza revisione, esito né versioni. */
const fontiPubbliche: Panoramica = {
  gruppi: [],
  fonti: d.panoramica.fonti.filter(f => f.in_uso && f.attiva).slice(0, 2).map((f, i) => {
    const { revisione: _r, disattivata_motivo: _d, versioni: _v, ...resto } = f
    return { ...resto, gruppo: null, licenza: i ? '' : CC, testo_aperto: !i,
      in_uso: { id: f.in_uso!.id, etichetta: f.in_uso!.etichetta, importata: f.in_uso!.importata } } as FonteInElenco
  }),
}
const testo = { ...d.testo, fonte: { titolo: 'Pseudo-Iamsilla', curatori: 'F. Delle Donne', portale: 'Textor', indirizzo: 'https://www.cesura.info/textor/x', licenza: CC, versione: '1' } }

beforeEach(() => { get.mockReset(); sessione.value = structuredClone(TUTTE) })
afterEach(() => { azzeraSessione(); document.head.innerHTML = '' })

describe('schede e fonti per chi visita', () => {
  it('REQ-NF-23 ogni sezione apre le sue pagine e non le altre', () => {
    expect(['schede', 'scheda', 'fonti', 'lettore', 'esplora', 'progetto'].every(x => sezionePubblica(TUTTE, x))).toBe(true)
    expect(['revisione', 'amministrazione', 'bibliografia'].some(x => sezionePubblica(TUTTE, x))).toBe(false)
    expect(sezionePubblica(ospite('schede'), 'scheda')).toBe(true)
    expect(sezionePubblica(ospite('schede'), 'lettore')).toBe(false)
    expect(sezionePubblica(ospite('fonti'), 'lettore')).toBe(true)
  })

  it('REQ-NF-23 scheda in sola lettura: niente decisioni né proposte, rimandi solo alle sezioni aperte', async () => {
    const menzione = { surface: 'Manfredus', provenance: 'edition', cert: 'high', fonte: 'Pseudo-Iamsilla', versione: 7, documento: 4, testo: 'Manfredus venit', id: 1, segmento: 2 }
    simulaApi(api as never, { 'sessione/': TUTTE, 'entita/11/': { ...d.manfredi, id: 11, merged_into: null, da_indicizzare: false }, 'entita/11/profilo/': d.profilo,
      'entita/11/menzioni/': d.page([menzione]), 'entita/11/esterni/': [], 'entita/11/presenze/': null })
    const { wrapper, router } = await monta(SchedaView, { id: '11' }, '/schede/11?vista=decisioni')
    expect(wrapper.findAll('[role=tab]').map(x => x.attributes('title'))).toEqual(['Panoramica', 'Menzioni', 'Relazioni', 'Archivi esterni'])
    expect(wrapper.find('[role=tab][aria-selected=true]').attributes('title')).toBe('Panoramica')     // un vecchio indirizzo non apre le decisioni
    expect(robots()).toContain('noindex')                                        // quasi vuota: lo dice il server
    await router.replace('/schede/11?vista=menzioni')
    await flushPromises()
    expect(wrapper.find('.feed a.apri').attributes('href')).toBe('/lettore/7?documento=4')
    expect(wrapper.text()).not.toContain('Proponi una correzione')
    expect(wrapper.text()).not.toContain('schede che ho ricondotto')
    sessione.value = ospite('schede')                                            // il lettore e Esplora sono chiusi
    await flushPromises()
    expect(wrapper.findAll('a').filter(a => /lettore|esplora/.test(a.attributes('href') ?? ''))).toEqual([])
    expect(get.mock.calls.map(c => c[0]).filter(p => !/^(entita\/|sessione\/)/.test(p as string))).toEqual([])
  })

  it('REQ-NF-23 elenco delle schede: si cerca e si filtra, senza il filtro delle schede senza menzioni', async () => {
    simulaApi(api as never, { 'entita/': d.page([d.manfredi]), 'entita/faccette/': { tipi: { person: 1 }, stati: { rivista: 1, 'non-rivista': 0, esclusa: 0, ricondotta: 0 },
      identificata: { si: 1, no: 0 }, menzioni: { con: 1, senza: 3 }, fonti: [] } })
    const { wrapper } = await monta(SchedeView, {}, '/schede')
    expect(wrapper.text()).not.toContain('senza menzioni')
    expect(wrapper.find('input[type=search]').exists()).toBe(true)
    sessione.value = { ...TUTTE, autenticato: true, utente: 'x' }
    await flushPromises()
    expect(wrapper.text()).toContain('senza menzioni')
  })

  it('REQ-NF-23 fonti: informazioni e licenza, si legge solo il testo aperto, niente revisione', async () => {
    simulaApi(api as never, { 'fonti/panoramica/': fontiPubbliche })
    const { wrapper } = await monta(FontiView, {}, '/fonti')
    const righe = wrapper.findAll('.fonte')
    expect(righe).toHaveLength(2)
    expect(righe[0].find('a[rel~=license]').text()).toBe('CC BY-NC-SA 4.0')
    const lettori = wrapper.findAll('a').filter(a => a.attributes('href')?.startsWith('/lettore/'))
    expect(lettori).toHaveLength(1)
    expect(wrapper.html()).not.toMatch(/evisione|anomali|Indicatori di qualità|\/amministrazione/)
    expect(wrapper.find('.revisione').exists()).toBe(false)
  })

  it('REQ-NF-23 lettore: titolo, curatori, licenza e rimando all\'edizione; niente proposte; testo chiuso spiegato e fuori dagli indici', async () => {
    simulaApi(api as never, { 'versioni/7/testo/': testo, 'versioni/7/indice/': d.indice, 'sessione/': TUTTE })
    const { wrapper } = await monta(LettoreView, { version: '7' }, '/lettore/7')
    const testa = wrapper.find('.edizione')
    expect(testa.text()).toContain('Pseudo-Iamsilla, a cura di F. Delle Donne')
    expect(testa.findAll('a').map(a => a.attributes('href'))).toEqual(['https://www.cesura.info/textor/x', CC])
    expect(document.title).toContain('Pseudo-Iamsilla')
    expect(wrapper.text()).not.toMatch(/Accedi|proporre/)
    expect(robots()).toBeNull()
    get.mockRejectedValue(new Error('Il testo di questa edizione non è aperto a tutti.'))
    const chiuso = await monta(LettoreView, { version: '8' }, '/lettore/8')
    expect(chiuso.wrapper.text()).toContain('non è aperto a tutti')
    expect(robots()).toContain('noindex')
  })

  it('REQ-NF-23 alla prima apertura di una scheda resta la testata scritta dal server, che sa se va negli indici', async () => {
    document.head.innerHTML = '<title>Ugo (persona)</title><meta name="robots" content="noindex, follow">'
    vi.resetModules()
    const { router } = await import('../src/router')
    const s = await import('../src/sessione')
    ;(await import('../src/api')).get = vi.fn().mockResolvedValue(TUTTE) as never
    void s
    await router.push('/schede/5')
    expect(document.title).toBe('Ugo (persona)')
    expect(robots()).toContain('noindex')
    await router.push('/schede')                                                 // poi la testata segue la pagina aperta
    expect(document.title).toContain('Schede di persone')
    expect(robots()).toBeNull()
  })

  it('REQ-NF-23 pagina di accesso: elenca ciò che è aperto', async () => {
    get.mockResolvedValue(TUTTE)
    const { wrapper } = await monta(AccediView, {}, '/accedi')
    expect(wrapper.findAll('.pubblica a').map(a => a.attributes('href'))).toEqual(['/esplora', '/schede', '/fonti', '/'])
  })

  it('REQ-NF-23 le licenze si leggono in breve', () => {
    expect(licenza(CC)).toEqual({ nome: 'CC BY-NC-SA 4.0', url: CC })
    expect(licenza('http://creativecommons.org/licenses/by/4.0/deed.it').nome).toBe('CC BY 4.0')
    expect(licenza('https://creativecommons.org/publicdomain/zero/1.0/').nome).toBe('CC0 1.0')
    expect(licenza('https://creativecommons.org/publicdomain/mark/1.0/').nome).toBe('pubblico dominio')
    expect(licenza('Tutti i diritti riservati')).toEqual({ nome: 'Tutti i diritti riservati', url: '' })
  })
})
