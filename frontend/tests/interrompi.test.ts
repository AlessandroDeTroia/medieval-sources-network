// Lavori lunghi: avanzamento con stima del tempo e interruzione, nel pannello degli arricchimenti e nelle Attività
// (REQ-ARR-29). Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import * as att from '../src/attivita'
import ArricchimentiPannello from '../src/components/ArricchimentiPannello.vue'
import AttivitaInCorso from '../src/components/AttivitaInCorso.vue'
import AvanzamentoLavoro from '../src/components/AvanzamentoLavoro.vue'
import { azzeraSessione } from '../src/sessione'
import { monta, routes } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const adesso = new Date().toISOString()
const AV: api.Avanzamento = { quota: .425, fase: 'confronto delle schede · coppie candidate', passi: [[1, 4], [2, 3]],
  trascorsi_s: 130, restano_s: 176, interruzione_chiesta: false }

beforeEach(() => { get.mockReset(); post.mockReset(); azzeraSessione(); att.fermaAttivita() })
afterEach(() => att.fermaAttivita())

describe('Avanzamento', () => {
  it('REQ-ARR-29 tempo che resta arrotondato, perché è una stima', () => {
    expect(att.restano(null)).toBe('stima del tempo in corso')
    expect(att.restano(42)).toBe('meno di un minuto')
    expect(att.restano(176)).toBe('circa 3 min')
    expect(att.restano(3600)).toBe('circa 1 h')
    expect(att.restano(2 * 3600 + 25 * 60)).toBe('circa 2 h 30 min')
  })

  it('REQ-ARR-29 barra, fase, tempi; l\'interruzione chiede conferma nella pagina', async () => {
    const w = mount(AvanzamentoLavoro, { props: { avanzamento: AV, interrompibile: true } })
    const barra = w.find('[role=progressbar]')
    expect(barra.attributes('aria-valuenow')).toBe('43')
    expect(w.text()).toContain('43% · confronto delle schede · coppie candidate · da 2 min · circa 3 min')
    await w.find('button.ferma').trigger('click')
    expect(w.find('.conferma').text()).toContain('Le modifiche ancora in corso saranno annullate')
    await w.findAll('.conferma button')[1].trigger('click')               // ci ripensa
    expect(w.emitted('interrompi')).toBeUndefined()
    await w.find('button.ferma').trigger('click')
    await w.find('.conferma button.critico').trigger('click')
    expect(w.emitted('interrompi')).toHaveLength(1)
    expect(w.find('.chiesta').text()).toContain('si ferma al prossimo passo')
    await w.setProps({ avanzamento: { ...AV, trascorsi_s: 12 } })
    expect(w.text()).toContain('da 12 s')
    await w.setProps({ avanzamento: { ...AV, trascorsi_s: 7300 } })
    expect(w.text()).toContain('da 2 h 2 min')
    const coda = mount(AvanzamentoLavoro, { props: { inCoda: true } })
    expect(coda.text()).toBe('In coda: parte appena il lavoro precedente finisce.')
    const giaChiesta = mount(AvanzamentoLavoro, { props: { avanzamento: { ...AV, interruzione_chiesta: true }, interrompibile: true } })
    expect(giaChiesta.find('button.ferma').exists()).toBe(false)
    expect(giaChiesta.find('.chiesta').exists()).toBe(true)
  })
})

describe('Interrompere', () => {
  it('REQ-ARR-29 nel registro degli arricchimenti: in corso con avanzamento, poi interrotto', async () => {
    const lavoro = (over: Partial<api.Arricchimento>): api.Arricchimento => ({ id: 7, modulo: 'confronto-fonte-schede',
      parametri: { fonte: 3 }, nome_file: '', stato: 'in corso', esito: {}, errore: '', avviato_da: 'admin',
      creato_il: adesso, iniziato_il: adesso, finito_il: null, avanzamento: AV, ...over })
    get.mockImplementation(async (path: string) => {
      if (path === 'arricchimenti/moduli/') return []
      if (path === 'arricchimenti/') return { results: [lavoro({})] }
      throw new Error(`404 – ${path}`)
    })
    post.mockResolvedValueOnce(lavoro({ stato: 'interrotto', avanzamento: null, finito_il: adesso,
      errore: 'Interrotto da un amministratore: tutte le modifiche del modulo sono state annullate.' }))
    const { wrapper } = await monta(ArricchimentiPannello)
    expect(wrapper.find('.in-corso [role=progressbar]').exists()).toBe(true)
    expect(wrapper.find('.in-corso').text()).toContain('circa 3 min')
    await wrapper.find('.in-corso button.ferma').trigger('click')
    await wrapper.find('.in-corso .conferma button.critico').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('arricchimenti/7/interrompi/', {})
    expect(wrapper.find('.registro').text()).toContain('modifiche del modulo sono state annullate')
    expect(wrapper.find('.in-corso').exists()).toBe(false)
    post.mockRejectedValueOnce(new Error('il lavoro è già finito'))
    get.mockImplementation(async (path: string) => (path === 'arricchimenti/' ? { results: [lavoro({ avanzamento: null })] } : path === 'arricchimenti/gerarchia/' ? { archivi: [], discordi: 0, predefinito: [], aggiornata_da: null, aggiornata_il: null } : []))
    const altro = (await monta(ArricchimentiPannello)).wrapper
    expect(altro.find('.in-corso').text()).toContain('l\'avanzamento compare appena il lavoro lo segnala')
    expect(altro.find('.in-corso [role=progressbar]').exists()).toBe(false)
    await altro.find('.in-corso button.ferma').trigger('click')
    await altro.find('.in-corso .conferma button.critico').trigger('click')
    await flushPromises()
    expect(altro.find('.error').text()).toBe('il lavoro è già finito')
    wrapper.unmount(); altro.unmount()
  })

  it('REQ-ARR-29 nelle Attività: avanzamento e interruzione solo per gli arricchimenti', async () => {
    const voce = (over: Partial<api.Attivita>): api.Attivita => ({ id: 1, tipo: 'arricchimento', titolo: 'Arricchimento: confronto',
      oggetto: 'arricchimento:7', collegamento: '/amministrazione?scheda=arricchimenti', stato: 'in corso', esito: '', avviata_da: 'admin',
      task_id: 't1', creata_il: adesso, iniziata_il: adesso, finita_il: null, senza_notizie: false, avanzamento: AV,
      interrompibile: true, ...over })
    let elenco = [voce({}), voce({ id: 2, tipo: 'importazione', task_id: 't2', interrompibile: false, avanzamento: null }),
      voce({ id: 3, task_id: 't3', stato: 'interrotta', interrompibile: false, avanzamento: null, finita_il: adesso,
        esito: 'Interrotto da un amministratore: le modifiche sono state annullate' })]
    get.mockImplementation(async () => ({ in_corso: 2, attivita: structuredClone(elenco) }))
    post.mockImplementationOnce(async () => {
      elenco = [voce({ avanzamento: { ...AV, interruzione_chiesta: true } }), ...elenco.slice(1)]
      return elenco[0]
    })
    const router = createRouter({ history: createMemoryHistory(), routes })
    await router.push('/')
    const w = mount(AttivitaInCorso, { global: { plugins: [router] }, attachTo: document.body })
    await w.find('button.icona').trigger('click'); await flushPromises()
    const voci = w.findAll('li')
    expect(voci[0].find('[role=progressbar]').exists()).toBe(true)
    expect(voci[1].find('.avanzamento').exists()).toBe(false)
    expect(voci[2].classes()).toContain('muto')
    expect(voci[2].text()).toContain('interrotta')
    await voci[0].find('button.ferma').trigger('click')
    await voci[0].find('.conferma button.critico').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('attivita/1/interrompi/', {})
    expect(w.find('li .chiesta').exists()).toBe(true)
    post.mockRejectedValueOnce(new Error('questa attività non si può interrompere'))
    elenco = [voce({ id: 4, task_id: 't4' })]
    await att.aggiornaAttivita(); await flushPromises()
    await w.find('li button.ferma').trigger('click')
    await w.find('li .conferma button.critico').trigger('click')
    await flushPromises()
    expect(w.find('.error').text()).toBe('questa attività non si può interrompere')
    w.unmount()
  })
})
