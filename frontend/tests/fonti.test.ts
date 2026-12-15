// Fonti e corpus come elenco per gruppi, con stato della revisione, gruppi e nomi scelti (REQ-UI-27).
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), modifica: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import ScegliFonti from '../src/components/ScegliFonti.vue'
import { anni, contaStati, filtraFonti, numero, numeroVolume, ordinaVolumi, ordineNelGruppo, quotaRivista, riassunto, statoRevisione } from '../src/fonti'
import { azzeraSessione, sessione } from '../src/sessione'
import FontiView from '../src/views/FontiView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const modifica = api.modifica as unknown as ReturnType<typeof vi.fn>
const elimina = api.elimina as unknown as ReturnType<typeof vi.fn>
const proposta = [{ portale: 'mezzogiorno-medievale', gruppo_catalogo: 'I Registri, un archivio per volume', fonti: [3, 4] }]

beforeEach(() => { get.mockReset(); post.mockReset(); modifica.mockReset(); elimina.mockReset() })
afterEach(() => azzeraSessione())
const admin = () => { sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false } }

describe('aiuti dell\'elenco', () => {
  it('REQ-UI-27 stato della revisione, filtri e conti', () => {
    const [iamsilla, vuota, iv, ii] = d.panoramica.fonti
    expect([iamsilla, vuota, iv, ii].map(statoRevisione)).toEqual(['da rivedere', 'non importata', 'rivista', 'senza anomalie'])
    expect(quotaRivista(iamsilla.revisione)).toBe(.4)
    expect(quotaRivista(ii.revisione)).toBe(1)
    expect(contaStati(d.panoramica.fonti)).toEqual({ '': 4, 'da rivedere': 1, rivista: 1, 'senza anomalie': 1, 'non importata': 1, disattivate: 1 })
    expect(filtraFonti(d.panoramica.fonti, 'cancelleria', '', d.panoramica.gruppi).map(f => f.id)).toEqual([3, 4])   // per nome del gruppo
    expect(filtraFonti(d.panoramica.fonti, 'delle donne', '').map(f => f.id)).toEqual([1])
    expect(filtraFonti(d.panoramica.fonti, 'registri angioini iv', '').map(f => f.id)).toEqual([3])        // anche il titolo del portale
    expect(filtraFonti(d.panoramica.fonti, '', 'disattivate').map(f => f.id)).toEqual([4])
    expect(riassunto([iamsilla, iv])).toEqual({ fonti: 2, totale: 13, riviste: 7, da_rivedere: 6, segnalate: 1, menzioni: 2420 })
    expect(ordineNelGruppo([iv, ii]).map(f => f.id)).toEqual([4, 3])
    expect(ordineNelGruppo([{ ...iv, ordine: null }, ii]).map(f => f.id)).toEqual([4, 3])
    expect(anni(['1266-01-01', '1270-12-31'])).toBe('1266–1270')
    expect(anni(['1266-01-01', null])).toBe('1266')
    expect(anni([null, '1270-12-31'])).toBe('–1270')
    expect(anni([null, null])).toBe('')
    expect(numero(1234567)).toBe('1.234.567')
  })

  it('REQ-UI-27 numero del volume, romano o arabo, e ordine proposto', () => {
    expect(numeroVolume('Registri angioini IV (1266-1270)')).toBe(4)
    expect(numeroVolume('I Registri della cancelleria angioina, XLIX')).toBe(49)
    expect(numeroVolume('I Fascicoli')).toBeNull()
    expect(numeroVolume('Codice diplomatico Barese. XIII: Le pergamene')).toBe(13)
    expect(numeroVolume('C. Minieri Riccio, Diario angioino 1284-1285')).toBeNull()
    expect(numeroVolume('Volume 12')).toBe(12)
    const v = (nome: string) => ({ nome })
    expect(ordinaVolumi([v('Registri X'), v('Indice'), v('Registri II'), v('Registri IX'), v('Appendice')]).map(x => x.nome))
      .toEqual(['Registri II', 'Registri IX', 'Registri X', 'Appendice', 'Indice'])
    expect(ordinaVolumi([v('Registri II b'), v('Registri II a')]).map(x => x.nome)).toEqual(['Registri II a', 'Registri II b'])
  })
})

describe('Fonti e corpus', () => {
  it('REQ-UI-27 i gruppi sono chiusi; si aprono, e la ricerca e i filtri li aprono da sé', async () => {
    simulaApi(api as never, { 'fonti/panoramica/': d.panoramica })
    const { wrapper } = await monta(FontiView)
    const apri = wrapper.find('button.apri')
    expect(apri.attributes('aria-expanded')).toBe('false')
    expect(apri.text()).toContain('Registri della cancelleria angioina')
    expect(apri.text()).toContain('2 fonti')
    expect(wrapper.find('.riassunto').text()).toContain('0 da rivedere')
    expect(wrapper.text()).not.toContain('Reg. Ang. IV')
    expect(wrapper.find('#senza-gruppo').text()).toContain('Senza gruppo')
    await apri.trigger('click')
    expect(wrapper.text()).toContain('Un volume per fonte')
    expect(wrapper.findAll('.gruppo:not(.libere) li.fonte h3 .nome').map(x => x.text())).toEqual(['Registri angioini II', 'Reg. Ang. IV'])
    expect(wrapper.find('.tag.tenue').attributes('title')).toContain('Registri angioini IV (1266-1270)')
    await apri.trigger('click')
    expect(apri.attributes('aria-expanded')).toBe('false')
    await wrapper.find('.cerca input').setValue('reg. ang')
    expect(apri.attributes('aria-expanded')).toBe('true')
    expect(apri.text()).toContain('1 di 2 fonti')
    expect(wrapper.find('#senza-gruppo').exists()).toBe(false)
    await wrapper.find('.cerca input').setValue('')
    const filtri = wrapper.findAll('.filtri .chip')
    expect(filtri.map(f => f.text())).toEqual(['Tutte 4', 'Da rivedere 1', 'Riviste 1', 'Senza anomalie 1', 'Non importate 1', 'Disattivate 1'])
    await filtri[1].trigger('click')
    expect(filtri[1].attributes('aria-pressed')).toBe('true')
    expect(wrapper.findAll('li.fonte')).toHaveLength(1)
    expect(wrapper.find('button.apri').exists()).toBe(false)
    await wrapper.find('.cerca input').setValue('nessuna fonte così')
    expect(wrapper.find('.vuoto').text()).toBe('Nessuna fonte con questi criteri.')
    expect(wrapper.find('.barra').text()).not.toContain('Nuovo gruppo')                       // solo amministratori
  })

  it('REQ-UI-27 senza gruppi: un solo elenco «Fonti»', async () => {
    simulaApi(api as never, { 'fonti/panoramica/': { gruppi: [], fonti: d.panoramica.fonti.map(f => ({ ...f, gruppo: null })) } })
    const { wrapper } = await monta(FontiView)
    expect(wrapper.find('#senza-gruppo').text()).toMatch(/^Fonti/)
    expect(wrapper.find('.conto').text()).toBe('4 fonti')
  })

  it('REQ-UI-27 un amministratore sceglie un nome e torna a quello del portale', async () => {
    admin()
    simulaApi(api as never, { 'fonti/panoramica/': d.panoramica, 'gruppi/proposte/': [] })
    post.mockResolvedValue({ nome: 'x' })
    const { wrapper } = await monta(FontiView)
    await wrapper.find('button.apri').trigger('click')
    const iv = wrapper.findAll('li.fonte').find(l => l.text().includes('Reg. Ang. IV'))!
    await iv.find('button[aria-label="Cambia il nome: Reg. Ang. IV"]').trigger('click')
    expect(iv.find('.rinomina').text()).toContain('Dal portale: «Registri angioini IV (1266-1270)»')
    await iv.find('.rinomina input').setValue('Registri, vol. IV')
    await iv.find('.rinomina').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('fonti/3/nome/', { nome: 'Registri, vol. IV' })
    expect(get).toHaveBeenCalledTimes(4)                                   // panoramica e proposte, due volte
    const di_nuovo = wrapper.findAll('li.fonte').find(l => l.text().includes('Reg. Ang. IV'))!
    await di_nuovo.find('button[aria-label^="Cambia il nome"]').trigger('click')
    await di_nuovo.find('.ripristina').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('fonti/3/nome/', { nome: '' })
    // errore e annulla
    post.mockRejectedValueOnce(new Error('il nome può avere al massimo 300 caratteri'))
    const ii = wrapper.findAll('li.fonte').find(l => l.text().includes('Registri angioini II'))!
    await ii.find('button[aria-label^="Cambia il nome"]').trigger('click')
    expect(ii.find('.ripristina').exists()).toBe(false)                   // nome del portale: niente da ripristinare
    await ii.find('.rinomina').trigger('submit')
    await flushPromises()
    expect(ii.find('.rinomina .error').text()).toContain('300 caratteri')
    await ii.find('.rinomina button[aria-label="Annulla"]').trigger('click')
    expect(ii.find('.rinomina').exists()).toBe(false)
  })

  it('REQ-UI-27 un amministratore sposta una fonte in un gruppo o fuori', async () => {
    admin()
    simulaApi(api as never, { 'fonti/panoramica/': d.panoramica, 'gruppi/proposte/': [] })
    post.mockResolvedValue({})
    const { wrapper } = await monta(FontiView)
    const iamsilla = () => wrapper.findAll('li.fonte').find(l => l.text().includes('Pseudo-Iamsilla'))!
    await iamsilla().find('button[aria-label^="Metti in un gruppo"]').trigger('click')
    const scelta = iamsilla().find('.sposta select')
    expect(iamsilla().find('.sposta button[type="submit"]').attributes('disabled')).toBeDefined()
    await scelta.setValue('5')
    await iamsilla().find('.sposta').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('fonti/1/gruppo/', { gruppo: 5 })
    await iamsilla().find('button[aria-label^="Metti in un gruppo"]').trigger('click')
    post.mockRejectedValueOnce(new Error('gruppo non trovato'))
    await iamsilla().find('.sposta select').setValue('5')
    await iamsilla().find('.sposta').trigger('submit')
    await flushPromises()
    expect(iamsilla().find('.sposta .error').text()).toBe('gruppo non trovato')
    await iamsilla().find('.sposta button.tenue').trigger('click')
    expect(iamsilla().find('.sposta').exists()).toBe(false)
  })

  it('REQ-UI-27 nessun gruppo: lo spostamento lo dice', async () => {
    admin()
    simulaApi(api as never, { 'fonti/panoramica/': { gruppi: [], fonti: [d.panoramica.fonti[0]] }, 'gruppi/proposte/': [] })
    const { wrapper } = await monta(FontiView)
    await wrapper.find('button[aria-label^="Metti in un gruppo"]').trigger('click')
    expect(wrapper.find('.sposta').text()).toContain('Non ci sono ancora gruppi')
  })

  it('REQ-UI-27 dal catalogo si crea un gruppo, in ordine di volume', async () => {
    admin()
    simulaApi(api as never, { 'fonti/panoramica/': { ...d.panoramica, gruppi: [], fonti: d.panoramica.fonti.map(f => ({ ...f, gruppo: null })) },
      'gruppi/proposte/': proposta })
    post.mockResolvedValue({ id: 6, slug: 'r', nome: 'I Registri, un archivio per volume', descrizione: '' })
    const { wrapper } = await monta(FontiView)
    expect(wrapper.find('.proposte').text()).toContain('2 fonti importate in «I Registri, un archivio per volume»')
    await wrapper.find('.proposte button').trigger('click')
    const editor = wrapper.find('form.editor')
    expect((editor.find('input').element as HTMLInputElement).value).toBe('I Registri, un archivio per volume')
    expect(editor.findAll('.ordine .titolo').map(x => x.text())).toEqual(['Registri angioini II', 'Reg. Ang. IV'])
    expect(wrapper.find('.proposte').exists()).toBe(false)
    await editor.find('input').setValue('Registri della cancelleria angioina')
    await editor.trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('gruppi/', { nome: 'Registri della cancelleria angioina', descrizione: '', fonti: [4, 3] })
    expect(wrapper.find('form.editor').exists()).toBe(false)
  })

  it('REQ-UI-27 nuovo gruppo: si cercano le fonti, si ordinano, si tolgono', async () => {
    admin()
    simulaApi(api as never, { 'fonti/panoramica/': d.panoramica, 'gruppi/proposte/': proposta })
    post.mockRejectedValueOnce(new Error('serve il nome del gruppo'))
    const { wrapper } = await monta(FontiView)
    const nuovo = wrapper.findAll('.barra button').find(b => b.text() === 'Nuovo gruppo')!
    await nuovo.trigger('click')
    expect(nuovo.attributes('aria-pressed')).toBe('true')
    const editor = wrapper.find('form.editor')
    expect(editor.attributes('aria-label')).toBe('Nuovo gruppo di fonti')
    await editor.find('.scegli-fonti input').setValue('reg')
    await editor.find('.scegli-fonti .trovate button').trigger('click')
    await editor.find('.scegli-fonti input').setValue('reg')
    await editor.find('.scegli-fonti .trovate button').trigger('click')
    await editor.find('.scegli-fonti input').setValue('pseudo')
    await editor.find('.scegli-fonti .trovate button').trigger('click')
    const titoli = () => editor.findAll('.ordine .titolo').map(x => x.text())
    expect(titoli()).toEqual(['Reg. Ang. IV', 'Registri angioini II', 'Pseudo-Iamsilla, Historia'])
    expect(editor.text()).toContain('2 fonti lasciano il gruppo in cui sono ora')
    await editor.findAll('.azioni button').find(b => b.text() === 'Ordina per volume')!.trigger('click')
    expect(titoli()).toEqual(['Registri angioini II', 'Reg. Ang. IV', 'Pseudo-Iamsilla, Historia'])
    await editor.find('button[aria-label="Sposta su: Pseudo-Iamsilla, Historia"]').trigger('click')
    expect(titoli()).toEqual(['Registri angioini II', 'Pseudo-Iamsilla, Historia', 'Reg. Ang. IV'])
    await editor.find('button[aria-label="Sposta giù: Registri angioini II"]').trigger('click')
    expect(titoli()[0]).toBe('Pseudo-Iamsilla, Historia')
    await editor.find('button[aria-label="Togli dal gruppo: Pseudo-Iamsilla, Historia"]').trigger('click')
    expect(editor.text()).toContain('2 fonti lasciano')
    expect(editor.find('.scegli-fonti .scelte').exists()).toBe(false)              // le scelte sono nell'elenco ordinato
    await editor.find('button[aria-label="Togli dal gruppo: Registri angioini II"]').trigger('click')
    expect(titoli()).toEqual(['Reg. Ang. IV'])
    expect(editor.text()).toContain('Una fonte lascia il gruppo in cui è ora')
    await editor.find('input').setValue('Gruppo di prova')
    await editor.trigger('submit')
    await flushPromises()
    expect(editor.find('.error').text()).toBe('serve il nome del gruppo')
    await editor.find('button[aria-label="Chiudi senza salvare"]').trigger('click')
    expect(wrapper.find('form.editor').exists()).toBe(false)
    expect(wrapper.find('.proposte').exists()).toBe(true)
    await nuovo.trigger('click'); await nuovo.trigger('click')                    // il secondo clic chiude
    expect(wrapper.find('form.editor').exists()).toBe(false)
  })

  it('REQ-UI-27 si cambia e si scioglie un gruppo; le fonti restano', async () => {
    admin()
    simulaApi(api as never, { 'fonti/panoramica/': d.panoramica, 'gruppi/proposte/': [] })
    modifica.mockResolvedValue({ ...d.panoramica.gruppi[0], nome: 'Registri angioini' })
    elimina.mockResolvedValue(undefined)
    const { wrapper } = await monta(FontiView)
    await wrapper.find('button[aria-label^="Cambia il gruppo"]').trigger('click')
    const editor = wrapper.find('form.editor')
    expect(editor.attributes('aria-label')).toBe('Cambia il gruppo Registri della cancelleria angioina')
    expect(editor.findAll('.ordine .titolo').map(x => x.text())).toEqual(['Registri angioini II', 'Reg. Ang. IV'])
    expect(editor.text()).not.toContain('lasciano')
    await editor.trigger('submit')
    await flushPromises()
    expect(modifica).toHaveBeenCalledWith('gruppi/5/', { nome: 'Registri della cancelleria angioina', descrizione: 'Un volume per fonte', fonti: [4, 3] })
    const sciogli = wrapper.find('button[aria-label^="Sciogli il gruppo"]')
    await sciogli.trigger('click')
    expect(wrapper.find('.conferma').text()).toContain('Le fonti restano, senza gruppo.')
    await wrapper.find('.conferma button.tenue').trigger('click')
    expect(wrapper.find('.conferma').exists()).toBe(false)
    await sciogli.trigger('click')
    await wrapper.find('.conferma .pericolo').trigger('click')
    await flushPromises()
    expect(elimina).toHaveBeenCalledWith('gruppi/5/')
    elimina.mockRejectedValueOnce(new Error('403'))
    await wrapper.find('button[aria-label^="Sciogli il gruppo"]').trigger('click')
    await wrapper.find('.conferma .pericolo').trigger('click')
    await flushPromises()
    expect(wrapper.find('.error').text()).toBe('403')
  })

  it('REQ-UI-27 un gruppo vuoto si vede dagli amministratori; le proposte possono mancare', async () => {
    admin()
    get.mockImplementation(async (path: string) => {
      if (path === 'fonti/panoramica/') return { ...d.panoramica, fonti: d.panoramica.fonti.map(f => ({ ...f, gruppo: null })) }
      throw new Error('500')
    })
    const { wrapper } = await monta(FontiView)
    await wrapper.find('button.apri').trigger('click')
    expect(wrapper.text()).toContain('Nessuna fonte nel gruppo')
    expect(wrapper.find('.proposte').exists()).toBe(false)
  })

  it('REQ-UI-27 l\'indicatore di qualità segnala un errore', async () => {
    simulaApi(api as never, { 'fonti/panoramica/': d.panoramica })
    const { wrapper } = await monta(FontiView)
    await wrapper.find('button[aria-label^="Indicatori di qualità"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('.error').text()).toContain('404')
  })
})

describe('Scegliere un gruppo intero', () => {
  it('REQ-UI-27 in Esplora un gruppo si trova per nome e aggiunge tutte le sue fonti', async () => {
    const edizioni = [{ id: 1, titolo: 'Registri II', portale: 'MM', tipo: 'documentaria' }, { id: 2, titolo: 'Registri IV', portale: 'MM', tipo: 'documentaria' },
      { id: 3, titolo: 'Cronaca', portale: 'Textor', tipo: 'narrativa' }]
    const gruppi = [{ id: 9, nome: 'Cancelleria angioina', edizioni: [1, 2, 99] }, { id: 8, nome: 'Altro', edizioni: [] }]
    const w = mount(ScegliFonti, { props: { edizioni, scelte: [2], gruppi } })
    await w.find('input').setValue('cancell')
    const voci = w.findAll('.trovate li')
    expect(voci[0].text()).toContain('Cancelleria angioina · gruppo · 1 fonte')
    await w.find('input').trigger('keydown', { key: 'Enter' })
    expect(w.emitted('aggiungi')).toEqual([[1]])
    await w.setProps({ scelte: [] })
    await w.find('input').setValue('cancell')
    expect(w.find('.gruppo').text()).toContain('2 fonti')
    await w.find('.gruppo button').trigger('click')
    expect(w.emitted('aggiungi')!.slice(1)).toEqual([[1], [2]])
    await w.find('input').setValue('altro')
    expect(w.find('.trovate').exists()).toBe(false)                        // gruppo senza fonti disponibili
    await w.find('input').setValue('cronaca')
    await w.find('input').trigger('keydown', { key: 'Enter' })
    expect(w.emitted('aggiungi')!.at(-1)).toEqual([3])
  })
})
