// Pannello delle verifiche di una rete: robustezza e modello nullo.
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), post: vi.fn(),
}))
import * as api from '../src/api'
import NetworkChecks from '../src/components/NetworkChecks.vue'
import * as d from './dati'

const post = api.post as unknown as ReturnType<typeof vi.fn>
beforeEach(() => post.mockReset())

describe('Verifiche della rete', () => {
  it('REQ-VAL-51 REQ-RET-07 mostra la stabilità delle classifiche per variante e per sezione', () => {
    const w = mount(NetworkChecks, { props: { run: { ...d.rete, checks: d.verifiche } } })
    const righe = w.findAll('table').at(0)!.findAll('tbody tr')
    expect(righe.map(r => r.find('td').text())).toEqual(['con le menzioni inferite', 'unità paragrafo invece di frase'])
    expect(righe[0].text()).toContain('0.85')
    expect(righe[0].text()).toContain('80%')
    expect(w.find('.sezioni').text()).toContain('tra 0.89 e 0.99')
    expect(w.find('.sezioni').text()).toContain('book 8')
  })

  it('REQ-VAL-51 togliendo una fonte alla volta', () => {
    const fonti = { ...d.verifiche[0], result: { ...d.verifiche[0].result, tolta: 'fonte' as const, fonti: 2,
      senza_una_sezione: [{ ...d.verifiche[0].result.senza_una_sezione[0], sezione: 'Registri angioini XXXVIII' }],
      sezione_piu_influente: 'Registri angioini XXXVIII' } }
    const w = mount(NetworkChecks, { props: { run: { ...d.rete, checks: [fonti] } } })
    expect(w.find('.sezioni').text()).toContain('una fonte alla volta')
    expect(w.find('.sezioni').text()).toContain('la fonte che pesa di più è Registri angioini XXXVIII')
  })

  it('REQ-VAL-51 confronta le statistiche con il modello nullo e segnala i nodi fuori dal caso', () => {
    const w = mount(NetworkChecks, { props: { run: { ...d.rete, checks: d.verifiche } } })
    const nullo = w.findAll('table').at(1)!
    const modularita = nullo.findAll('tbody tr').find(r => r.text().startsWith('Modularità'))!
    expect(modularita.text()).toContain('0.505')
    expect(modularita.text()).toContain('0.299 ± 0.021')
    expect(modularita.text()).toContain('< 0.01')
    expect(nullo.text()).toContain('0.70')                       // p non significativo mostrato com'è
    const [intermediari, pochi] = w.findAll('ol.estremi')
    expect(intermediari.findAll('li').map(li => li.text())).toEqual(['99 z 9', 'Galvano Lancia z 8.7'])
    expect(pochi.text()).toContain('Manfredi di Svevia 22 invece di 32')
    expect(w.text()).toContain('Strona et al. 2014')
  })

  it('REQ-VAL-51 senza verifiche: le calcola su richiesta', async () => {
    post.mockResolvedValue({ task: 't', verifiche: [1, 2] })
    const w = mount(NetworkChecks, { props: { run: d.rete } })
    expect(w.text()).toContain('Nessuna verifica calcolata')
    await w.find('button').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('reti/2/verifica/', { campioni: 100 })
    expect(w.emitted('updated')).toHaveLength(1)
  })

  it('mostra l\'errore del calcolo', async () => {
    post.mockRejectedValueOnce(new Error('i campioni del modello nullo vanno da 10 a 1000'))
    const w = mount(NetworkChecks, { props: { run: d.rete } })
    await w.find('button').trigger('click')
    await flushPromises()
    expect(w.find('.error').text()).toContain('da 10 a 1000')
  })

  it('casi senza sezioni e senza nodi estremi', () => {
    const soloRobustezza = { ...d.verifiche[0], result: { ...d.verifiche[0].result, senza_una_sezione: [] } }
    const solo = mount(NetworkChecks, { props: { run: { ...d.rete, checks: [soloRobustezza] } } })
    expect(solo.find('.sezioni').exists()).toBe(false)
    const troppe = { ...d.verifiche[0], result: { ...d.verifiche[0].result, senza_una_sezione: [], sezioni: 961, fonti: 1 } }
    const registro = mount(NetworkChecks, { props: { run: { ...d.rete, checks: [troppe] } } })
    expect(registro.find('.sezioni').text()).toContain('961 sezioni')
    const nulloVuoto = { ...d.verifiche[1], result: { ...d.verifiche[1].result, per_nodo: {} } }
    const vuoto = mount(NetworkChecks, { props: { run: { ...d.rete, checks: [nulloVuoto] } } })
    expect(vuoto.findAll('p').filter(p => p.text() === 'Nessuno.')).toHaveLength(2)
  })
})
