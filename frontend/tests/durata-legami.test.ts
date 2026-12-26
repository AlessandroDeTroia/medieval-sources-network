// La durata dei legami in Esplora (REQ-RET-10): indirizzo, comandi accanto al periodo, legame scelto, parole.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import DurataLegami from '../src/components/DurataLegami.vue'
import { descriviDurata, regoleInParole } from '../src/durata'
import { azzeraSessione } from '../src/sessione'
import EsploraView from '../src/views/EsploraView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
beforeEach(() => { get.mockReset(); azzeraSessione() })

const stato: api.StatoDurate = {
  interazioni: 1, legami: '', fuori: { non_ancora: 2, finito: 3, senza_data: 0 },
  regole: [
    { tipo: 'fedele-di', etichetta: 'è fedele o vassallo di', regola: 'fino-alla-fine', predefinita: 'fino-alla-fine' },
    { tipo: 'favorisce', etichetta: 'aiuta o favorisce', regola: 'interazione', predefinita: 'interazione' },
  ],
}
const leggi = (x: Record<string, unknown>) => api.exploreParams(api.parseExplore(x))

describe('Durata dei legami: indirizzo', () => {
  it('REQ-RET-10 sta nell\'indirizzo solo se cambia qualcosa, e solo con un periodo', () => {
    const q = { dal: '1240', al: '1250', livelli: 'feudale' }
    expect(leggi(q)).toEqual(q)
    const scelto = { ...q, durate: 'fedele-di:interazione,ufficio-in:fino-alla-fine', interazioni: '2', legami: 'attivi' }
    expect(leggi(scelto)).toEqual(scelto)
    expect(leggi({ ...q, durate: 'nessuna' }).durate).toBe('nessuna')
    expect(leggi({ livelli: 'feudale', durate: 'nessuna', interazioni: '2' })).toEqual({ livelli: 'feudale' })
    expect(leggi({ ...q, durate: 'fedele-di:boh', legami: 'boh', interazioni: '7' })).toEqual(q)
  })
  it('REQ-RET-10 le sole parentele escludono la co-presenza; senza livelli la scelta non conta', () => {
    expect(leggi({ livelli: 'parentela', legami: 'potenziali' })).toEqual({ livelli: 'parentela', legami: 'potenziali', copresenza: '0' })
    expect(leggi({ legami: 'potenziali' })).toEqual({})
  })
})

describe('Durata dei legami: parole', () => {
  const x = { tipo: 'fedele-di', da: 1240, a: 1250, fino: 1250, inizio: 'attestazione', fine: 'morte' } as api.DurataLegame
  it('REQ-RET-10 dice da quando a quando e perché, e ciò che non si sa', () => {
    expect(descriviDurata(x)).toBe('dal 1240 (dalle fonti) al 1250 (morte di uno dei due)')
    expect(descriviDurata({ ...x, a: null, fino: 1244, fine: '' })).toBe('dal 1240 (dalle fonti); fine non nota, contato fino al 1244')
    expect(descriviDurata({ ...x, da: null, inizio: '' })).toBe('inizio non noto, finito entro il 1250 (morte di uno dei due)')
    expect(descriviDurata({ ...x, a: 1240, fino: 1240, fine: 'attestazione' })).toBe('attestato nel 1240')
    expect(descriviDurata({ ...x, fine: 'attestazione' })).toBe('attestato tra il 1240 e il 1250')
    expect(regoleInParole({ ...stato, interazioni: 2 })).toBe('solo gli anni attestati: aiuta o favorisce; fino alla morte o alla rottura: è fedele o vassallo di; '
      + 'le interazioni valgono anche nell\'anno seguente')
  })
})

describe('Durata dei legami: comandi', () => {
  const crea = (altro = {}) => mount(DurataLegami, { props: { stato, conPeriodo: true, conLivelli: true, durate: {}, interazioni: 1, legami: '', ...altro }, attachTo: document.body })
  it('REQ-RET-10 si apre, dice chi resta fuori e cambia una regola alla volta', async () => {
    const w = crea()
    expect(w.find('select').exists()).toBe(false)
    await w.find('.apri-durate').trigger('click')
    expect(w.text()).toContain('già finite 3, non ancora cominciate 2.')
    const regole = w.findAll('.elenco-regole select')
    expect(regole.map(s => (s.element as HTMLSelectElement).value)).toEqual(['fino-alla-fine', 'interazione'])
    await regole[0].setValue('interazione')
    expect(w.emitted('durate')).toEqual([[{ 'fedele-di': 'interazione' }]])
    await w.find('.riga select').setValue('2')
    expect(w.emitted('interazioni')).toEqual([[2]])
    await w.find('.attivi-potenziali').setValue('potenziali')
    expect(w.emitted('legami')).toEqual([['potenziali']])
    await w.find('.durata-legami').trigger('keydown', { key: 'Escape' })
    expect(w.find('select').exists()).toBe(false)
    w.unmount()
  })
  it('REQ-RET-10 tornare a una regola di partenza la toglie dalle scelte; «nessuna» si può ritoccare', async () => {
    const w = crea({ durate: { 'fedele-di': 'interazione' } })
    await w.find('.apri-durate').trigger('click')
    await w.findAll('.elenco-regole select')[0].setValue('fino-alla-fine')
    await w.findAll('.comandi button')[0].trigger('click')
    await w.findAll('.comandi button')[1].trigger('click')
    expect(w.emitted('durate')).toEqual([[{}], [{}], ['nessuna']])
    await w.setProps({ durate: 'nessuna' })
    expect((w.findAll('.elenco-regole select')[0].element as HTMLSelectElement).value).toBe('interazione')
    await w.findAll('.elenco-regole select')[1].setValue('tutta-la-vita')
    expect(w.emitted('durate')!.at(-1)).toEqual([{ 'fedele-di': 'interazione', favorisce: 'tutta-la-vita' }])
    document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    await w.vm.$nextTick()
    expect(w.find('select').exists()).toBe(false)
    w.unmount()
  })
})

describe('Durata dei legami in Esplora', () => {
  const risposte = { 'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni), 'livelli/': { livelli: [], tipi: [] },
    'esplora/': (p: Record<string, string>) => ({ ...d.esplorazione(), durate: { ...stato, legami: p.legami ?? '' },
      livelli: { accesi: p.livelli ? p.livelli.split(',') : [], copresenza: p.copresenza !== '0', pesi: {}, disponibili: [], avvertenze: [] } }) }
  const ultima = () => get.mock.calls.filter(c => c[0] === 'esplora/').at(-1)![1] as Record<string, string>

  it('REQ-RET-10 compare con un periodo o con i livelli accesi; le scelte sono etichette che si tolgono', async () => {
    simulaApi(api as never, risposte)
    const senza = await monta(EsploraView, {}, '/esplora')
    expect(senza.wrapper.findComponent(DurataLegami).exists()).toBe(false)
    const { wrapper } = await monta(EsploraView, {}, '/esplora?dal=1255&al=1260&livelli=parentela')
    const c = wrapper.findComponent(DurataLegami)
    c.vm.$emit('legami', 'potenziali')
    await vi.waitFor(() => expect(ultima()).toMatchObject({ legami: 'potenziali', copresenza: '0' }))
    c.vm.$emit('interazioni', 2)
    c.vm.$emit('durate', 'nessuna')
    await vi.waitFor(() => expect(ultima()).toMatchObject({ interazioni: '2', durate: 'nessuna' }))
    const etichette = wrapper.find('.etichette')
    expect(etichette.text()).toContain('solo parentele')
    await wrapper.find('[aria-label="Mostra legami attivi e parentele"]').trigger('click')
    await wrapper.find('[aria-label="Torna alle durate di partenza"]').trigger('click')
    await wrapper.find('[aria-label="Conta le interazioni solo nel loro anno"]').trigger('click')
    await vi.waitFor(() => { const u = ultima(); expect([u.legami, u.copresenza, u.durate, u.interazioni]).toEqual([undefined, undefined, undefined, undefined]) })
  })
})
