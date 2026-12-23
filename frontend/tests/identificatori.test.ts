// Identificatori in evidenza (REQ-UI-45) e collegamenti esterni in una nuova finestra (REQ-UI-46).
import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ExternalId } from '../src/api'
import { apriFuoriGliEsterni, esterno } from '../src/collegamenti'
import SigleArchivi from '../src/components/SigleArchivi.vue'
import { identificativi } from '../src/etichette'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

vi.mock('../src/api', async (orig) => ({ ...(await orig<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn() }))
const api = await import('../src/api')

const id = (scheme: string, value: string, extra: Partial<ExternalId> = {}): ExternalId => ({ scheme, value, cert: 'high', ignored: false, ...extra })
const TANCREDI = [id('source', 'falcando#p1'), id('norman-sicily', '12807416'), id('wikidata', 'http://www.wikidata.org/entity/Q468653')]

describe('Identificatori', () => {
  it('REQ-UI-45 sigle, codici e indirizzi, con Wikidata per primo e senza le chiavi della fonte', () => {
    expect(identificativi(TANCREDI).map(x => [x.sigla, x.codice, x.url])).toEqual([
      ['WD', 'Q468653', 'http://www.wikidata.org/entity/Q468653'], ['NS', '12807416', 'https://www.normansicily.org/people/12807416']])
    expect(identificativi([id('viaf', '9'), id('gnd', '118'), id('pleiades', '44'), id('geonames', '3')]).map(x => x.url)).toEqual([
      'https://www.geonames.org/3', 'https://pleiades.stoa.org/places/44', 'https://viaf.org/viaf/9', 'https://d-nb.info/gnd/118'])
    expect(identificativi([id('uri', 'javascript:alert(1)')])[0]).toMatchObject({ sigla: 'URI', url: '' })
    expect(identificativi(null)).toEqual([])
  })

  it('REQ-UI-45 le sigle aprono una nuova finestra; quelle messe da parte non compaiono', () => {
    const w = mount(SigleArchivi, { props: { ids: [...TANCREDI, id('viaf', '9', { ignored: true }), id('uri', 'x')], codici: true } })
    const link = w.findAll('a')
    expect(link.map(a => a.find('abbr').text())).toEqual(['WD', 'NS'])
    expect(link.every(a => a.attributes('target') === '_blank' && a.attributes('rel') === 'noopener')).toBe(true)
    expect(link[1].text()).toContain('12807416')
    expect(link[1].attributes('title')).toContain('Norman Sicily Project')
    expect(w.text()).not.toContain('VIAF')
    expect(mount(SigleArchivi, { props: { ids: [TANCREDI[0]] } }).find('.sigle').exists()).toBe(false)
  })

  it('REQ-UI-45 la scheda elenca il Norman Sicily Project tra gli identificatori, in alto e in «Archivi esterni»', async () => {
    simulaApi(api as never, { 'entita/11/': { ...d.manfredi, external_ids: TANCREDI }, 'entita/11/profilo/': d.profilo, 'entita/11/esterni/': [] })
    const SchedaView = (await import('../src/views/SchedaView.vue')).default
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11?vista=archivi')
    expect(wrapper.findAll('.profilo a.sigla')).toHaveLength(2)
    const riga = wrapper.findAll('.identificatori li')[1]
    expect(riga.text()).toContain('Norman Sicily Project')
    expect(riga.text()).toContain('riconosciuta dall\'identificativo Wikidata')
    expect(riga.find('a').attributes('href')).toBe('https://www.normansicily.org/people/12807416')
    expect(wrapper.find('#scheda-archivi .n').text()).toBe('2')
  })
})

describe('Collegamenti fuori dal portale', () => {
  let smetti = () => {}
  afterEach(() => { smetti(); document.body.innerHTML = '' })

  it('REQ-UI-46 distingue gli altri siti dal portale', () => {
    const qui = 'https://network.example.org/schede/1'
    expect(['https://orcid.org/1', '//altro.org/x', 'http://network.example.org/'].map(h => esterno(h, qui))).toEqual([true, true, true])
    expect(['/admin/', '#x', 'https://network.example.org/api/reti/1/esporta/', 'mailto:a@b.it', 'http://['].map(h => esterno(h, qui)))
      .toEqual([false, false, false, false, false])
  })

  it('REQ-UI-46 anche i collegamenti scritti da una libreria che ferma i clic si aprono fuori', () => {
    document.body.innerHTML = '<div id="mappa"><a id="osm" rel="license" href="https://www.openstreetmap.org/copyright"><b>OSM</b></a></div><a id="admin" href="/admin/">x</a><p>x</p>'
    document.getElementById('mappa')!.addEventListener('click', e => { e.preventDefault(); e.stopPropagation() })
    document.getElementById('admin')!.addEventListener('click', e => e.preventDefault())
    smetti = apriFuoriGliEsterni()
    document.querySelector('b')!.click()
    document.getElementById('admin')!.click()
    document.querySelector('p')!.click()
    const osm = document.getElementById('osm') as HTMLAnchorElement
    expect([osm.target, osm.rel]).toEqual(['_blank', 'license noopener'])
    expect((document.getElementById('admin') as HTMLAnchorElement).target).toBe('')
  })
})
