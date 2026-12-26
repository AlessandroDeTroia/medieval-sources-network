// «Solo persone in vita» in Esplora (REQ-ANA-35).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import { descriviVita, morteNelPeriodo } from '../src/esplora'
import { azzeraSessione } from '../src/sessione'
import EsploraView from '../src/views/EsploraView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
beforeEach(() => { get.mockReset(); azzeraSessione() })

const galvano = { da: 1210, a: 1268, nascita: [1210, 1210], morte: [1268, 1268], floruit: null, archivi: ['norman-sicily'] } as api.DateVita
const federico = { da: 1194, a: 1250, nascita: [1194, 1194], morte: [1250, 1250], floruit: null } as api.DateVita
function conVita(p: Record<string, string>, conDate = 2) {
  const e = d.esplorazione()
  e.disponibili = { ...e.disponibili, persone_totali: 60, persone_con_date_di_vita: conDate }
  e.vita = { modo: (p.vita as api.ModoVita) || null, durata_massima: 100, date: { 12: galvano }, senza_date: p.vita === 'note' ? 0 : 2,
    ...(p.vita ? { tolte: [{ id: 99, label: 'Federico II', menzioni: 5, ...federico }], tolte_totale: 1, tolte_in_parte: 3,
      tolte_senza_date: p.vita === 'note' ? 41 : 0 } : {}) }
  return e
}
const risposte = (conDate = 2) => ({ 'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni),
  'esplora/': (p: Record<string, string>) => conVita(p, conDate) })
const ultima = () => get.mock.calls.filter(c => c[0] === 'esplora/').at(-1)![1] as Record<string, string>

describe('Solo persone in vita', () => {
  it('REQ-ANA-35 spenta all\'inizio; accesa chiede la rete, sta nell\'indirizzo e dice chi è uscito e chi resta senza date', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?dal=1255&al=1260')
    expect(ultima().vita).toBeUndefined()
    expect(wrapper.find('.nota-vita').exists()).toBe(false)
    await wrapper.find('.solo-in-vita.aggiungi').trigger('click')
    await vi.waitFor(() => expect(router.currentRoute.value.query.vita).toBe('possibili'))
    await vi.waitFor(() => expect(wrapper.find('.esito-vita').text()).toBe('1 tolta'))
    expect(wrapper.find('.comandi-tempo .check').text()).toBe('anche senza date (2)')
    expect(ultima().vita).toBe('possibili')
    expect(wrapper.find('.etichette .vita').text()).toContain('solo persone in vita')
    expect(wrapper.find('.nota-vita').text()).toContain('Federico II (1194–1250)')
    expect(wrapper.find('.nota-vita').text()).toContain('3 persone contano solo nei documenti degli anni in cui erano in vita')
    await wrapper.find('button[aria-label^="Esporta"]').trigger('click')
    await vi.waitFor(() => expect(wrapper.find('dl.scheda').text()).toContain('Solo persone in vita secondo le date degli archivi esterni: 1 tolte; 2 mostrate senza date note'))
    await wrapper.find('.etichette .vita .togli').trigger('click')
    await vi.waitFor(() => expect(router.currentRoute.value.query.vita).toBeUndefined())
  })

  it('REQ-ANA-35 si possono togliere anche le persone senza date', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?dal=1255&al=1260&vita=possibili')
    const spunta = wrapper.findAll('label.check').find(l => l.text().includes('anche senza date'))!.find('input')
    expect((spunta.element as HTMLInputElement).checked).toBe(true)
    await spunta.setValue(false)
    await vi.waitFor(() => expect(router.currentRoute.value.query.vita).toBe('note'))
    await vi.waitFor(() => expect(wrapper.find('.esito-vita').text()).toBe('42 tolte'))
  })

  it('REQ-ANA-35 senza periodo avvisa anche se una parte dei documenti è datata; con il periodo offre le date ereditate', async () => {
    const eredi = (p: Record<string, string>) => {
      const e = conVita(p)
      e.disponibili.documenti = { totale: 5, datati: 3, non_datati: 2, date_ereditate: { origini: { documento: 3, fonte: 2 }, ampiezza_media_ereditate_anni: 9 } }
      e.esclusi = { documenti_non_datati: p.dal && !p.date ? 2 : 0, documenti_fuori_periodo: 0, periodo: !!p.dal }
      return e
    }
    simulaApi(api as never, { ...risposte(), 'esplora/': eredi })
    const { wrapper } = await monta(EsploraView, {}, '/esplora?vita=possibili')
    expect(wrapper.text()).toMatch(/chi è citato nei 2\s+documenti senza data resta sempre/)
    expect(wrapper.find('.periodo-cronache').exists()).toBe(false)
    const { wrapper: w2, router } = await monta(EsploraView, {}, '/esplora?dal=1265&al=1267&vita=possibili')
    expect(w2.text()).not.toContain('Scegli un periodo')
    await w2.find('.periodo-cronache .spiegazione button').trigger('click')
    await vi.waitFor(() => expect(router.currentRoute.value.query.date).toBe('ereditate'))
    await vi.waitFor(() => expect(w2.find('.periodo-cronache').exists()).toBe(false))
  })

  it('REQ-ANA-35 senza periodo né documenti datati si dice che cosa manca; senza date nell\'ambito la scelta non c\'è', async () => {
    simulaApi(api as never, { ...risposte(), 'esplora/': (p: Record<string, string>) => {
      const e = conVita(p); e.disponibili.anni = null; return e } })
    const { wrapper } = await monta(EsploraView, {}, '/esplora?vita=possibili')
    expect(wrapper.text()).toContain('Scegli un periodo')
    get.mockReset()
    simulaApi(api as never, risposte(0))
    const { wrapper: w2 } = await monta(EsploraView, {}, '/esplora')
    expect(w2.find('.solo-in-vita').exists()).toBe(false)
  })

  it('REQ-ANA-35 chi muore dentro il periodo resta segnato con l\'anno, solo con la modalità accesa', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora?dal=1265&al=1269&vita=possibili', { GraphCanvas: false })
    await vi.waitFor(() => expect(wrapper.find('.morti-nel-periodo').text()).toContain('(1268)'))
    await vi.waitFor(() => expect(wrapper.find('.legenda-morti').text()).toContain('morte nel periodo'))
    for (const indirizzo of ['/esplora?dal=1265&al=1269', '/esplora?dal=1255&al=1267&vita=possibili', '/esplora?vita=possibili']) {
      const { wrapper: w } = await monta(EsploraView, {}, indirizzo, { GraphCanvas: false })
      await vi.waitFor(() => expect(w.find('.grafo-canvas').exists()).toBe(true))
      expect(w.find('.legenda-morti').exists()).toBe(false)
    }
  })

  it('REQ-ANA-35 la morte cade nel periodo solo se vi cade per intero', () => {
    expect(morteNelPeriodo(galvano, 1268, 1268)).toBe('1268')
    expect(morteNelPeriodo(galvano, null, 1270)).toBe('1268')
    expect(morteNelPeriodo(galvano, null, null)).toBe('')
    expect(morteNelPeriodo({ ...galvano, morte: [1265, 1270] }, 1260, 1267)).toBe('')
    expect(morteNelPeriodo({ ...galvano, morte: [1265, 1266] }, 1260, 1267)).toBe('1265/1266')
    expect(morteNelPeriodo({ ...galvano, morte: null }, 1260, 1267)).toBe('')
    expect(morteNelPeriodo({ ...galvano, morte: [1267, null] }, 1260, 1270)).toBe('')
  })

  it('REQ-ANA-35 indirizzo e parole delle date', () => {
    expect(api.exploreParams({ ...api.EMPTY_QUERY, vita: 'note' })).toEqual({ vita: 'note' })
    expect(api.exploreParams(api.EMPTY_QUERY)).toEqual({})
    expect(api.parseExplore({ vita: 'boh' }).vita).toBe('')
    expect(descriviVita(galvano)).toBe('1210–1268')
    expect(descriviVita({ ...galvano, morte: [1201, 1300] })).toBe('nascita 1210, morte tra il 1201 e il 1300')
    expect(descriviVita({ ...galvano, morte: null })).toBe('nascita 1210, morte non nota')
    expect(descriviVita({ ...galvano, nascita: null })).toBe('nascita non nota, morte 1268')
    expect(descriviVita({ ...galvano, nascita: null, morte: null, floruit: [1240, 1240] })).toBe('attività 1240')
    expect(descriviVita({ ...galvano, morte: [1267, null] })).toBe('nascita 1210, morte non prima del 1267')
    expect(descriviVita({ ...galvano, nascita: [null, 1200] })).toBe('nascita non oltre il 1200, morte 1268')
  })
})
