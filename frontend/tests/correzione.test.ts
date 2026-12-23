// Più persone in una scheda: gruppi da giudicare, divisione, effetto sulla rete (REQ-VAL-22).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import type { Anomaly, EffettoCorrezione, SchedaCorretta } from '../src/api'
import AnomaliaRevisione from '../src/components/AnomaliaRevisione.vue'
import { fraseComunita, fraseRete, postoIntermediario } from '../src/correzione'
import { monta } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const gruppo = (da: number, a: number, documenti: number, accanto: string[]) => ({ da, a, documenti, menzioni: documenti, accanto, fonti: ['Barletta'],
  esempi: [{ documento: da, titolo: `carta del ${da}`, versione: 2, anno: String(da) }] })
const unita: Anomaly = { ...d.anomalie[0], id: 40, version: null, ambito: 'portale', rule: 'arco_oltre_una_vita', target: 'entita-7',
  message: '«Iohannes Citus» è attestata dal 1152 al 1279', decision: 'accettare', oggetto: { tipo: 'scheda', ids: [7] },
  evidence: { gruppi: [gruppo(1152, 1152, 1, ['Urso']), gruppo(1232, 1279, 4, [])], isolate: 1, postume: 2 },
  scelte: [{ decisione: 'accettare', etichetta: 'va bene', effetto: 'la scheda resta e conta' },
    { decisione: 'dividere', etichetta: 'dividi', effetto: 'ogni gruppo di attestazioni diventa una scheda sua' }] }
const divisa: Anomaly = { ...unita, decision: 'dividere', decision_status: 'rivista', decided_at: '2026-12-23T10:00:00Z', reason: 'due generazioni',
  evidence: { ...unita.evidence, divisione: { scheda: 7, nuove: [{ scheda: 90, etichetta: 'Iohannes Citus (1152)' }] } } }
const scheda = (id: number, nome: string, grado: number, betweenness: number, posto: number): SchedaCorretta =>
  ({ id, nome, grado, forza: grado, betweenness, posti: { grado: posto, forza: posto, betweenness: posto } })
const effetto: EffettoCorrezione = {
  fonti: [{ id: 2, titolo: 'Barletta' }], fonti_totali: 1, inferenze: true,
  prima: { nodi: 3326, archi: 20660, schede: [scheda(7, 'Iohannes Citus', 60, .05, 5)] },
  dopo: { nodi: 3327, archi: 20660, schede: [scheda(7, 'Iohannes Citus', 53, .01, 30), scheda(90, 'Iohannes Citus (1152)', 7, 0, 196)] },
  altre: [{ id: 11, nome: 'Nicolaus Mancus', prima: 20, dopo: 8 }],
  classifica: { forza: { tau: 1, primi: 1 }, betweenness: { tau: .99, primi: .7 } },
  comunita: { prima: 164, dopo: 164.2, somiglianza: .822, stabilita: .83, cambiano: false, prove: 5, insieme_prima: null, insieme_dopo: 1 },
  pivot: 83, modulo: 'rfm.correzione 0.1',
}
const montaRiga = (anomalia: Anomaly, puoDecidere = true) =>
  monta(AnomaliaRevisione, { anomalia, puoDecidere, puoSegnalare: false, aperta: true })

beforeEach(() => { get.mockReset(); post.mockReset() })

describe('Una scheda che forse riunisce più persone', () => {
  it('REQ-VAL-22 mostra i gruppi con i documenti da leggere e si divide sul posto', async () => {
    const { wrapper } = await montaRiga(unita)
    const gruppi = wrapper.findAll('.gruppi section')
    expect(gruppi.map(g => g.find('h4').text())).toEqual(['1152', '1232–1279'])
    expect(gruppi[0].text()).toContain('1 documento, 1 menzione')
    expect(gruppi[0].text()).toContain('Accanto: Urso')
    expect(gruppi[1].text()).not.toContain('Accanto')
    expect(gruppi[0].find('a').attributes('href')).toContain('documento=1152')
    expect(wrapper.find('.fuori').text()).toContain('1 documento isolato e 2 menzioni dopo la morte')
    expect(wrapper.find('.effetto-rete').exists()).toBe(false)
    post.mockResolvedValueOnce(divisa)
    await wrapper.findAll('button.scelta').find(b => b.text() === 'Dividi')!.trigger('click')
    expect(wrapper.find('.effetto').text()).toContain('diventa una scheda sua')
    await wrapper.find('form.conferma input').setValue('due generazioni')
    await wrapper.find('form.conferma').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('anomalie/40/decide/', { decision: 'dividere', reason: 'due generazioni' })
    expect(wrapper.emitted('cambiata')?.[0]).toEqual([divisa])
  })

  it('REQ-VAL-22 un gruppo solo non si mostra: non si sa dove dividere', async () => {
    const { wrapper } = await montaRiga({ ...unita, evidence: { gruppi: [gruppo(1100, 1190, 9, [])] } })
    expect(wrapper.find('.gruppi').exists()).toBe(false)
  })

  it('REQ-VAL-22 dopo la divisione dice quali schede sono nate e, a richiesta, quanto cambia la rete', async () => {
    get.mockRejectedValueOnce(new Error('rete non disponibile')).mockResolvedValueOnce(effetto)
    const { wrapper } = await montaRiga(divisa, false)
    expect(wrapper.find('a[href="/schede/90"]').text()).toBe('Iohannes Citus (1152)')
    expect(get).not.toHaveBeenCalled()                                  // ricalcola due reti: solo se lo si chiede
    const bottone = () => wrapper.find('.effetto-rete button')
    expect(bottone().text()).toBe('Quanto cambia la rete')
    await bottone().trigger('click'); await flushPromises()
    expect(wrapper.find('.effetto-rete .error').text()).toBe('rete non disponibile')
    await bottone().trigger('click'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/40/effetto-rete/')
    const righe = wrapper.findAll('.effetto-rete tbody tr').map(r => r.findAll('th, td').map(c => c.text()))
    expect(righe).toEqual([['Prima', 'Iohannes Citus', '60', '5º', '5º'], ['Dopo', 'Iohannes Citus', '53', '30º', '30º'],
      ['Iohannes Citus (1152)', '7', '196º', 'nessuno']])
    expect(wrapper.find('.effetto-rete').text()).toContain('Nicolaus Mancus (prima 20º, ora 8º)')
  })

  it('REQ-VAL-22 anche dopo un\'unione', async () => {
    const { wrapper } = await montaRiga({ ...d.anomalie[0], decision: 'unire', decision_status: 'rivista', evidence: { unione: { principale: 3, variante: 9 } } })
    expect(wrapper.find('.effetto-rete button').exists()).toBe(true)
    expect(wrapper.text()).not.toContain('Schede nate')
  })
})

describe('Le frasi sull\'effetto', () => {
  it('REQ-VAL-22 i gruppi si confrontano con quanto variano già da soli', () => {
    expect(fraseComunita(effetto)[0]).toContain('restano in sostanza gli stessi')
    expect(fraseComunita(effetto)[0]).toContain('0,82')
    expect(fraseComunita(effetto)[1]).toBe('Dopo la divisione le schede stanno nello stesso gruppo in 1 prova su 5.')
    const c = { ...effetto.comunita, cambiano: true, insieme_prima: 0, insieme_dopo: null }
    expect(fraseComunita({ ...effetto, comunita: c })[0]).toContain('I gruppi cambiano')
    expect(fraseComunita({ ...effetto, comunita: c })[1]).toBe('Prima dell\'unione le schede stavano nello stesso gruppo in 0 prove su 5.')
  })
  it('REQ-VAL-22 dice su quale rete, se con nomi automatici e se è una stima', () => {
    expect(fraseRete(effetto)).toBe('Co-presenza nella stessa frase in «Barletta», con le menzioni riconosciute in automatico: 3327 schede. '
      + 'Il ruolo di intermediario è una stima su 83 punti di partenza, gli stessi prima e dopo.')
    const due = { ...effetto, fonti: [...effetto.fonti, { id: 3, titolo: 'Bari' }], inferenze: false, pivot: null }
    expect(fraseRete({ ...due, fonti_totali: 2 })).toBe('Co-presenza nella stessa frase nelle 2 fonti che citano queste schede: 3327 schede.')
    expect(fraseRete({ ...due, fonti_totali: 9 })).toContain('nelle 2 fonti che citano di più queste schede, su 9')
    expect(postoIntermediario(scheda(1, 'x', 3, 0, 4))).toBe('nessuno')
  })
})
