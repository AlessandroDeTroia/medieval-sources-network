// Attese visibili in tutto il portale (REQ-UI-37): prima della risposta la rotellina, mai «nessun risultato»; durante un
// aggiornamento i dati di prima restano, velati; il pulsante premuto lo dice; gli aggiornamenti in sottofondo tacciono.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), modifica: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import PresenzeRegesta from '../src/components/PresenzeRegesta.vue'
import RegistroAttivita from '../src/components/RegistroAttivita.vue'
import ElencoAnomalie from '../src/components/ElencoAnomalie.vue'
import ScegliFonti from '../src/components/ScegliFonti.vue'
import { azzeraSessione } from '../src/sessione'
import FontiView from '../src/views/FontiView.vue'
import { monta } from './aiuti'
import { sospesa } from './differita'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
beforeEach(() => { get.mockReset(); post.mockReset(); azzeraSessione() })
afterEach(() => { vi.useRealTimers() })

/** Componenti che chiedono dati al server ma non lo mostrano da sé, ciascuno con il suo perché. */
const ECCEZIONI: Record<string, string> = {
  'components/CatalogoEdizioni.vue': 'in rifacimento a parte (REQ-UI-39)',
  'components/VersioniInUso.vue': 'in rifacimento a parte (REQ-UI-39)',
  'views/SchedeView.vue': 'in rifacimento con la sezione Schede',
  'views/SchedaView.vue': 'in rifacimento con la sezione Schede',
}

describe('attese in tutto il portale', () => {
  it('REQ-UI-37 ogni componente che interroga il server mostra l\'attesa', () => {
    const radice = join(process.cwd(), 'src')
    const file = ['components', 'views'].flatMap(c => readdirSync(join(radice, c)).filter(f => f.endsWith('.vue')).map(f => `${c}/${f}`))
    const chiede = (s: string) => [...s.matchAll(/import \{([^}]*)\} from '\.\.\/api'/g)]
      .some(m => m[1].split(',').some(n => ['get', 'post', 'modifica', 'elimina'].includes(n.trim())))
    const testi = new Map(file.map(f => [f, readFileSync(join(radice, f), 'utf8')]))
    expect([...testi].filter(([, s]) => chiede(s)).length).toBeGreaterThan(30)   // la ricerca trova davvero i componenti
    const muti = [...testi].filter(([f, s]) => chiede(s) && !(f in ECCEZIONI) && !/<Rotella|:aria-busy=|:occupato=/.test(s)).map(([f]) => f)
    expect(muti).toEqual([])
  })

  it('REQ-UI-37 le fonti: rotellina al primo caricamento, senza dire prima «nessuna fonte»', async () => {
    const attesa = sospesa<typeof d.panoramica>()
    get.mockImplementation((p: string) => p === 'fonti/panoramica/' ? attesa.promessa : Promise.resolve([]))
    const { wrapper } = await monta(FontiView)
    expect(wrapper.text()).toContain('Carico le fonti…')
    expect(wrapper.text()).not.toContain('Nessuna fonte')
    attesa.risolvi(structuredClone(d.panoramica)); await flushPromises()
    expect(wrapper.text()).not.toContain('Carico le fonti…')
    expect(wrapper.get('.attende').attributes('aria-busy')).toBe('false')
  })

  it('REQ-UI-37 le anomalie: cambiando un filtro restano quelle di prima, velate, e vale solo l\'ultima risposta', async () => {
    const lenta = sospesa<unknown>(), ultima = sospesa<unknown>()
    get.mockResolvedValueOnce(d.page(d.anomalie))
    const { wrapper } = await monta(ElencoAnomalie, { versione: null, puoDecidere: false, puoSegnalare: false })
    const prima = d.anomalie[0].message
    expect(wrapper.text()).toContain(prima)
    get.mockReturnValueOnce(lenta.promessa).mockReturnValueOnce(ultima.promessa)
    const cerca = wrapper.get('input[type=search]')
    await cerca.setValue('uno'); await cerca.trigger('change'); await flushPromises()
    await cerca.setValue('due'); await cerca.trigger('change'); await flushPromises()
    expect(wrapper.get('.attende').attributes('aria-busy')).toBe('true')
    expect(cerca.attributes('aria-busy')).toBe('true')
    expect(wrapper.text()).toContain(prima)
    ultima.risolvi(d.page([{ ...d.anomalie[0], id: 902, message: 'risposta alla seconda ricerca' }])); await flushPromises()
    lenta.risolvi(d.page([{ ...d.anomalie[0], id: 901, message: 'risposta alla prima ricerca' }])); await flushPromises()
    expect(wrapper.text()).toContain('risposta alla seconda ricerca')
    expect(wrapper.text()).not.toContain('risposta alla prima ricerca')
    expect(wrapper.get('.attende').attributes('aria-busy')).toBe('false')
  })

  it('REQ-UI-37 il registro si aggiorna in sottofondo senza velarsi; col pulsante «Aggiorna» lo dice', async () => {
    vi.useFakeTimers()
    const registro = { attivita: [], totale: 0, per_pagina: 50, pagina: 1, conti: {}, tipi: {} }
    get.mockResolvedValueOnce(registro)
    const { wrapper } = await monta(RegistroAttivita)
    const sfondo = sospesa<unknown>(), chiesta = sospesa<unknown>()
    get.mockReturnValueOnce(sfondo.promessa).mockReturnValueOnce(chiesta.promessa)
    const chiamate = get.mock.calls.length
    await vi.advanceTimersByTimeAsync(5000)
    expect(get.mock.calls.length).toBe(chiamate + 1)
    expect(wrapper.get('.attende').attributes('aria-busy')).toBe('false')
    sfondo.risolvi(registro); await flushPromises()
    await wrapper.get('.testa button').trigger('click')
    expect(wrapper.get('.testa button').attributes('aria-busy')).toBe('true')
    expect(wrapper.get('.attende').attributes('aria-busy')).toBe('true')
    chiesta.risolvi(registro); await flushPromises()
    expect(wrapper.get('.testa button').attributes('aria-busy')).toBe('false')
    wrapper.unmount()
  })

  it('REQ-UI-37 una sezione che può mancare dice che sta cercando, poi sparisce', async () => {
    const attesa = sospesa<unknown>()
    get.mockImplementation((p: string) => p.endsWith('/presenze/') ? attesa.promessa
      : Promise.resolve({ autenticato: false, utente: null, amministratore: false, accesso_riservato: false }))
    const { wrapper } = await monta(PresenzeRegesta, { entita: 2 })
    expect(wrapper.text()).toContain('Cerco le presenze')
    attesa.risolvi({ archivio: 'regesta-imperii', presenze: [], tappe: [] }); await flushPromises()
    expect(wrapper.text()).toBe('')
  })

  it('REQ-UI-37 il campo delle fonti gira finché l\'elenco arriva e non dice «nessuna fonte»', async () => {
    const { wrapper } = await monta(ScegliFonti, { edizioni: [], scelte: [], inArrivo: true })
    await wrapper.get('input').setValue('foggia')
    expect(wrapper.get('input').attributes('aria-busy')).toBe('true')
    expect(wrapper.text()).not.toContain('Nessuna fonte')
    await wrapper.setProps({ inArrivo: false })
    expect(wrapper.text()).toContain('Nessuna fonte con queste parole')
  })
})
