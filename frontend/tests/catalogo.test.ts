// Catalogo delle edizioni nell'Amministrazione (REQ-CON-07, REQ-CON-08) con panoramica, faccette e pagine (REQ-UI-20).
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import * as c from '../src/catalogo'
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
  ed({ id: 2, codice: 'st28', titolo: 'Epistole et dictamina', gruppo: 'altre edizioni', tipo: 'epistolare', periodo: 'sec. XIII', note: 'note dei curatori escluse' }),
  ed({ id: 3, portale: 'textor', codice: 'pseudo-iamsilla-historia', titolo: 'Pseudo Iamsilla', gruppo: 'Edizioni', url: 'https://t/p',
    curatori: 'Fulvio Delle Donne', doi: '10.5281/zenodo.1', fonte: 7, fonte_slug: 'pseudo-iamsilla', versioni: 2, segui: true,
    periodo: 'sec. XIII', tipo: 'narrativa', esito: 'nessuna novità: il contenuto coincide con la versione 4' }),
  ed({ id: 4, codice: 'ra99', titolo: 'Vol. XCIX', presente: false, periodo: '' }),
]
const righe = (w: ReturnType<typeof mount>) => w.findAll('.righe li')
const codici = (w: ReturnType<typeof mount>) => righe(w).map(r => r.find('code').text())
const faccetta = (w: ReturnType<typeof mount>, nome: string) => w.findAll('details').find(d => d.find('summary').text() === nome)!
const valore = (w: ReturnType<typeof mount>, nome: string, testo: string) =>
  faccetta(w, nome).findAll('li button').find(b => b.text().startsWith(testo))!

beforeEach(() => {
  get.mockReset(); post.mockReset(); azzeraSessione()
  get.mockImplementation(async (path: string) => ['decisioni/', 'proposte/'].includes(path) ? [] : structuredClone(CATALOGO))
})

describe('Funzioni del catalogo', () => {
  it('REQ-UI-20 REQ-AGG-09 secoli dal periodo, numeri romani, stati, ordine e pagine', () => {
    expect(c.secoli('sec. XIII')).toEqual(['XIII'])
    expect(c.secoli('secoli XII-XIV')).toEqual(['XII', 'XIII', 'XIV'])
    expect(c.secoli('1266-1270')).toEqual(['XIII'])
    expect(c.secoli('1299-1301')).toEqual(['XIII', 'XIV'])
    expect(c.secoli('1300')).toEqual(['XIII'])
    expect(c.secoli('')).toEqual([])
    expect(c.romano(1994)).toBe('MCMXCIV')
    expect(c.stati(CATALOGO[2])).toEqual(['importate', 'seguite'])
    expect(c.stati(CATALOGO[3])).toEqual(['da-importare', 'non-elencate'])
    expect(c.stati(ed({ fonte: 9, fonte_attiva: false, segui: true }))).toEqual(['importate', 'seguite', 'disattivate'])   // REQ-AGG-09
    expect(c.ordina(CATALOGO, 'importate').map(e => e.id)[0]).toBe(3)
    expect(c.ordina(CATALOGO, 'titolo').map(e => e.id)).toEqual([2, 3, 1, 4])
    expect(c.ordina(CATALOGO, 'periodo').map(e => e.id).at(-1)).toBe(4)          // senza periodo in fondo
    const p = c.pagina(Array.from({ length: 60 }, (_, i) => i), 9)
    expect([p.pagine, p.n, p.righe[0], p.righe.length]).toEqual([3, 3, 50, 10])
    expect(c.pagina([], 1)).toEqual({ righe: [], pagine: 1, n: 1 })
    const f: c.Filtri = { portale: '', gruppo: '', stato: '', tipo: '', secolo: '', q: '' }
    expect(c.conteggi(CATALOGO, f, 'secolo')).toEqual([['XIII', 3], ['non indicato', 1]])
    expect(c.conteggi(CATALOGO, { ...f, portale: 'textor' }, 'stato')).toEqual([['importate', 1], ['seguite', 1]])
    expect(c.conteggi([ed({ gruppo: '' })], f, 'gruppo')).toEqual([['(senza gruppo)', 1]])
  })
})

describe('Catalogo delle edizioni', () => {
  it('REQ-CON-07 REQ-UI-20 panoramica, faccette con conteggi, ricerca, filtri attivi e importate prima', async () => {
    const w = mount(CatalogoEdizioni)
    await flushPromises()
    expect(w.text()).toContain('4 edizioni su 4')
    expect(codici(w)[0]).toBe('pseudo-iamsilla-historia')                    // importate e seguite prima
    expect(w.text()).toContain('pseudo-iamsilla, 2 versioni')
    expect(w.text()).toContain('non più elencata dal portale')
    expect(w.find('a[href="https://doi.org/10.5281/zenodo.1"]').exists()).toBe(true)
    const [tx, mm] = w.findAll('.riquadro')
    expect(mm.text()).toContain('Mezzogiorno medievale')
    expect(mm.text()).toContain('3 edizioni')
    expect(tx.text()).toContain('1 importate · 1 seguite')
    await mm.trigger('click')
    expect(righe(w)).toHaveLength(3)
    expect(faccetta(w, 'Gruppo').findAll('li').map(l => l.text())).toEqual(['I Registri2', 'altre edizioni1'])
    await valore(w, 'Gruppo', 'altre edizioni').trigger('click')
    expect(codici(w)).toEqual(['st28'])
    expect(w.findAll('.chip').map(x => x.text())).toEqual(['Mezzogiorno medievale', 'altre edizioni'])
    await w.findAll('.chip')[0].trigger('click')                              // togliere il portale toglie anche il gruppo
    expect(righe(w)).toHaveLength(4)
    await valore(w, 'Stato', 'importate').trigger('click')
    expect(codici(w)).toEqual(['pseudo-iamsilla-historia'])
    await valore(w, 'Stato', 'importate').trigger('click')                    // secondo clic: tolto
    await valore(w, 'Tipo di fonte', 'epistolare').trigger('click')
    expect(codici(w)).toEqual(['st28'])
    await w.find('.etichette .leggero').trigger('click')
    await valore(w, 'Secolo', 'non indicato').trigger('click')
    expect(codici(w)).toEqual(['ra99'])
    await w.find('.leggero').trigger('click')
    await w.find('input[type=search]').setValue('dictamina')
    expect(righe(w)).toHaveLength(1)
    await w.find('.chip').trigger('click')
    await w.find('input[type=search]').setValue('XCIX')
    expect(w.find('.righe button.primaria').attributes('disabled')).toBeDefined()   // non più elencata: non si importa
    await w.find('input[type=search]').setValue('nessuna')
    expect(w.text()).toContain('Nessuna edizione con questi filtri')
    await w.find('input[type=search]').setValue('')
    await w.find('.ordine select').setValue('titolo')
    expect(codici(w)[0]).toBe('st28')
  })

  it('REQ-UI-20 pagine da 25', async () => {
    get.mockResolvedValueOnce(Array.from({ length: 60 }, (_, i) => ed({ id: i + 1, codice: `ed${i}`, titolo: `Edizione ${String(i).padStart(2, '0')}` })))
    const w = mount(CatalogoEdizioni)
    await flushPromises()
    expect(righe(w)).toHaveLength(25)
    expect(w.find('.pagine').text()).toContain('Pagina 1 di 3')
    const [prima, dopo] = w.findAll('.pagine button')
    expect(prima.attributes('disabled')).toBeDefined()
    await dopo.trigger('click'); await dopo.trigger('click')
    expect(righe(w)).toHaveLength(10)
    expect(w.find('.pagine').text()).toContain('Pagina 3 di 3')
    await prima.trigger('click')
    expect(w.find('.pagine').text()).toContain('Pagina 2 di 3')
    await w.find('input[type=search]').setValue('Edizione 1')                // un filtro riporta alla prima pagina
    expect(w.find('.pagine').exists()).toBe(false)
  })

  it('REQ-CON-07 REQ-CON-08 aggiorna il catalogo, importa, segue; mostra gli errori', async () => {
    const w = mount(CatalogoEdizioni)
    await flushPromises()
    const riga = (codice: string) => righe(w).find(r => r.find('code').text() === codice)!
    post.mockResolvedValueOnce({ task: 't', esito: { textor: { edizioni: 20, nuove: 1, cambiate: 0, non_piu_elencate: 0 } } })
    await w.find('.aggiorna').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('catalogo/aggiorna/', {})
    expect(w.find('[role=status]').text()).toBe('Textor: 20 edizioni, 1 nuove, 0 cambiate, 0 non più elencate')

    post.mockResolvedValueOnce({ task: 't', esito: { versione: 9, nuova: true } })
    expect(riga('ra04').find('.primaria').attributes('aria-label')).toBe('Importa «Vol. IV»')
    await riga('ra04').find('.primaria').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('catalogo/1/importa/', {})
    expect(w.find('[role=status]').text()).toBe('«Vol. IV»: importata la versione 9.')

    post.mockResolvedValueOnce({ task: 't', esito: { versione: 4, nuova: false } })
    expect(riga('pseudo-iamsilla-historia').find('.primaria').attributes('aria-label')).toBe('Aggiorna «Pseudo Iamsilla» dal portale')
    await riga('pseudo-iamsilla-historia').find('.primaria').trigger('click')
    await flushPromises()
    expect(w.find('[role=status]').text()).toContain('nessuna novità rispetto alla versione 4')

    post.mockResolvedValueOnce({ task: 't' })
    await riga('st28').find('.primaria').trigger('click')
    await flushPromises()
    expect(w.find('[role=status]').text()).toContain('in coda')

    post.mockResolvedValueOnce({ ...CATALOGO[0], segui: true })
    const segui = riga('ra04').findAll('.icona')[0]
    expect(segui.attributes('aria-pressed')).toBe('false')
    await segui.trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('catalogo/1/segui/', { segui: true })
    expect(w.find('[role=status]').text()).toContain('ogni notte')
    post.mockResolvedValueOnce({ ...CATALOGO[0], segui: false })
    await riga('ra04').findAll('.icona')[0].trigger('click')
    await flushPromises()
    expect(w.find('[role=status]').text()).toContain('non sarà più controllata')

    post.mockRejectedValueOnce(new Error('Mezzogiorno medievale: HTTP 404'))
    await riga('ra04').find('.primaria').trigger('click')
    await flushPromises()
    expect(w.find('[role=alert]').text()).toContain('404')

    post.mockResolvedValueOnce({ task: 't' })
    await w.find('.aggiorna').trigger('click')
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

  it('REQ-CON-07 REQ-UI-20 nell\'Amministrazione il catalogo è solo per gli amministratori; la ricerca arriva dall\'indirizzo', async () => {
    get.mockImplementation(async (path: string) => path === 'progetto/'
      ? { name: 'MSN', author: 'Alessandro De Troia', email: 'a@b', orcid: 'https://orcid.org/0009-0004-0661-6516', license: 'AGPL', plugins: [] }
      : ['decisioni/', 'proposte/', 'arricchimenti/moduli/'].includes(path) ? []
        : path === 'arricchimenti/' ? { results: [] } : structuredClone(CATALOGO))
    let { wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=edizioni')
    expect(wrapper.text()).toContain('riservato agli amministratori')
    expect(wrapper.find('.catalogo').exists()).toBe(false)
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false };
    ({ wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=edizioni&q=st28'))
    expect(wrapper.find('.catalogo').exists()).toBe(true)
    expect(codici(wrapper)).toEqual(['st28'])
  })
})

describe('Edizioni di fonti disattivate', () => {
  it('REQ-AGG-09 la riga dice che la fonte è disattivata e l\'aggiornamento sospeso', async () => {
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    get.mockResolvedValue([ed({ fonte: 9, fonte_slug: 'saba', versioni: 2, segui: true, fonte_attiva: false })])
    const w = mount(CatalogoEdizioni, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    expect(w.find('.nel-portale .tag.rifiutato').text()).toBe('disattivata: aggiornamento sospeso')
    azzeraSessione()
  })
})
