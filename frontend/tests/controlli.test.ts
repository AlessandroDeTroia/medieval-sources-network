// Registro dei controlli e coda di revisione con anomalie dell'intera base e non più rilevate.
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import { azzeraSessione, sessione } from '../src/sessione'
import RevisioneView from '../src/views/RevisioneView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const ADMIN = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }

/** Le righe delle anomalie sono compatte: il dettaglio con le scelte si apre con un clic sul messaggio (REQ-UI-35). */
async function apriTutte(w: { findAll: (s: string) => { trigger: (e: string) => Promise<void> }[] }) {
  for (const b of w.findAll('li.anomalia .messaggio')) await b.trigger('click')
}

beforeEach(() => { get.mockReset(); post.mockReset(); azzeraSessione() })

describe('Controlli successivi nella coda di revisione', () => {
  it('REQ-VAL-G1 REQ-VAL-G3 mostra le ultime esecuzioni con conteggi ed errori', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
    const { wrapper } = await monta(RevisioneView)
    const righe = wrapper.find('section.controls').findAll('tbody tr')
    expect(righe).toHaveLength(3)
    expect(righe[0].text()).toContain('intera base e reti')
    expect(righe[0].text()).toContain('notturno')
    expect(righe[0].findAll('td.num').map(t => t.text())).toEqual(['2', '5', '1'])
    expect(righe[1].find('.error').text()).toContain('FileNotFoundError')
    expect(righe[2].text()).toContain("dopo l'importazione")
  })

  it('REQ-VAL-G1 riesegue i controlli su richiesta e ricarica la coda', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
    post.mockResolvedValue({ task: 't', controlli: [4, 5] })
    sessione.value = { ...ADMIN }
    const { wrapper } = await monta(RevisioneView)
    const chiamate = get.mock.calls.filter(([p]) => p === 'anomalie/').length
    await wrapper.find('section.controls button').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('controlli/', { ambito: 'tutto' })
    expect(get.mock.calls.filter(([p]) => p === 'anomalie/').length).toBe(chiamate + 1)
  })

  it('REQ-VAL-G2 REQ-VAL-51 filtra le non più rilevate e segnala le anomalie chiuse dell\'intera base', async () => {
    simulaApi(api as never, {
      'anomalie/': (p: { attiva?: string }) => d.page(p.attiva === 'false' ? [d.anomaliaPortale] : d.anomalie),
      'controlli/': d.page([]),
    })
    const { wrapper } = await monta(RevisioneView)
    await apriTutte(wrapper)
    expect(wrapper.find('section.controls').text()).toContain('Nessun controllo registrato')
    const form = wrapper.findAll('form').find(f => f.text().includes('solo le segnalate'))!
    await form.findAll('select')[1].setValue('non più rilevate')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', expect.objectContaining({ in_uso: 'true', attiva: 'false' }))
    await apriTutte(wrapper)
    const riga = wrapper.find('li.anomalia')
    expect(riga.text()).toContain('duplicato_candidato')
    expect(riga.text()).toContain('intera base')
    expect(riga.text()).toContain('non più rilevata')
  })

  it('errore nel riavvio dei controlli', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
    post.mockRejectedValueOnce(new Error("serve l'accesso come amministratore"))
    sessione.value = { ...ADMIN }
    const { wrapper } = await monta(RevisioneView)
    await apriTutte(wrapper)
    await wrapper.find('section.controls button').trigger('click')
    await flushPromises()
    expect(wrapper.find('section.controls > p.error').text()).toContain("serve l'accesso")
  })

  it('REQ-VAL-G5 chi non è amministratore vede i controlli ma non li riesegue', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
    sessione.value = { ...ADMIN, utente: 'studioso', amministratore: false }
    const { wrapper } = await monta(RevisioneView)
    await apriTutte(wrapper)
    expect(wrapper.find('section.controls tbody tr').exists()).toBe(true)
    const riesegui = wrapper.find('section.controls button')                     // visibile, con il motivo (REQ-UI-23)
    expect(riesegui.attributes('aria-disabled')).toBe('true')
    expect(wrapper.find('section.controls').text()).toContain('solo un amministratore')
    await riesegui.trigger('click')
    expect(api.post).not.toHaveBeenCalled()
  })
})
