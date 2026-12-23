// Pagina «Il progetto» (REQ-UI-49): motivi, autori, progetti collegati, apertura ai visitatori.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { afterEach, describe, expect, it } from 'vitest'
import { sessione, sezionePubblica, type Sessione } from '../src/sessione'
import ProgettoView from '../src/views/ProgettoView.vue'
import { monta } from './aiuti'

const APERTO: Sessione = { autenticato: false, utente: null, amministratore: false, accesso_riservato: false }
const VISITATORE: Sessione = { ...APERTO, accesso_riservato: true, sezioni_pubbliche: ['esplora'] }
afterEach(() => { sessione.value = { ...APERTO } })

describe('Il progetto', () => {
  it('REQ-UI-49 presenta motivi, autori e collegamenti a CESURA, Textor e Mezzogiorno medievale', async () => {
    const { wrapper } = await monta(ProgettoView, {}, '/progetto')
    expect(wrapper.find('h1').text()).toBe('Il progetto')
    expect(wrapper.find('section[aria-labelledby="motivi"]').findAll('strong')).toHaveLength(3)
    expect(wrapper.findAll('.collegati dt a').map(a => [a.text(), a.attributes('href')])).toEqual([
      ['CESURA', 'https://www.cesura.info'], ['Textor', 'https://www.cesura.info/textor/'],
      ['Mezzogiorno medievale', 'https://mezzogiornomedievale.unina.it/']])
    const autori = wrapper.find('section[aria-labelledby="autori"]').text()
    expect(autori).toContain('Alessandro De Troia')
    expect(autori).toContain('Fulvio Delle Donne')
    const interni = wrapper.findAll('a').map(a => a.attributes('href')!).filter(h => h.startsWith('/'))
    expect(interni).toEqual(['/esplora', '/', '/bibliografia', '/come-citare'])
  })

  it('REQ-UI-49 REQ-NF-14 il visitatore la apre, senza rimandi alle sezioni chiuse', async () => {
    sessione.value = VISITATORE
    const { wrapper } = await monta(ProgettoView, {}, '/progetto')
    const interni = wrapper.findAll('a').map(a => a.attributes('href')!).filter(h => h.startsWith('/'))
    expect(interni).toEqual(['/esplora', '/come-citare'])
    expect(sezionePubblica(VISITATORE, 'progetto')).toBe(true)
    expect(sezionePubblica(VISITATORE, 'bibliografia')).toBe(false)
    // installazione del tutto riservata: chiede l'accesso come il resto
    expect(sezionePubblica({ ...VISITATORE, sezioni_pubbliche: [] }, 'progetto')).toBe(false)
  })
})
