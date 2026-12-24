// Bibliografia per temi (REQ-UI-40): dati coerenti con le note di docs/, ricerca, scelta del tema.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { existsSync, readFileSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { TEMI, VOCI, cerca, indirizzo, nomeNota } from '../src/bibliografia'
import BibliografiaView from '../src/views/BibliografiaView.vue'
import { monta } from './aiuti'

const RADICE = resolve(__dirname, '../..')
const pulisci = (doi: string) => decodeURIComponent(doi).toLowerCase()
/** I DOI nei collegamenti di una nota; le parentesi fanno parte di alcuni DOI (10.1016/0378-8733(78)90021-7). */
function doiDi(testo: string): string[] {
  return [...testo.matchAll(/https:\/\/doi\.org\/(10\.\d{4,9}\/(?:[^\s()<>\]]|\([^\s()]*\))+)/g)]
    .map(m => pulisci(m[1].replace(/[.,;:]+$/, '')))
}
/** Non sono voci a sé: la ristampa di Bright et al. 2021 e i dati di replica di Müller-Crepon et al. 2025. */
const ALTRI = new Set(['10.1016/j.socnet.2022.01.008', '10.7910/dvn/pz2vkq'])

describe('Bibliografia', () => {
  it('REQ-UI-40 ogni DOI citato nelle note è nella bibliografia, con la nota che lo cita', () => {
    const perDoi = new Map(VOCI.filter(v => v.doi).map(v => [pulisci(v.doi!), v]))
    const mancanti: string[] = []
    let citati = 0
    for (const f of readdirSync(resolve(RADICE, 'docs')).filter(n => n.endsWith('.md'))) {
      for (const doi of doiDi(readFileSync(resolve(RADICE, 'docs', f), 'utf-8'))) {
        if (ALTRI.has(doi)) continue
        citati++
        if (!perDoi.get(doi)?.note.includes(`docs/${f}`)) mancanti.push(`${doi} (docs/${f})`)
      }
    }
    expect(citati).toBeGreaterThan(100)
    expect([...new Set(mancanti)]).toEqual([])
  })

  it('REQ-UI-40 voci complete, senza doppioni, con temi e note che esistono', () => {
    const temi = new Set(TEMI.map(t => t.id))
    expect(new Set(VOCI.map(v => v.id)).size).toBe(VOCI.length)
    const doi = VOCI.flatMap(v => (v.doi ? [pulisci(v.doi)] : []))
    expect(new Set(doi).size).toBe(doi.length)
    for (const v of VOCI) {
      expect(v.autori && v.titolo && v.sede, v.id).toBeTruthy()
      expect(v.anno, v.id).toMatch(/^(\d{4}(-\d{4})?|s\.d\.)$/)
      expect(temi.has(v.tema), v.id).toBe(true)
      expect(v.note.length, v.id).toBeGreaterThan(0)
      for (const n of v.note) expect(existsSync(resolve(RADICE, n)), `${v.id}: ${n}`).toBe(true)
    }
    for (const t of TEMI) expect(VOCI.some(v => v.tema === t.id), t.id).toBe(true)
  })

  it('REQ-UI-40 la ricerca ignora accenti e maiuscole e vuole tutte le parole', () => {
    expect(cerca(VOCI, 'rose emma 2017').map(v => v.id)).toEqual(['rose-2017'])
    expect(cerca(VOCI, '  ')).toHaveLength(VOCI.length)
    expect(cerca(VOCI, 'parola-inesistente')).toEqual([])
    expect(indirizzo({ ...VOCI[0], doi: '10.1/x' })).toBe('https://doi.org/10.1/x')
    expect(indirizzo({ ...VOCI[0], doi: undefined, url: undefined })).toBeNull()
    expect(nomeNota('docs/date-ereditate.md')).toBe('date ereditate')
    expect(nomeNota('backend/rfm/quality.py')).toBe('quality.py')
  })

  it('REQ-UI-40 voci per temi; il tema scelto sta nell\'indirizzo e la ricerca restringe', async () => {
    const { wrapper, router } = await monta(BibliografiaView, {}, '/bibliografia')
    expect(wrapper.findAll('section')).toHaveLength(TEMI.length)
    expect(wrapper.findAll('.voci li')).toHaveLength(VOCI.length)

    await wrapper.findAll('.temi button').find(b => b.text().startsWith('Diplomatica'))!.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.tema).toBe('diplomatica')
    expect(wrapper.findAll('section')).toHaveLength(1)
    expect(wrapper.find('section').text()).toContain('Cappelli A.')

    await wrapper.find('input[type="search"]').setValue('Tilahun')
    expect(wrapper.find('.esito').text()).toBe('1 voce')
    const voce = wrapper.find('#tilahun-2012')
    expect(voce.find('a').attributes('href')).toBe('https://doi.org/10.1214/12-AOAS566')
    expect(voce.text()).toContain('non letto per intero')
    expect(voce.find('.usata a').attributes('href')).toMatch(/\/docs\/date-ereditate\.md$/)

    await wrapper.find('input[type="search"]').setValue('parola-inesistente')
    expect(wrapper.text()).toContain('Nessuna voce con questa ricerca in questo tema.')
  })

  it('REQ-UI-40 lo studio su Benevento e le opere che cita, distinte da quelle lette', async () => {
    const nota = 'docs/bibliografia-benevento.md'
    // la bibliografia dello studio ha 17 voci, più lo studio stesso
    expect(VOCI.filter(v => v.note.includes(nota))).toHaveLength(18)
    const citate = VOCI.filter(v => v.soloCitata)
    expect(citate).toHaveLength(13)
    for (const v of citate) {
      expect(v.note, v.id).toEqual([nota])
      expect(v.nonIntero, v.id).toBeUndefined()
    }
    const { wrapper } = await monta(BibliografiaView, {}, '/bibliografia')
    expect(wrapper.find('#pispisa-1991').text()).toContain('citato, non letto')
    expect(wrapper.find('#de-troia-2018').text()).not.toContain('citato, non letto')
    expect(wrapper.find('#pratesi-1979').text()).not.toContain('citato, non letto')
  })

  it('REQ-ANA-12 centri di potere: ogni studio della nota è nel tema, e «non letto per intero» dice lo stesso nei due posti', async () => {
    const nota = 'docs/bibliografia-centri-di-potere.md'
    const testo = readFileSync(resolve(RADICE, nota), 'utf-8')
    const voci = VOCI.filter(v => v.note.includes(nota))
    // le tre famiglie chieste dal requisito: criminologica, investigativa, giuridica
    const id = voci.map(v => v.id)
    expect(id).toEqual(expect.arrayContaining(['berlusconi-2013', 'campana-2022', 'byrne-2026', 'unodc-2011', 'cassazione-2005', 'unione-europea-2024']))
    for (const v of voci) {
      expect(v.tema, v.id).toBe('potere')
      const dove = testo.split(`](${indirizzo(v)})`)
      expect(dove.length, `${v.id}: collegamento nella nota`).toBeGreaterThan(1)
      // bright-2021 è segnata per un'altra nota (docs/abbinamento.md)
      if (v.note.length > 1) continue
      for (const d of dove.slice(1)) {
        expect(/^\)?[ ,(]*non letto per intero/.test(d), `${v.id}: «non letto per intero» dopo ogni citazione`).toBe(!!v.nonIntero)
      }
    }
    const { wrapper } = await monta(BibliografiaView, {}, '/bibliografia?tema=potere')
    expect(wrapper.findAll('.voci li')).toHaveLength(VOCI.filter(v => v.tema === 'potere').length)
    expect(wrapper.find('#cassazione-2005').text()).toContain('non letto per intero')
  })

  it('REQ-ANA-12 i requisiti che la nota propone o precisa esistono nel catalogo e rimandano alla nota', () => {
    const nota = 'docs/bibliografia-centri-di-potere.md'
    const testo = readFileSync(resolve(RADICE, nota), 'utf-8')
    const catalogo = readFileSync(resolve(RADICE, 'docs/requisiti.yml'), 'utf-8').split('\n')
    const riga = (r: string) => catalogo.find(l => l.includes(`{id: ${r},`))
    expect([...new Set(testo.match(/REQ-[A-Z]+-\d+/g))].filter(r => !riga(r))).toEqual([])
    const tabella = testo.split('## Requisiti nuovi e precisati')[1].split('\n## ')[0]
    const proposti = [...tabella.matchAll(/^\| \**(REQ-[A-Z]+-\d+)\** \((?:nuovo|precisato)\)/gm)].map(m => m[1])
    expect(proposti).toHaveLength(11)
    for (const r of proposti) expect(riga(r), r).toContain(nota)
  })

  it('REQ-UI-40 un tema sconosciuto nell\'indirizzo mostra tutto', async () => {
    const { wrapper } = await monta(BibliografiaView, {}, '/bibliografia?tema=altro')
    expect(wrapper.findAll('.voci li')).toHaveLength(VOCI.length)
  })
})
