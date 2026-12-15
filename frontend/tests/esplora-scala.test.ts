// Esplora su larga scala: rete ridotta ai nodi più legati, con il limite scelto da chi esplora (REQ-NF-06).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import { azzeraSessione } from '../src/sessione'
import EsploraView from '../src/views/EsploraView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
beforeEach(() => { get.mockReset(); azzeraSessione() })

function ridotta(p: Record<string, string> = {}) {
  const e = d.esplorazione()
  const limite = Number(p.limite ?? api.LIMITE_NODI)
  e.ridotta = { nodi_totali: 68819, archi_totali: 302542, nodi: limite, archi: 41000, limite, criterio: 'forza', forza_minima: 12 }
  return e
}
const risposte = (f = ridotta) => ({ 'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni),
  'esplora/': (p: Record<string, string>) => f(p) })
const ultima = () => get.mock.calls.filter(c => c[0] === 'esplora/').at(-1)![1] as Record<string, string>

describe('Rete ridotta', () => {
  it('REQ-NF-06 il limite nell\'indirizzo solo se diverso da quello solito', () => {
    expect(api.exploreParams({ ...api.EMPTY_QUERY, limite: api.LIMITE_NODI })).toEqual({})
    expect(api.exploreParams({ ...api.EMPTY_QUERY, limite: 3000 })).toEqual({ limite: '3000' })
    expect(api.parseExplore({ limite: '500' }).limite).toBe(500)
    expect(api.parseExplore({ limite: 'molti' })).not.toHaveProperty('limite')
  })

  it('REQ-NF-06 l\'avviso dice quanti nodi si vedono su quanti e lascia scegliere quanti mostrarne', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora')
    await vi.waitFor(() => expect(wrapper.find('.ridotta').exists()).toBe(true))
    const t = wrapper.find('.ridotta').text()
    expect(t).toContain('si vedono i 1.500 nodi più legati su 68.819')
    expect(t).toContain('le misure sono calcolate su quelli mostrati')
    const scelte = wrapper.findAll('.ridotta .limite')
    expect(scelte.map(b => b.text())).toEqual(['500', '1.500', '3.000', '5.000'])
    expect(scelte[1].attributes('aria-pressed')).toBe('true')
    expect(scelte[1].attributes('disabled')).toBeDefined()
    await scelte[2].trigger('click')
    await vi.waitFor(() => expect(router.currentRoute.value.query.limite).toBe('3000'))
    await vi.waitFor(() => expect(ultima().limite).toBe('3000'))
    await vi.waitFor(() => expect(wrapper.find('.ridotta').text()).toContain('si vedono i 3.000 nodi'))
    await wrapper.findAll('.ridotta .limite')[1].trigger('click')               // torna a quello solito
    await vi.waitFor(() => expect(router.currentRoute.value.query.limite).toBeUndefined())
  })

  it('REQ-NF-06 la rete intera non ha avviso', async () => {
    simulaApi(api as never, risposte(() => ({ ...d.esplorazione(), ridotta: null })))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    await vi.waitFor(() => expect(get.mock.calls.some(c => c[0] === 'esplora/')).toBe(true))
    await vi.waitFor(() => expect(wrapper.find('.sintesi').exists()).toBe(true))
    expect(wrapper.find('.ridotta').exists()).toBe(false)
  })
})
