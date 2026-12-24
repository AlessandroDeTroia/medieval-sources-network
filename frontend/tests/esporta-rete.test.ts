// Scaricare la rete disegnata (REQ-ESP-01): solo con un account, con i filtri della vista, e i formati a più livelli.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), scaricaFile: vi.fn(),
}))
import * as api from '../src/api'
import EsportaRete from '../src/components/EsportaRete.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import EsploraView from '../src/views/EsploraView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const scaricaFile = api.scaricaFile as unknown as ReturnType<typeof vi.fn>
const entra = () => { sessione.value = { autenticato: true, utente: 'lettore', amministratore: false, accesso_riservato: false } }
type W = Awaited<ReturnType<typeof monta>>['wrapper']
const scarica = (w: W) => w.find('.esporta-rete button').trigger('click')

beforeEach(() => { scaricaFile.mockReset(); scaricaFile.mockResolvedValue({ dati: new Blob(['x']), nome: 'msn-e-graphml.graphml' }) })
afterEach(() => { azzeraSessione(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

describe('Riquadro «Rete»', () => {
  it('REQ-ESP-01 senza account dice perché e come entrare, e non chiede nulla al server', async () => {
    const { wrapper } = await monta(EsportaRete, { richiesta: () => ({}), livelli: false }, '/esplora?fonti=1')
    expect(wrapper.find('.serve').text()).toContain('Per scaricare la rete serve un account.')
    expect(wrapper.find('.serve a').attributes('href')).toBe('/accedi?dopo=/esplora?fonti=1')
    expect(wrapper.find('button').attributes('aria-disabled')).toBe('true')
    await scarica(wrapper)
    expect(scaricaFile).not.toHaveBeenCalled()
  })

  it('REQ-ESP-01 con un account scarica nel formato scelto; i formati a più livelli solo con i livelli accesi', async () => {
    entra()
    const { wrapper } = await monta(EsportaRete, { richiesta: () => ({ impronta: 'e' }), livelli: true })
    expect(wrapper.find('.serve').exists()).toBe(false)
    expect(wrapper.findAll('option').map(o => o.attributes('value')))
      .toEqual(['graphml', 'gexf', 'csv-nodi', 'csv-archi', 'graphml-livelli', 'csv-livelli', 'muxviz', 'multinet'])
    await wrapper.find('select').setValue('muxviz')
    await scarica(wrapper)
    await flushPromises()
    expect(scaricaFile).toHaveBeenCalledWith('esplora/esporta/', { formato: 'muxviz', impronta: 'e' })
    expect(wrapper.emitted('scaricato')![0][1]).toBe('msn-e-graphml.graphml')
    await wrapper.setProps({ livelli: false })                      // spenti i livelli, il formato scelto prima non vale più
    expect(wrapper.find('select').element.value).toBe('graphml')
    expect(wrapper.find('optgroup').attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('almeno un livello delle relazioni acceso')
    scaricaFile.mockRejectedValueOnce(new Error('i dati sono cambiati'))
    await scarica(wrapper)
    await flushPromises()
    expect(wrapper.emitted('errore')).toEqual([['i dati sono cambiati']])
  })
})

describe('Da Esplora', () => {
  const apri = async (path: string, extra = {}) => {
    simulaApi(api as never, { 'esplora/ambito/': d.ambito, 'esplora/': () => d.esplorazione(), 'reti/2/': d.rete, ...extra })
    const { wrapper } = await monta(EsploraView, {}, path)
    await wrapper.find('button[aria-label^="Esporta"]').trigger('click')
    return wrapper
  }
  const chiesta = () => scaricaFile.mock.lastCall![1]

  it('REQ-ESP-01 REQ-ESP-09 un visitatore cita la vista e prende la scheda, ma non scarica la rete', async () => {
    const w = await apri('/esplora?fonti=1')
    const testi = w.findAll('[role=dialog] button').map(b => b.text())
    expect(testi).toEqual(expect.arrayContaining(['Copia la citazione', 'Scarica la citazione', 'Scheda (testo)']))
    await scarica(w)
    expect(scaricaFile).not.toHaveBeenCalled()
  })

  it('REQ-ESP-01 chiede la rete com\'è disegnata: parametri, impronta, nodi e peso minimo', async () => {
    entra()
    const crea = vi.fn(() => 'blob:x')
    Object.assign(URL, { createObjectURL: crea, revokeObjectURL: vi.fn() })
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    const w = await apri('/esplora?fonti=1&modo=avanzata')
    await scarica(w)
    await flushPromises()
    expect(chiesta()).toMatchObject({ formato: 'graphml', parametri: { fonti: '1' }, impronta: 'e'.repeat(64) })
    expect(chiesta()).not.toHaveProperty('nodi')                    // la rete è disegnata intera
    expect(chiesta()).not.toHaveProperty('peso_minimo')
    expect(w.find('[role=dialog] [role=status]').text()).toBe('Scaricato msn-e-graphml.graphml.')
    await w.find('.riga-disegno input[type=number]').setValue('3')
    await scarica(w)
    expect(chiesta().peso_minimo).toBe(3)
    expect(chiesta().nodi).toEqual([11, 12])
  })

  it('REQ-ESP-01 REQ-RET-06 una rete salvata che oggi verrebbe diversa si scarica com\'era', async () => {
    entra()
    const w = await apri('/esplora?rete=2')
    await scarica(w)
    expect(chiesta()).toMatchObject({ rete: 2, impronta: 'f'.repeat(64) })
    expect(chiesta()).not.toHaveProperty('parametri')
  })
})

describe('Il file dal server', () => {
  const vera = async () => (await vi.importActual<typeof import('../src/api')>('../src/api')).scaricaFile
  const risponde = (stato: number, corpo: string, testate = {}) =>
    vi.stubGlobal('fetch', vi.fn(async () => new Response(corpo, { status: stato, headers: testate })))

  it('REQ-ESP-01 prende il nome dal server e spiega gli errori', async () => {
    const f = await vera()
    risponde(200, 'a,b', { 'Content-Disposition': 'attachment; filename="msn-1-csv-archi.csv"' })
    const r = await f('esplora/esporta/', { formato: 'csv-archi' })
    expect([r.nome, await r.dati.text()]).toEqual(['msn-1-csv-archi.csv', 'a,b'])
    risponde(403, '{"detail":"no"}')                                // sessione scaduta a pagina aperta
    await expect(f('esplora/esporta/', {})).rejects.toThrow('Per scaricare la rete serve un account.')
    risponde(409, '{"errore":"i dati sono cambiati"}')
    await expect(f('esplora/esporta/', {})).rejects.toThrow('i dati sono cambiati')
    risponde(502, '<html>')
    await expect(f('esplora/esporta/', {})).rejects.toThrow('502')
  })
})
