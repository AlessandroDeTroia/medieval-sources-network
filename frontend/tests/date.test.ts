// Date ereditate in Esplora, nella linea del tempo e nel Lettore (REQ-ARR-26, REQ-ANA-26).
import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import TimeLine from '../src/components/TimeLine.vue'
import { azzeraSessione } from '../src/sessione'
import EsploraView from '../src/views/EsploraView.vue'
import LettoreView from '../src/views/LettoreView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>

beforeEach(() => { get.mockReset(); azzeraSessione() })

function conEreditate(p: Record<string, string> = {}) {
  const e = d.esplorazione()
  e.disponibili = {
    ...e.disponibili, anni: { min: 1266, max: 1270 }, anni_con_ereditate: { min: 1210, max: 1285 },
    documenti: { totale: 10, datati: 2, non_datati: 8, date_ereditate: { origini: { documento: 2, fonte: 7, nessuna: 1 }, ampiezza_media_ereditate_anni: 9.7 } },
    linea_del_tempo: [{ anno: 1210, documenti: 0, ereditati: 0.2 }, { anno: 1268, documenti: 1, ereditati: 3 }, { anno: 1270, documenti: 1, ereditati: 3 }],
  }
  e.esclusi = { documenti_non_datati: p.date === 'ereditate' ? 0 : 7, documenti_fuori_periodo: 0, periodo: !!p.dal }
  e.date = p.date === 'ereditate'
    ? { modo: 'ereditate', documenti_con_data_ereditata: 7, origini: { fonte: 7 }, quota_peso_ereditato: 0.985 }
    : { modo: 'proprie', documenti_con_data_ereditata: 0, origini: {}, quota_peso_ereditato: 0 }
  return e
}
const risposte = () => ({ 'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni),
  'esplora/': (p: Record<string, string>) => conEreditate(p) })

describe('Date ereditate in Esplora', () => {
  it('REQ-ARR-26 REQ-ANA-26 la scelta c\'è, spenta; con il periodo si dice che cosa resta fuori', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora?dal=1268&al=1268')
    const t = wrapper.text()
    expect(t).toContain('usa anche le date ereditate')
    expect(t).toContain('7 documenti senza data propria hanno la data della fonte o della raccolta, larga in media 9,7 anni')
    expect(t).toContain('Nella linea del tempo sono in chiaro; nel periodo non entrano')
    expect(t).toContain('Con le date ereditate ne entrerebbero alcuni')
    expect(wrapper.find('.problemi-date').exists()).toBe(false)
    const ultima = get.mock.calls.filter(c => c[0] === 'esplora/').at(-1)![1] as Record<string, string>
    expect(ultima.date).toBeUndefined()
  })

  it('REQ-ARR-26 REQ-ANA-26 accese: richiesta, indirizzo, avvertenze, quota del peso, etichetta e scheda esportata', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?dal=1268&al=1268')
    const box = wrapper.findAll('.check input').find(i => (i.element.parentElement?.textContent ?? '').includes('date ereditate'))!
    await box.setValue(true)
    await vi.waitFor(() => expect(router.currentRoute.value.query.date).toBe('ereditate'))
    await vi.waitFor(() => expect(wrapper.find('.problemi-date').exists()).toBe(true))
    expect(wrapper.findAll('.problemi-date li')).toHaveLength(5)
    expect(wrapper.find('.problemi-date').text()).toContain('legami fuori dal tempo')
    expect(wrapper.find('.problemi-date a').attributes('href')).toContain('docs/date-ereditate.md')
    const ultima = get.mock.calls.filter(c => c[0] === 'esplora/').at(-1)![1] as Record<string, string>
    expect(ultima.date).toBe('ereditate')
    await vi.waitFor(() => expect(wrapper.text()).toContain('Il 99% del peso nel periodo viene da date ereditate (7 documenti, dalla fonte)'))
    expect(wrapper.find('.avviso.forte').text()).toContain('è soprattutto la forma delle opere')
    expect(wrapper.text()).toContain('con date ereditate')
    const anno = wrapper.findAll('input[type=number]')[0]
    expect(anno.attributes('min')).toBe('1210')
    expect(wrapper.findComponent(TimeLine).props('ereditate')).toBe(true)
    await wrapper.find('button[aria-label^="Esporta"]').trigger('click')
    await vi.waitFor(() => expect(wrapper.find('dl.scheda').exists()).toBe(true))
    expect(wrapper.find('dl.scheda').text()).toContain('Nel periodo il 99% del peso viene da date ereditate dalla fonte o dalla raccolta (7 documenti)')
  })
})

describe('Linea del tempo con le date ereditate', () => {
  const serie = [{ anno: 1268, documenti: 1, ereditati: 3 }, { anno: 1270, documenti: 2, ereditati: 0 }]
  const persona = [{ anno: 1268, menzioni: 1, menzioni_ereditate: 4 }, { anno: 1270, menzioni: 2 }]

  it('REQ-ANA-26 sopra i datati, in chiaro e tratteggiate, con la spiegazione; fuori dal periodo se non richieste', () => {
    const w = mount(TimeLine, { props: { series: serie, persona, dal: 1268, al: 1268 } })
    expect(w.findAll('rect.ereditata')).toHaveLength(1)
    expect(w.find('rect.ereditata').classes()).toContain('fuori')
    expect(w.find('pattern#tratteggio-ereditate').exists()).toBe(true)
    expect(w.text()).toContain('In chiaro e tratteggiati')
    expect(w.text()).toContain('Non entrano nel periodo se non lo chiedi')
    expect(w.find('title').text()).toContain('3 con data ereditata')
    expect(w.find('path.persona').classes()).not.toContain('con-ereditate')
  })

  it('REQ-ANA-26 richieste: nel periodo e nella linea della persona, tratteggiata', () => {
    const w = mount(TimeLine, { props: { series: serie, persona, dal: 1268, al: 1268, ereditate: true } })
    expect(w.find('rect.ereditata').classes()).not.toContain('fuori')
    expect(w.text()).toContain('Sono nel periodo scelto')
    expect(w.find('path.persona').classes()).toContain('con-ereditate')
  })

  it('REQ-ANA-26 senza date ereditate la didascalia non ne parla', () => {
    const w = mount(TimeLine, { props: { series: [{ anno: 1270, documenti: 2 }], dal: null, al: null } })
    expect(w.text()).not.toContain('In chiaro')
  })
})

describe('Lettore', () => {
  it('REQ-ARR-26 il documento senza data propria mostra quella ereditata, con chi la dichiara', async () => {
    const pagina = { version: 7, totale_documenti: 1, pagina: 1, pagine: 1, documents: [
      { id: 1, xml_id: 'cap-1', title: 'Capitolo 1', segments: [],
        datazione: { da: '1250-01-01', a: '1285-12-31', origine: 'fonte', ereditata: true, nota: 'soggetto GND Geschichte 1250-1285' } },
      { id: 2, xml_id: 'cap-2', title: 'Capitolo 2', segments: [],
        datazione: { da: '1250-01-01', a: '1285-12-31', origine: 'raccolta', ereditata: true, nota: '' } }] }
    simulaApi(api as never, { 'versioni/7/testo/': pagina, 'versioni/7/indice/': { documents: [] } })
    const { wrapper } = await monta(LettoreView, { version: '7' }, '/lettore/7')
    const righe = wrapper.findAll('.data-ereditata')
    expect(righe).toHaveLength(2)
    expect(righe[0].text()).toContain('senza data propria · data ereditata dalla fonte: 1250-01-01 – 1285-12-31')
    expect(righe[0].attributes('title')).toContain('Geschichte 1250-1285')
    expect(righe[1].text()).toContain('dalla raccolta')
  })
})
