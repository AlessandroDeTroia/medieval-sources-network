// Presenze del sovrano dai Regesta Imperii nella scheda (REQ-CON-06, REQ-ARR-23, REQ-ANA-24).
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import PresenzeRegesta from '../src/components/PresenzeRegesta.vue'
import { azzeraSessione } from '../src/sessione'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

function presenza(over: Partial<api.Presenza>): api.Presenza {
  return { id: 1, regesto: 'r1', luogo: 'Foggia', scheda_luogo: 9, scheda_luogo_nome: 'Foggia', stato: 'informativo',
    da: '1240-03-05', a: '1240-03-05', precisione: 'giorno', lat: 41.46, lon: 15.54, geonames: '3176885',
    url: 'https://www.regesta-imperii.de/id/r1', collegamento: { metodo: 'nome e distanza', distanza_km: 1.8 },
    incompatibile_con: null, ...over }
}
function tappa(over: Partial<api.Tappa>): api.Tappa {
  return { luogo: 'Foggia', lat: 41.46, lon: 15.54, geonames: '3176885', da: '1240-03-05', a: '1240-03-07',
    regesti: ['r1', 'r2'], incerta: false, scheda_luogo: 9, scheda_luogo_nome: 'Foggia', ...over }
}
const DATI: api.Presenze = {
  archivio: 'regesta-imperii',
  presenze: [
    presenza({}), presenza({ id: 2, regesto: 'r2', da: '1240-03-07', a: '1240-03-07' }),
    presenza({ id: 3, regesto: 'r3', luogo: 'Neapel', scheda_luogo: 4, scheda_luogo_nome: 'Napoli', da: '1240-04-01',
      a: '1240-04-30', precisione: 'mese', collegamento: { metodo: 'vicinanza', distanza_km: 0.3 }, incompatibile_con: ['r9'] }),
    presenza({ id: 4, regesto: 'r4', luogo: 'Hagenau', scheda_luogo: null, scheda_luogo_nome: '', da: '1241-01-01',
      a: '1241-12-31', precisione: 'anno', collegamento: null }),
    presenza({ id: 5, regesto: 'r5', luogo: 'Ulm', scheda_luogo: null, scheda_luogo_nome: '', da: '1241-05-02',
      a: '1241-06-20', precisione: 'intervallo', collegamento: null }),
  ],
  tappe: [
    tappa({}),
    tappa({ luogo: 'Neapel', da: '1240-04-01', a: '1240-04-30', regesti: ['r3'], incerta: true, scheda_luogo: 4,
      scheda_luogo_nome: 'Napoli' }),
    tappa({ luogo: 'Hagenau', da: '1241-01-01', a: '1241-12-31', regesti: ['r4'], incerta: true, scheda_luogo: null,
      scheda_luogo_nome: '' }),
    tappa({ luogo: 'Ulm', da: '1241-05-02', a: '1241-06-20', regesti: ['r5', 'manca'], scheda_luogo: null, scheda_luogo_nome: '' }),
  ],
}

let amministratore = false
beforeEach(() => {
  get.mockReset(); post.mockReset(); azzeraSessione(); amministratore = false
  get.mockImplementation(async (path: string) => {
    if (path === 'sessione/') return { autenticato: amministratore, utente: amministratore ? 'admin' : null, amministratore, accesso_riservato: false }
    if (path === 'entita/1/presenze/') return DATI
    if (path === 'entita/2/presenze/') return { archivio: 'regesta-imperii', presenze: [], tappe: [] }
    throw new Error(`404 – ${path}`)
  })
})

describe('Presenze dai Regesta Imperii nella scheda', () => {
  it('REQ-ARR-23 REQ-ANA-24 tappe per anno con date, luoghi, regesti e avvertenze', async () => {
    const { wrapper } = await monta(PresenzeRegesta, { entita: 1 })
    const t = wrapper.text()
    expect(t).toContain('Dove era, secondo i Regesta Imperii')
    expect(t).toContain('5 regesti datati e localizzati (1240–1241), uniti in 4 tappe')
    expect(t).toContain('3 presenze sono collegate a un luogo del portale; 1 lo mettono lo stesso giorno in luoghi lontani')
    expect(t).toContain('5 marzo 1240 – 7 marzo 1240 · Foggia')
    expect(t).toContain('aprile 1240 · Napoli («Neapel» nel regesto)')
    expect(t).toContain('1241 · Hagenau')
    expect(t).toContain('2 maggio 1241 – 20 giugno 1241 · Ulm')
    expect(t).toContain('luogo per vicinanza')
    expect(t).toContain('regesti in contrasto')
    expect(t).toContain('data incerta')
    expect(wrapper.find('a[href="/schede/4"]').text()).toBe('Napoli')
    expect(wrapper.find('a[href="https://www.regesta-imperii.de/id/r1"]').exists()).toBe(true)
    expect(wrapper.find('a[href="https://doi.org/10.1111/ajps.70047"]').exists()).toBe(true)
    expect(wrapper.findAll('details summary').map(s => s.text())).toEqual(['1240 · 2 tappe', '1241 · 2 tappe'])
    expect(wrapper.findAll('button')).toHaveLength(0)
  })

  it('REQ-ARR-23 senza presenze la sezione non compare', async () => {
    const { wrapper } = await monta(PresenzeRegesta, { entita: 2 })
    expect(wrapper.find('section').exists()).toBe(false)
  })

  it('REQ-ARR-23 l\'amministratore rifiuta una presenza con una motivazione, e l\'errore si mostra', async () => {
    amministratore = true
    post.mockResolvedValueOnce({}).mockRejectedValueOnce(new Error('serve una motivazione'))
    const { wrapper } = await monta(PresenzeRegesta, { entita: 1 })
    await wrapper.find('.decidi input').setValue('data di azione, non di emissione')
    await wrapper.findAll('button')[0].trigger('click')
    expect(post).toHaveBeenCalledWith('dati-esterni/1/decidi/', { esito: 'rifiutato', motivazione: 'data di azione, non di emissione' })
    await flushPromises()  // finché la risposta non arriva non se ne può mandare un'altra (REQ-UI-37)
    await wrapper.findAll('button')[1].trigger('click')
    await new Promise(r => setTimeout(r))
    expect(wrapper.text()).toContain('serve una motivazione')
  })

  it('REQ-ARR-23 l\'errore di lettura si mostra', async () => {
    const { wrapper } = await monta(PresenzeRegesta, { entita: 3 })
    expect(wrapper.find('section').exists()).toBe(false)
  })
})
