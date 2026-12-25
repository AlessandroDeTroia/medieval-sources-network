// Le tre date di un'affermazione (REQ-MOD-06): mostrate insieme, e la data del fatto scritta da uno studioso.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import DataDelFatto from '../src/components/DataDelFatto.vue'
import NuovaRelazione from '../src/components/NuovaRelazione.vue'
import TreDate from '../src/components/TreDate.vue'
import { datazione } from '../src/fonti'
import { azzeraSessione } from '../src/sessione'
import { intervallo, type TreDate as Date3 } from '../src/tre-date'
import LettoreView from '../src/views/LettoreView.vue'
import SchedaView from '../src/views/SchedaView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const post = api.post as unknown as ReturnType<typeof vi.fn>
const DATE: Date3 = {
  fatto: { da: '1254-01-01', a: '1254-12-31', certezza: 'low', origine: 'passo' },
  documento: { da: '1270-05-03', a: '1270-05-03', certezza: 'high' },
  redazione: { da: '1280-01-01', a: '1285-12-31', certezza: '', origine: 'tei' }, avvisi: [],
}
const righe = (w: { findAll: (s: string) => { text: () => string }[] }) => w.findAll('.tre-date dl > div').map(x => x.text().replace(/\s+/g, ' '))
const REL = { id: 5, status: 'non verificato', date: { ...DATE, fatto: { ...DATE.documento, origine: 'documento' } }, date_nota: '', date_da: null } as unknown as api.Relazione

beforeEach(() => { azzeraSessione(); post.mockReset() })

describe('Le tre date insieme', () => {
  it('REQ-MOD-06 intervalli: anni interi in breve, estremi soli detti a parole', () => {
    expect(intervallo('1254-01-01', '1254-12-31')).toBe('1254')
    expect(intervallo('1254-01-01', '1256-12-31')).toBe('1254–1256')
    expect(intervallo('0954-01-01', '0954-12-31')).toBe('954')
    expect(intervallo('1254-05-03', '1254-05-03')).toBe('1254-05-03')
    expect(intervallo('1254-01-01', '1254-05-31')).toBe('1254-01-01 – 1254-05-31')
    expect(intervallo('1254-01-01', '1254-01-01')).toBe('1254-01-01')
    expect(intervallo(null, '1270-12-31')).toBe('entro il 1270')
    expect(intervallo('1254-01-01', null)).toBe('dal 1254 in poi')
    expect(intervallo(null, null)).toBe('')
  })

  it('REQ-MOD-06 fatto, documento e redazione, ciascuno con la sua certezza e da dove viene', () => {
    expect(righe(mount(TreDate, { props: { date: DATE } }))).toEqual(['Fatto1254 (dal passo, certezza bassa)',
      'Documento1270-05-03 (certezza alta)', 'Redazione dell\'opera1280–1285 (dall\'intestazione TEI, certezza non dichiarata)'])
  })

  it('REQ-MOD-06 ciò che non si sa si dice, e un fatto posteriore al testo è segnalato', () => {
    const vuota = { da: null, a: null, certezza: '' }
    const w = mount(TreDate, { props: { date: { fatto: { ...DATE.documento, origine: 'documento' }, documento: DATE.documento, redazione: { ...vuota, origine: '' } } } })
    expect(righe(w)).toEqual(['Fattonon detta: vale quella del documento', 'Documento1270-05-03 (certezza alta)', 'Redazione dell\'operanon nota'])
    const senza = mount(TreDate, { props: { date: { fatto: { ...vuota, origine: 'documento' }, documento: vuota, redazione: DATE.redazione } } })
    expect(righe(senza).slice(0, 2)).toEqual(['Fattonon detta', 'Documentosenza data propria'])
    const dopo = mount(TreDate, { props: { date: { ...DATE, avvisi: ['dopo_il_documento'] } } })
    expect(dopo.find('.avviso').text()).toBe('Il fatto risulta posteriore al documento che lo attesta.')
  })

  it('REQ-MOD-06 la certezza della redazione si legge anche tra le fonti', () => {
    expect(datazione({ copertura: ['1258-01-01', '1266-12-31'], redazione: ['1285-01-01', '1285-12-31'],
      datazione: { copertura: 'tei', redazione: 'tei', redazione_certezza: 'medium', nota: '' } }).testo)
      .toBe('1258–1266 (dall\'intestazione TEI), redatta 1285 (certezza media)')
  })

  it('REQ-MOD-06 nella scheda, accanto a ogni relazione', async () => {
    const profilo = structuredClone(d.profilo)
    profilo.relazioni[0].date = DATE
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/profilo/': profilo })
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11?vista=relazioni')
    await flushPromises()
    expect(righe(wrapper)[0]).toBe('Fatto1254 (dal passo, certezza bassa)')
    wrapper.unmount()
  })

  it('REQ-MOD-06 nel lettore, per il passo della menzione scelta', async () => {
    const testo = structuredClone(d.testo) as api.TextPage
    testo.fonte = { titolo: 'x', curatori: '', portale: '', indirizzo: '', licenza: '', versione: '', redazione: DATE.redazione }
    testo.documents[0].segments[0].data = { da: '1254-01-01', a: '1254-12-31', certezza: 'low' }
    simulaApi(api as never, { 'versioni/1/testo/': testo })
    const { wrapper } = await monta(LettoreView, { version: '1' })
    await flushPromises()
    await wrapper.find('.testo-fonte .m-person, .testo-fonte .m-place').trigger('click')
    expect(righe(wrapper)[0]).toBe('Fatto1254 (dal passo, certezza bassa)')
    expect(righe(wrapper)).toHaveLength(3)
    wrapper.unmount()
  })
})

describe('La data del fatto scritta da uno studioso', () => {
  it('REQ-MOD-06 si scrive con certezza e nota, e la relazione da rivedere si convalida', async () => {
    const w = mount(DataDelFatto, { props: { relazione: REL } })
    await w.find('button').trigger('click')
    expect(w.text()).toContain('la relazione è anche convalidata')
    const [da, a, nota] = w.findAll('input')
    await da.setValue('ieri'); await w.find('form').trigger('submit')
    expect(w.find('[role=alert]').text()).toContain('Data non valida')
    await da.setValue('1256'); await a.setValue('1254'); await w.find('form').trigger('submit')
    expect(w.find('[role=alert]').text()).toContain('prima dell\'inizio')
    await da.setValue('1254'); await a.setValue(''); await w.find('form').trigger('submit')
    expect(w.find('[role=alert]').text()).toContain('nota')
    expect(post).not.toHaveBeenCalled()
    await nota.setValue('lo dice il passo'); await w.find('select').setValue('high')
    post.mockResolvedValueOnce({ ...REL, status: 'convalidato' })
    await w.find('form').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('relazioni/5/data/', { da: '1254-01-01', a: '1254-12-31', certezza: 'high', nota: 'lo dice il passo' })
    expect(w.emitted('datata')).toHaveLength(1)
    expect(w.find('form').exists()).toBe(false)
  })

  it('REQ-MOD-06 si toglie, e un rifiuto del server si legge', async () => {
    const w = mount(DataDelFatto, { props: { relazione: { ...REL, date_nota: 'mia', date_da: 'admin',
      date: { ...DATE, fatto: { ...DATE.fatto, origine: 'studioso' } } } as api.Relazione } })
    expect(w.text()).toContain('mia (admin)')
    post.mockRejectedValueOnce(new Error('la relazione è rifiutata'))
    const togli = w.findAll('button').find(b => b.text().includes('Togli'))!
    await togli.trigger('click'); await flushPromises()
    expect(w.find('[role=alert]').text()).toBe('la relazione è rifiutata')
    post.mockResolvedValueOnce(REL)
    await togli.trigger('click'); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('relazioni/5/data/', { togli: true })
    expect(w.emitted('datata')).toHaveLength(1)
  })

  it('REQ-MOD-06 si dà anche mentre si aggiunge una relazione dal Lettore', async () => {
    simulaApi(api as never, { 'livelli/': { livelli: [], regole: {}, tipi: [{ codice: 'zio-di', etichetta: 'zio di', inverso: '', livelli: [], oggetto: 'persona', simmetrico: false }] } })
    const m = (entity: number, label: string): api.Mention => ({ start: 0, end: 1, surface: label, entity, kind: 'person', label, provenance: 'prov-edition', cert: 'high' })
    const { wrapper } = await monta(NuovaRelazione, { segmento: 4, soggetto: m(1, 'A'), menzioni: [m(1, 'A'), m(2, 'B')] })
    await flushPromises()
    await wrapper.find('select[aria-label="Altra scheda del passo"]').setValue('2')
    await wrapper.find('select[aria-label="Tipo di relazione"]').setValue('zio-di')
    const [da, a] = wrapper.findAll('fieldset input')
    await a.setValue('1256'); await wrapper.find('form').trigger('submit'); await flushPromises()
    expect(wrapper.find('.error').text()).toContain('Data del fatto non valida')
    await da.setValue('1254')
    post.mockResolvedValueOnce({ ...REL, soggetto: { label: 'A' }, oggetto: { label: 'B' }, tipo_etichetta: 'zio di' })
    await wrapper.find('form').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('relazioni/', expect.objectContaining({ data: { da: '1254-01-01', a: '1256-12-31', certezza: 'medium' } }))
    wrapper.unmount()
  })
})
