// Controlli di coerenza nella revisione: le schede e i passi da guardare prima di decidere (REQ-VAL-21).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { describe, expect, it } from 'vitest'
import type { Anomaly } from '../src/api'
import AnomaliaRevisione from '../src/components/AnomaliaRevisione.vue'
import { monta } from './aiuti'
import * as d from './dati'

const genitori: Anomaly = { ...d.anomalie[0], id: 50, version: null, ambito: 'portale', rule: 'genitori_in_eccesso', target: 'entita-7',
  message: '«Iohannes» risulta figlio o figlia di 2 persone', oggetto: { tipo: 'scheda', ids: [7] },
  evidence: { collegate: [{ scheda: 8, etichetta: 'Pagani' }, { scheda: 9, etichetta: 'Geronimi' }],
    passi: [{ versione: 3, documento: 21, titolo: 'Terlizzi, 1169' }] } }
const apri = (anomalia: Anomaly) => monta(AnomaliaRevisione, { anomalia, puoDecidere: false, puoSegnalare: false, aperta: true })

describe('Un dato che si contraddice', () => {
  it('REQ-VAL-21 apre le schede collegate e i passi da leggere', async () => {
    const { wrapper } = await apri(genitori)
    expect(wrapper.findAll('.collegate a').map(x => [x.text(), x.attributes('href')])).toEqual([['Pagani', '/schede/8'], ['Geronimi', '/schede/9']])
    const passo = wrapper.find('.passi a')
    expect(passo.text()).toBe('Terlizzi, 1169')
    expect(passo.attributes('href')).toContain('documento=21')
  })
  it('REQ-VAL-21 senza prove da aprire non mostra righe vuote', async () => {
    const { wrapper } = await apri({ ...genitori, evidence: {} })
    expect(wrapper.find('.collegate').exists() || wrapper.find('.passi').exists()).toBe(false)
  })
})
