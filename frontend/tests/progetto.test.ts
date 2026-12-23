// Pagina «Il progetto» (REQ-UI-49): motivi, autori, progetti collegati, apertura ai visitatori.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { afterEach, describe, expect, it } from 'vitest'
import { sessione, sezionePubblica, type Sessione } from '../src/sessione'
import ProgettoView from '../src/views/ProgettoView.vue'
import { monta } from './aiuti'

const APERTO: Sessione = { autenticato: false, utente: null, amministratore: false, accesso_riservato: false }
const VISITATORE: Sessione = { ...APERTO, accesso_riservato: true, sezioni_pubbliche: ['esplora'] }
afterEach(() => { sessione.value = { ...APERTO } })

describe('Il progetto', () => {
  it('REQ-UI-49 presenta motivi, autori e collegamenti a CESURA, Textor e Mezzogiorno medievale', async () => {
    const { wrapper } = await monta(ProgettoView, {}, '/')
    expect(wrapper.find('h1').text()).toBe('Il progetto')
    expect(wrapper.find('section[aria-labelledby="motivi"]').findAll('strong')).toHaveLength(3)
    expect(wrapper.findAll('.collegati dt a').map(a => [a.text(), a.attributes('href')])).toEqual([
      ['CESURA', 'https://www.cesura.info'], ['Textor', 'https://www.cesura.info/textor/'],
      ['Mezzogiorno medievale', 'https://mezzogiornomedievale.unina.it/']])
    const autori = wrapper.find('section[aria-labelledby="autori"]').text()
    expect(autori).toContain('Alessandro De Troia')
    expect(autori).toContain('Fulvio Delle Donne')
    const interni = wrapper.findAll('a').map(a => a.attributes('href')!).filter(h => h.startsWith('/') && !h.includes('#'))
    expect(interni).toEqual(['/esplora', '/fonti', '/bibliografia', '/come-citare'])
  })

  it('REQ-UI-49 REQ-NF-14 il visitatore la apre, senza rimandi alle sezioni chiuse', async () => {
    sessione.value = VISITATORE
    const { wrapper } = await monta(ProgettoView, {}, '/')
    const interni = wrapper.findAll('a').map(a => a.attributes('href')!).filter(h => h.startsWith('/') && !h.includes('#'))
    expect(interni).toEqual(['/esplora', '/come-citare'])
    expect(sezionePubblica(VISITATORE, 'progetto')).toBe(true)
    expect(sezionePubblica(VISITATORE, 'bibliografia')).toBe(false)
    // installazione del tutto riservata: chiede l'accesso come il resto
    expect(sezionePubblica({ ...VISITATORE, sezioni_pubbliche: [] }, 'progetto')).toBe(false)
  })

  it('REQ-UI-49 indice a sinistra: una voce per ogni sezione, nello stesso ordine, e la sezione scelta segnata', async () => {
    const { wrapper, router } = await monta(ProgettoView, {}, '/')
    const voci = wrapper.findAll('nav.indice a')
    expect(voci.map(v => [v.attributes('href'), v.text()])).toEqual(
      wrapper.findAll('section h2').map(h => [`/#${h.attributes('id')}`, h.text()]))
    expect(voci).toHaveLength(6)
    expect(wrapper.find('[aria-current="location"]').exists()).toBe(false)
    await router.push('/#autori')
    await flushPromises()
    expect(wrapper.findAll('[aria-current="location"]').map(v => v.text())).toEqual(['Gli autori'])
  })
})
