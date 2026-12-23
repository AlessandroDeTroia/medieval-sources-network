// Portale in altre lingue (REQ-UI-57, REQ-NF-22): vocabolari completi, indirizzi per lingua, scelta ricordata,
// proposta alla prima visita, parole del server tradotte.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import InvitoLingua from '../src/components/InvitoLingua.vue'
import SceltaLingua from '../src/components/SceltaLingua.vue'
import { LINGUE, SOLO_CANONICO_ITALIANO, TRADOTTE, cambiaLingua, conLingua, daProporre, linguaDa, ricorda, tr, usaVocabolario, versoLaRicordata } from '../src/lingua'
import de from '../src/lingue/de.json'
import en from '../src/lingue/en.json'
import fr from '../src/lingue/fr.json'
import server from '../src/lingue/server.json'
import { traduciRisposta, traduciTesto } from '../src/lingue/server'
import { impostaTesta } from '../src/seo'
import { monta } from './aiuti'

const VOCABOLARI: Record<string, Record<string, string>> = { en, de, fr }
/** Chiavi che il codice passa a tr() in una variabile: misure, certezze, tipo di testo predefinito. */
const DA_VARIABILE = ['grado', 'forza', 'betweenness', 'closeness', 'eigenvector', 'ponte', 'menzioni', 'inferite', 'comunita', 'cronaca', 'alta', 'media', 'bassa', 'senza anomalie']

function chiaviNelCodice(): Set<string> {
  const trovate = new Set<string>()
  const cerca = (cartella: string) => {
    for (const voce of readdirSync(cartella, { withFileTypes: true })) {
      const p = join(cartella, voce.name)
      if (voce.isDirectory()) cerca(p)
      else if (/\.(ts|vue)$/.test(p) && !p.endsWith('/lingua.ts')) {
        for (const m of readFileSync(p, 'utf8').replaceAll('&quot;', '"').matchAll(/\btr\(\s*'((?:[^'\\]|\\.)*)'/g)) trovate.add(m[1].replace(/\\(.)/g, '$1'))
      }
    }
  }
  cerca(join(__dirname, '..', 'src'))
  return trovate
}
const segnaposti = (s: string) => [...new Set(s.match(/\{\w+\}/g) ?? [])].sort()

afterEach(() => { usaVocabolario({}, 'it'); localStorage.clear() })

describe('Vocabolari', () => {
  const usate = new Set([...chiaviNelCodice(), ...server, ...DA_VARIABILE])

  it.each(Object.keys(VOCABOLARI))('REQ-UI-57 %s: ogni testo ha la sua traduzione, con gli stessi valori, e nessuna avanza', lingua => {
    const v = VOCABOLARI[lingua]
    expect([...usate].filter(k => !v[k])).toEqual([])
    expect(Object.keys(v).filter(k => !usate.has(k))).toEqual([])
    expect(Object.keys(v).filter(k => String(segnaposti(k)) !== String(segnaposti(v[k])))).toEqual([])
    // un testo attaccato a quello che precede («; il secondo…») resta attaccato: lo spazio in testa è solo voluto
    expect(Object.keys(v).filter(k => v[k] !== v[k].trimEnd())).toEqual([])
  })

  it('REQ-UI-57 le lingue del menu sono quelle che hanno un vocabolario', () => {
    expect(LINGUE.map(l => l.id)).toEqual(['it', ...Object.keys(VOCABOLARI)])
  })
})

describe('Traduzione', () => {
  it('REQ-UI-57 mette i valori al loro posto; senza traduzione resta l\'italiano', () => {
    usaVocabolario({ '{n} persone': '{n} people' }, 'en')
    expect(tr('{n} persone', { n: 3 })).toBe('3 people')
    expect(tr('Testo mai tradotto {n}', { n: 1 })).toBe('Testo mai tradotto 1')
  })

  it('REQ-UI-57 in francese «de» si elide davanti a vocale', () => {
    usaVocabolario(fr, 'fr')
    expect(tr('Intorno a {0}', { 0: 'Alessandro' })).toBe('Autour d’Alessandro')
    expect(tr('Intorno a {0}', { 0: 'Ruggero' })).toBe('Autour de Ruggero')
  })

  it('REQ-UI-57 traduce le parole scritte dal server e lascia com\'è ciò che viene dalle fonti', () => {
    usaVocabolario(en, 'en')
    const r = traduciRisposta({
      tipi: [{ codice: 'figlio-di', etichetta: 'figlio o figlia di' }], livello: { etichetta: 'parentela e matrimonio' },
      avvertenze: ['Regole di parentela non applicate a 1.234 schede con più di 20 figli o coniugi: probabilmente più persone in una scheda sola.'],
      fonte: { titolo: 'parentela e matrimonio', nome: 'coniuge di' }, tipi_fonte: [{ codice: 'narrative', nome: 'Narrativa' }], quanti: 3, vuoto: null,
      relazioni: [{ lettura: 'vedova di', stato: 'non verificato', altro: { label: 'madre' } }],
    })
    // lo stato resta com'è perché serve ai filtri: lo traduce la pagina quando lo mostra
    expect(r).toMatchObject({ relazioni: [{ lettura: 'widow of', stato: 'non verificato', altro: { label: 'madre' } }] })
    expect(r).toMatchObject({
      tipi: [{ codice: 'figlio-di', etichetta: 'son or daughter of' }], livello: { etichetta: 'kinship and marriage' },
      fonte: { titolo: 'parentela e matrimonio', nome: 'coniuge di' }, tipi_fonte: [{ nome: 'Narrative' }], quanti: 3, vuoto: null,
    })
    expect((r as { avvertenze: string[] }).avvertenze[0]).toContain('not applied to')
    expect(traduciTesto('Cronaca di Falcone')).toBe('Cronaca di Falcone')
  })
})

describe('Indirizzi e scelta', () => {
  it('REQ-NF-22 la lingua è il primo pezzo dell\'indirizzo; quelli di sempre restano in italiano', () => {
    expect([linguaDa('/esplora'), linguaDa('/en/esplora'), linguaDa('/de'), linguaDa('/enea')]).toEqual(['it', 'en', 'de', 'it'])
    expect(conLingua('/esplora', 'fr')).toBe('/fr/esplora')
    expect(conLingua('/fr/esplora', 'de')).toBe('/de/esplora')
    expect(conLingua('/fr/', 'it')).toBe('/')
    expect(conLingua('/', 'en')).toBe('/en/')
  })

  it('REQ-UI-57 cambiare lingua resta sulla pagina con i suoi filtri e si ricorda', () => {
    const assign = vi.fn()
    cambiaLingua('de', { pathname: '/en/esplora', search: '?unita=sentence', hash: '#x', assign } as unknown as Location)
    expect(assign).toHaveBeenCalledWith('/de/esplora?unita=sentence#x')
    expect(versoLaRicordata({ pathname: '/', search: '', hash: '' })).toBe('/de/')
    // un indirizzo condiviso apre sempre la lingua che dice
    expect(versoLaRicordata({ pathname: '/esplora', search: '', hash: '' })).toBeNull()
  })

  it('REQ-UI-57 alla prima visita propone la lingua del browser, poi quella scelta', () => {
    expect(daProporre(['de-AT', 'en'])).toBe('de')
    expect(daProporre(['es', 'fr-CA'])).toBe('fr')
    expect(daProporre(['it-IT', 'en'])).toBeNull()
    expect(daProporre(['es'])).toBeNull()
    ricorda('it')
    expect(daProporre(['de'])).toBeNull()
  })

  it('REQ-NF-22 la testata indica tutte le versioni della pagina, e nessuna per le sezioni solo italiane', () => {
    const versioni = () => Object.fromEntries([...document.head.querySelectorAll<HTMLLinkElement>('link[hreflang]')].map(l => [l.hreflang, new URL(l.href).pathname]))
    impostaTesta({ titolo: 'x', canonico: '/esplora', tradotta: true })
    expect(versioni()).toEqual({ it: '/esplora', en: '/en/esplora', de: '/de/esplora', fr: '/fr/esplora', 'x-default': '/esplora' })
    impostaTesta({ titolo: 'x', canonico: '/bibliografia' })
    expect(versioni()).toEqual({})
  })

  it('REQ-NF-22 le pagine tradotte sono le stesse che il server dichiara tradotte', () => {
    const backend = readFileSync(join(__dirname, '../../backend/config/lingue.py'), 'utf8')
    const pagine = [...backend.match(/TRADOTTE = \((.*?)\)/s)![1].matchAll(/"\/([\w-]*)"/g)].map(m => m[1] || 'progetto')
    expect([...pagine, 'accedi', ...SOLO_CANONICO_ITALIANO].sort()).toEqual([...TRADOTTE].sort())
  })
})

describe('Componenti', () => {
  it('REQ-UI-57 la tendina elenca ogni lingua col suo nome, segna quella in uso e porta alla stessa pagina con gli stessi filtri', async () => {
    window.history.replaceState(null, '', '/esplora?vista=rete')
    const w = mount(SceltaLingua, { attachTo: document.body })
    const apri = w.find('button')
    expect(w.find('#menu-lingua').exists()).toBe(false)
    await apri.trigger('click')
    expect(apri.attributes('aria-expanded')).toBe('true')
    const voci = w.findAll('#menu-lingua a')
    expect(voci.map(v => v.text())).toEqual(LINGUE.map(l => l.nome))
    expect(voci.map(v => v.attributes('lang'))).toEqual(LINGUE.map(l => l.id))
    expect(voci.map(v => v.attributes('href'))).toEqual(['/esplora?vista=rete', '/en/esplora?vista=rete', '/de/esplora?vista=rete', '/fr/esplora?vista=rete'])
    expect(voci.filter(v => v.attributes('aria-current')).map(v => v.text())).toEqual(['Italiano'])
    await voci[0].trigger('click')                                                         // quella in uso: si chiude e basta
    expect(w.find('#menu-lingua').exists()).toBe(false)
    w.unmount()
    window.history.replaceState(null, '', '/')
  })

  it('REQ-UI-57 la tendina si chiude con Esc, che riporta al pulsante, e toccando altrove', async () => {
    const w = mount(SceltaLingua, { attachTo: document.body })
    const apri = w.find('button')
    await apri.trigger('click')
    await w.find('#menu-lingua a').trigger('keydown', { key: 'Escape' })
    expect(w.find('#menu-lingua').exists()).toBe(false)
    expect(document.activeElement).toBe(apri.element)
    await apri.trigger('click')
    document.body.click()
    await w.vm.$nextTick()
    expect(w.find('#menu-lingua').exists()).toBe(false)
    w.unmount()
  })

  it('REQ-UI-57 l\'invito parla la lingua del browser e, se rifiutato, non torna', async () => {
    vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['fr-FR'])
    const { wrapper: w } = await monta(InvitoLingua, {}, '/esplora')
    expect(w.text()).toContain('Cette page est aussi disponible en français.')
    await w.find('button.chiudi').trigger('click')
    expect(w.text()).toBe('')
    expect((await monta(InvitoLingua, {}, '/esplora')).wrapper.text()).toBe('')
    localStorage.clear()
    expect((await monta(InvitoLingua, {}, '/bibliografia')).wrapper.text()).toBe('')      // sezione solo in italiano: niente da proporre
    vi.restoreAllMocks()
  })
})
