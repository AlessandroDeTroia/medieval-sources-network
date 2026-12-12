// Catalogo delle edizioni nell'Amministrazione (REQ-CON-07, REQ-CON-08).
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import CatalogoEdizioni, { type Edizione } from '../src/components/CatalogoEdizioni.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

function ed(over: Partial<Edizione>): Edizione {
  return { id: 1, portale: 'mezzogiorno-medievale', codice: 'ra04', titolo: 'Vol. IV', url: 'https://x/tei_ra04.zip',
    gruppo: 'I Registri', curatori: '', periodo: '1266-1270', consistenza: '1261 doc.', doi: '', dimensione: '3.6 MB',
    note: '', tipo: 'documentaria', presente: true, fonte: null, fonte_slug: null, versioni: 0, segui: false,
    controllata_il: null, esito: '', ...over }
}
const CATALOGO = [
  ed({}),
  ed({ id: 2, codice: 'st28', titolo: 'Epistole et dictamina', gruppo: 'altre edizioni', tipo: 'epistolare', note: 'note dei curatori escluse' }),
  ed({ id: 3, portale: 'textor', codice: 'pseudo-iamsilla-historia', titolo: 'Pseudo Iamsilla', gruppo: 'Edizioni', url: 'https://t/p',
    curatori: 'Fulvio Delle Donne', doi: '10.5281/zenodo.1', fonte: 7, fonte_slug: 'pseudo-iamsilla', versioni: 2, segui: true,
    esito: 'nessuna novità: il contenuto coincide con la versione 4' }),
  ed({ id: 4, codice: 'ra99', titolo: 'Vol. XCIX', presente: false }),
]

beforeEach(() => {
  get.mockReset(); post.mockReset(); azzeraSessione()
  get.mockImplementation(async (path: string) => ['decisioni/', 'proposte/'].includes(path) ? [] : structuredClone(CATALOGO))
})

describe('Catalogo delle edizioni', () => {
  it('REQ-CON-07 elenca le edizioni con i filtri per portale, gruppo, stato e testo', async () => {
    const w = mount(CatalogoEdizioni)
    await flushPromises()
    expect(w.findAll('tbody tr')).toHaveLength(4)
    expect(w.text()).toContain('4 edizioni su 4')
    expect(w.text()).toContain('pseudo-iamsilla, 2 versioni')
    expect(w.text()).toContain('non più elencata dal portale')
    expect(w.find('a[href="https://doi.org/10.5281/zenodo.1"]').exists()).toBe(true)
    const [selPortale, selGruppo, selStato] = w.findAll('select')
    await selPortale.setValue('mezzogiorno-medievale')
    expect(w.findAll('tbody tr')).toHaveLength(3)
    expect(selGruppo.findAll('option').map(o => o.text())).toEqual(['tutti', 'I Registri', 'altre edizioni'])
    await selGruppo.setValue('altre edizioni')
    expect(w.findAll('tbody tr')).toHaveLength(1)
    await selPortale.setValue('')
    await selGruppo.setValue('')
    await selStato.setValue('importate')
    expect(w.findAll('tbody tr').map(r => r.find('code').text())).toEqual(['pseudo-iamsilla-historia'])
    await selStato.setValue('seguite')
    expect(w.findAll('tbody tr')).toHaveLength(1)
    await selStato.setValue('da-importare')
    expect(w.findAll('tbody tr')).toHaveLength(3)
    await selStato.setValue('')
    await w.find('input[type=search]').setValue('dictamina')
    expect(w.findAll('tbody tr')).toHaveLength(1)
    // una voce non più elencata non si importa
    await w.find('input[type=search]').setValue('XCIX')
    expect(w.find('tbody button').attributes('disabled')).toBeDefined()
  })

  it('REQ-CON-07 REQ-CON-08 aggiorna il catalogo, importa, segue; mostra gli errori', async () => {
    const w = mount(CatalogoEdizioni)
    await flushPromises()
    post.mockResolvedValueOnce({ task: 't', esito: { textor: { edizioni: 20, nuove: 1, cambiate: 0, non_piu_elencate: 0 } } })
    await w.find('.filtri button').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('catalogo/aggiorna/', {})
    expect(w.find('[role=status]').text()).toBe('Textor: 20 edizioni, 1 nuove, 0 cambiate, 0 non più elencate')

    post.mockResolvedValueOnce({ task: 't', esito: { versione: 9, nuova: true } })
    await w.findAll('tbody tr')[0].find('button').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('catalogo/1/importa/', {})
    expect(w.find('[role=status]').text()).toBe('«Vol. IV»: importata la versione 9.')

    post.mockResolvedValueOnce({ task: 't', esito: { versione: 4, nuova: false } })
    await w.findAll('tbody tr')[2].find('button').trigger('click')
    await flushPromises()
    expect(w.find('[role=status]').text()).toContain('nessuna novità rispetto alla versione 4')

    post.mockResolvedValueOnce({ task: 't' })
    await w.findAll('tbody tr')[1].find('button').trigger('click')
    await flushPromises()
    expect(w.find('[role=status]').text()).toContain('in coda')

    post.mockResolvedValueOnce({ ...CATALOGO[0], segui: true })
    await w.findAll('tbody tr')[0].find('input[type=checkbox]').setValue(true)
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('catalogo/1/segui/', { segui: true })
    expect(w.find('[role=status]').text()).toContain('ogni notte')
    post.mockResolvedValueOnce({ ...CATALOGO[0], segui: false })
    await w.findAll('tbody tr')[0].find('input[type=checkbox]').setValue(false)
    await flushPromises()
    expect(w.find('[role=status]').text()).toContain('non sarà più controllata')

    post.mockRejectedValueOnce(new Error('Mezzogiorno medievale: HTTP 404'))
    await w.findAll('tbody tr')[0].find('button').trigger('click')
    await flushPromises()
    expect(w.find('[role=alert]').text()).toContain('404')

    post.mockResolvedValueOnce({ task: 't' })
    await w.find('.filtri button').trigger('click')
    await flushPromises()
    expect(w.find('[role=status]').text()).toContain('in coda')
  })

  it('REQ-CON-07 catalogo vuoto o non leggibile', async () => {
    get.mockResolvedValueOnce([])
    const w = mount(CatalogoEdizioni)
    await flushPromises()
    expect(w.text()).toContain('Il catalogo è vuoto')
    get.mockRejectedValueOnce(new Error('403 Forbidden'))
    const w2 = mount(CatalogoEdizioni)
    await flushPromises()
    expect(w2.find('[role=alert]').text()).toContain('403')
  })

  it('REQ-CON-07 nell\'Amministrazione il catalogo è solo per gli amministratori', async () => {
    get.mockImplementation(async (path: string) => path === 'progetto/'
      ? { name: 'MSN', author: 'Alessandro De Troia', email: 'a@b', orcid: 'https://orcid.org/0009-0004-0661-6516', license: 'AGPL', plugins: [] }
      : ['decisioni/', 'proposte/', 'arricchimenti/moduli/'].includes(path) ? []
        : path === 'arricchimenti/' ? { results: [] } : structuredClone(CATALOGO))
    let { wrapper } = await monta(AmministrazioneView)
    expect(wrapper.text()).toContain('riservato agli amministratori')
    expect(wrapper.find('.catalogo').exists()).toBe(false)
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false };
    ({ wrapper } = await monta(AmministrazioneView))
    expect(wrapper.find('.catalogo').exists()).toBe(true)
    expect(wrapper.findAll('.catalogo tbody tr')).toHaveLength(4)
    expect(wrapper.text()).toContain('Proposte per la base comune')                  // REQ-MOD-10
  })
})
