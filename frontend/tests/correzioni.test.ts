// Correzioni per i curatori della fonte, da «Fonti e corpus» (REQ-ARR-06).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({ ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn() }))
import * as api from '../src/api'
import CorrezioniCuratori from '../src/components/CorrezioniCuratori.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import FontiView from '../src/views/FontiView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const RIEPILOGO: api.RiepilogoCorrezioni = {
  totale: 1203, in_conflitto: 1, inviate_a_textor: 12, per_tipo: [{ tipo: 'marcatura', nome: 'Nomi da marcare', n: 1200 }, { tipo: 'data', nome: 'Date scritte nel testo', n: 3 }],
}
const pulsanti = 'button[aria-label^="Correzioni per i curatori"]'
beforeEach(() => { get.mockReset() })
afterEach(() => azzeraSessione())

describe('Correzioni per i curatori', () => {
  it('REQ-ARR-06 dice quante sono, dà i due file e avverte su motivi e conflitti', async () => {
    get.mockResolvedValue(RIEPILOGO)
    const { wrapper } = await monta(CorrezioniCuratori, { id: 3, nome: 'Reg. Ang. IV' })
    await flushPromises()
    expect(get).toHaveBeenCalledWith('fonti/3/correzioni/')
    expect(wrapper.findAll('li').map(x => x.text())).toEqual(['Nomi da marcare: 1.200', 'Date scritte nel testo: 3'])
    expect(wrapper.findAll('a[download]').map(a => a.attributes('href'))).toEqual(['/api/fonti/3/correzioni/?formato=html', '/api/fonti/3/correzioni/?formato=csv'])
    expect(wrapper.text()).toContain('non i nomi di chi ha deciso')
    expect(wrapper.text()).toContain('12 già inviate a Textor')
    expect(wrapper.text()).toContain('Una decisione è in conflitto')
    await wrapper.find('button').trigger('click')
    expect(wrapper.emitted('chiudi')).toHaveLength(1)
  })

  it('REQ-ARR-06 senza correzioni non c\'è nulla da scaricare; un errore si legge', async () => {
    get.mockResolvedValueOnce({ totale: 0, in_conflitto: 0, inviate_a_textor: 0, per_tipo: [] })
    const vuoto = (await monta(CorrezioniCuratori, { id: 3, nome: 'x' })).wrapper
    await flushPromises()
    expect(vuoto.text()).toContain('Nessuna correzione')
    expect(vuoto.find('a[download]').exists()).toBe(false)
    get.mockRejectedValueOnce(new Error('non riuscito'))
    const rotto = (await monta(CorrezioniCuratori, { id: 3, nome: 'x' })).wrapper
    await flushPromises()
    expect(rotto.find('[role="alert"]').text()).toBe('non riuscito')
  })

  it('REQ-ARR-06 il comando è solo degli amministratori e solo sulle fonti importate', async () => {
    simulaApi(api as never, { 'fonti/panoramica/': d.panoramica, 'gruppi/proposte/': [], 'fonti/1/correzioni/': RIEPILOGO })
    const ospite = (await monta(FontiView)).wrapper
    await flushPromises()
    expect(ospite.find(pulsanti).exists()).toBe(false)
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const { wrapper } = await monta(FontiView)
    await flushPromises()
    expect(wrapper.findAll('.fonte').map(x => x.find(pulsanti).exists())).toEqual([true, false])   // IAMSILLA; la vuota no
    await wrapper.find(pulsanti).trigger('click')
    await flushPromises()
    expect(wrapper.find('.correzioni').text()).toContain('Nomi da marcare')
  })
})
