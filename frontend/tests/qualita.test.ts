// Statistiche di qualità di un'edizione nella revisione (REQ-VAL-G6).
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(),
}))
import * as api from '../src/api'
import type { EdizioneRevisione, StatisticheEdizione } from '../src/api'
import StatisticheEdizioneVue from '../src/components/StatisticheEdizione.vue'
import { SOGLIE, segnali } from '../src/qualita'
import { routes } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
beforeEach(() => get.mockReset())

const EDIZIONE = { id: 3, fonte: 'Registri angioini IV', indicatori: [
  { code: 'Q1', label: 'Documenti datati', valore: 0.317, livello: 'attenzione', solo_pubblicazione: false },
  { code: 'Q2', label: 'Licenza dichiarata', valore: null, livello: 'critico', solo_pubblicazione: true },
] } as unknown as EdizioneRevisione

async function monta(edizione = EDIZIONE) {
  const router = createRouter({ history: createMemoryHistory(), routes })
  const w = mount(StatisticheEdizioneVue, { props: { edizione }, global: { plugins: [router] } })
  await flushPromises()
  return w
}

describe('Segnali di qualità', () => {
  it('REQ-VAL-G6 dalle statistiche: frasi fisse con le soglie dichiarate', () => {
    const testi = segnali(d.statistiche).map(s => s.testo)
    expect(testi[0]).toContain('Solo il 32% dei documenti è datato')
    expect(testi.some(t => t.includes('Il 60% delle menzioni è un\'inferenza'))).toBe(true)
    expect(testi.some(t => t.includes('Solo il 0% delle persone è collegato'))).toBe(true)
    expect(testi.some(t => t.includes('95% delle persone è citato una sola volta'))).toBe(true)
    expect(testi.some(t => t.includes('divisa in 1423 parti'))).toBe(true)
    expect(testi.some(t => t.includes('Il 44% dei luoghi ha coordinate'))).toBe(true)
    expect(testi.some(t => t.includes('non dichiara relazioni esplicite'))).toBe(true)
    expect(testi.at(-1)).toContain('Nessuna menzione è stata ancora rivista')
    expect(SOGLIE.datati).toBe(0.5)
  })

  it('REQ-VAL-G6 una fonte ben curata non dà segnali', () => {
    const s: StatisticheEdizione = structuredClone(d.statistiche)
    s.documenti.quota_datati = 0.9
    Object.assign(s.menzioni, { inferite: 0.1, riviste: 0.3 })
    Object.assign(s.persone, { identificate: 0.6, citate_una_volta: 0.4 })
    s.luoghi.con_coordinate = 0.9
    s.relazioni.rete_persone.quota_componente_principale = 0.8
    s.relazioni.fattoidi = { relation: 40 }
    expect(segnali(s)).toEqual([])
    s.luoghi.schede = 0; s.persone.schede = 0; s.documenti.totale = 0
    expect(segnali(s)).toEqual([])
  })
})

describe('Statistiche dell\'edizione', () => {
  it('REQ-CON-03 distingue la certezza dichiarata dalla fonte da quella assegnata dal portale', async () => {
    const s = structuredClone(d.statistiche)
    get.mockResolvedValueOnce(structuredClone(s))
    expect((await monta()).text()).not.toContain('la assegna il portale')          // il connettore non lo registra
    get.mockResolvedValueOnce({ ...s, dal_connettore: { menzioni_con_cert: 217 } })
    expect((await monta()).text()).toContain('Certezza dichiarata dalla fonte per 217 menzioni')
    get.mockResolvedValueOnce({ ...s, dal_connettore: { menzioni_con_cert: 0 } })
    expect((await monta()).text()).toContain('La fonte non dichiara la certezza delle menzioni')
  })

  it('REQ-VAL-G6 mostra indicatori, documenti, menzioni, persone, luoghi, relazioni, archivi e connettore', async () => {
    get.mockResolvedValue(structuredClone(d.statistiche))
    const w = await monta()
    expect(get).toHaveBeenCalledWith('versioni/3/statistiche/')
    const righe = w.findAll('table.indicatori tbody tr')
    expect(righe[0].text()).toContain('31,7%')
    expect(righe[0].find('.tag.attenzione').exists()).toBe(true)
    expect(righe[1].text()).toContain('non misurato')
    expect(righe[1].text()).toContain('(per la pubblicazione)')
    expect(w.findAll('ul.segnali li').length).toBeGreaterThan(5)
    const schede = w.findAll('.griglia .card').map(c => c.find('h4').text())
    expect(schede).toEqual(['Documenti', 'Menzioni', 'Persone', 'Luoghi', 'Relazioni', 'Archivi di autorità'])   // senza gruppi
    const testo = w.text()
    expect(testo).toContain('1266–1270')
    expect(testo).toContain('testo della fonte 3600 · inferenza 5400')
    expect(testo).toContain('con coordinate')
    expect(testo).toContain('Carlo I d\'Angiò')
    expect(w.find('a[href="/schede/11"]').exists()).toBe(true)
    expect(testo).toContain('wikidata')
    expect(w.find('[role=tooltip]').exists()).toBe(true)                         // spiegazioni dei termini
    expect(w.find('details.connettore').text()).toContain('note scartate')
  })

  it('REQ-VAL-G6 relazioni dichiarate, dati del connettore annidati, edizione senza indicatori, errore', async () => {
    const s: StatisticheEdizione = structuredClone(d.statistiche)
    s.relazioni.fattoidi = { relation: 12 }
    s.relazioni.tipi_piu_frequenti = [{ tipo: 'figlio di', n: 7 }]
    s.dal_connettore = { persone: { trovate: 10, liste: [1, 2] } }
    get.mockResolvedValueOnce(s)
    const w = await monta({ ...EDIZIONE, indicatori: [] })
    expect(w.find('table.indicatori').exists()).toBe(false)
    expect(w.text()).toContain('Dichiarate dalla fonte: relation 12 (figlio di 7)')
    expect(w.find('details.connettore').text()).toContain('trovate: 10 · liste: [1,2]')
    get.mockRejectedValueOnce(new Error('404 – versioni/5/statistiche/'))
    await w.setProps({ edizione: { ...EDIZIONE, id: 5 } })
    await flushPromises()
    expect(w.find('.error').text()).toContain('404')
    expect(w.find('.griglia').exists()).toBe(false)
  })
})
