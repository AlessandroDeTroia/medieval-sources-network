// Linea del tempo nella scheda di una persona (REQ-UI-11): provenienze distinte, date incerte, incoerenze segnalate.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({ ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn() }))
import * as api from '../src/api'
import LineaVita from '../src/components/LineaVita.vue'
import { arco, barra, momento, righe, scriviAnni, senzaData, trattiFuori } from '../src/linea'
import SchedaView from '../src/views/SchedaView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const t = (da: number | null, a = da) => ({ da, a, precisione: 'anno', data: null, calendario: 'giuliano', testo: '' }) as api.TempoEsterno
let id = 0
const fatto = (tipo: api.FattoLinea['tipo'], da: number | null, a: number | null, over: Partial<api.FattoLinea> = {}): api.FattoLinea => ({
  id: ++id, tipo, etichetta: '', da, a, tempo: {}, archivio: 'wikidata', elemento: 'Q160349', riferimenti: 1, stato: 'informativo', prevale: null, fuori: '', ...over })
const LINEA = (over: Partial<api.LineaPersona> = {}): api.LineaPersona => ({
  scheda: 1, vita: { nascita: { da: 1232, a: 1232, archivio: 'wikidata' }, morte: { da: 1266, a: 1266, archivio: 'wikidata' } },
  fatti: [fatto('nascita', 1232, 1232, { tempo: { tempo: t(1232) }, riferimenti: 0 }), fatto('morte', 1266, 1266, { tempo: { tempo: t(1266) } }),
    fatto('carica', 1258, null, { etichetta: 're di Sicilia', tempo: { inizio: t(1258) }, stato: 'proposta' }),
    fatto('evento', 1266, 1266, { etichetta: 'battaglia di Benevento', tempo: { tempo: t(1266) }, stato: 'accettato' }),
    fatto('evento', 1300, 1300, { id: 99, etichetta: 'traslazione', tempo: { tempo: t(1300) }, fuori: 'dopo' }),
    fatto('carica', null, null, { etichetta: 'vicario' })],
  incoerenze: [
    { codice: 'menzioni_dopo', archivio: 'wikidata', anno: 1266, menzioni: 2, documenti: 7,
      esempi: [{ documento: 4, versione: 3, titolo: 'Mandato al giustiziere', fonte: 'Registri angioini', da: 1270, a: 1270 }] },
    { codice: 'fatto_dopo', archivio: 'wikidata', anno: 1266, fatto: 99 }],
  menzioni: { serie: [{ anno: 1258, marcate: 3, inferite: 1, fuori: 0 }, { anno: 1270, marcate: 2, inferite: 0, fuori: 2 }], senza_data: 5, di_un_defunto: 1 }, ...over })

beforeEach(() => { get.mockReset() })

describe('REQ-UI-11 date e barre', () => {
  it('REQ-UI-11 una data imprecisa occupa i suoi anni come incerta, una aperta non si chiude', () => {
    expect([scriviAnni({ da: 1232, a: 1232 }), scriviAnni({ da: 1231, a: 1235 }), scriviAnni({ da: 1267, a: null }), scriviAnni({ da: null, a: 1200 }), scriviAnni(null)])
      .toEqual(['1232', '1231–1235', 'dopo il 1267', 'entro il 1200', ''])
    expect(barra({ da: 1230, a: 1232 }, { da: 1266, a: 1268 })).toEqual({ daPrima: false, oltre: false,
      tratti: [{ da: 1230, a: 1231, certo: false }, { da: 1232, a: 1266, certo: true }, { da: 1267, a: 1268, certo: false }] })
    expect(barra({ da: 1258, a: 1258 }, null)).toEqual({ daPrima: false, oltre: true, tratti: [{ da: 1258, a: 1258, certo: true }] })
    expect(barra(null, { da: 1266, a: 1266 })).toEqual({ daPrima: true, oltre: false, tratti: [{ da: 1266, a: 1266, certo: true }] })
    expect(barra({ da: 1240, a: 1260 }, { da: 1250, a: 1255 }).tratti).toEqual([{ da: 1240, a: 1260, certo: false }])   // si sovrappongono
    expect(barra(null, null).tratti).toEqual([])
    expect(momento({ da: 1201, a: 1300 }).tratti).toEqual([{ da: 1201, a: 1300, certo: false }])
  })

  it('REQ-UI-11 una riga per archivio con nascita e morte, poi i fatti; quelli senza data a parte', () => {
    const l = LINEA()
    l.fatti.push(fatto('morte', 1267, 1267, { archivio: 'norman-sicily', elemento: 'x' }))
    expect(righe(l.fatti).map(r => [r.nome, r.anni, r.archivio])).toEqual([
      ['Nascita e morte', '1232 – 1266', 'wikidata'], ['Morte', '1267', 'norman-sicily'], ['re di Sicilia', '1258 – ?', 'wikidata'],
      ['battaglia di Benevento', '1266', 'wikidata'], ['traslazione', '1300', 'wikidata']])
    expect(senzaData(l.fatti).map(f => f.etichetta)).toEqual(['vicario'])
    expect(arco(l)).toEqual({ da: 1229, a: 1303 })
    expect(arco(LINEA({ fatti: [], menzioni: { serie: [], senza_data: 0, di_un_defunto: 0 } }))).toBeNull()
  })

  it('REQ-UI-11 segni vicini diventano uno solo', () => {
    const s = [1270, 1272, 1290].map(anno => ({ anno, marcate: 1, inferite: 0, fuori: 1 }))
    expect(trattiFuori([...s, { anno: 1291, marcate: 1, inferite: 0, fuori: 0 }], 3)).toEqual([{ da: 1270, a: 1272 }, { da: 1290, a: 1290 }])
  })
})

describe('REQ-UI-11 la linea nella scheda', () => {
  it('REQ-UI-11 le provenienze sono distinte, con nome dell\'archivio, e ogni voce ha la sua data', async () => {
    const linea = LINEA()
    const { wrapper: w } = await monta(LineaVita, { linea })
    const legenda = w.find('.legenda').text()
    for (const x of ['menzione nella fonte', 'menzione inferita', 'archivio esterno', 'in vita, 1232–1266', 'da controllare']) expect(legenda).toContain(x)
    expect(w.findAll('.menzioni rect.marcata')).toHaveLength(2)
    expect(w.findAll('.menzioni rect.inferita')).toHaveLength(1)
    expect(w.find('.menzioni title').text()).toBe('1258: 4 menzioni · 1 inferite')
    const re = w.findAll('.fatti > li').find(x => x.text().includes('re di Sicilia'))!
    expect(re.text()).toContain('1258 – ?')
    expect(re.text()).toContain('proposta')
    expect(re.find('a').attributes('href')).toBe('https://www.wikidata.org/wiki/Q160349')
    expect(re.find('.sfuma.dopo').exists()).toBe(true)
    expect(w.find('.fatti .nome').attributes('title')).toContain('1232 (anno, calendario giuliano) · senza riferimenti')
    expect(w.text()).toContain('Senza data, quindi fuori dalla linea: vicario (Wikidata)')
  })

  it('REQ-UI-11 in un riquadro stretto ogni voce ha la sua corsia: anni, nome, archivio, e la vita come sfondo', async () => {
    const linea = LINEA()
    const { wrapper: w } = await monta(LineaVita, { linea })
    const re = w.findAll('.fatti > li').find(x => x.text().includes('re di Sicilia'))!
    expect(re.text().replace(/\s+/g, ' ')).toBe('1258 – ? re di Sicilia Wikidata proposta')
    expect(re.element.children[1].classList.contains('campo')).toBe(true)          // la barra segue la sua voce
    expect(w.findAll('.fatti > li').find(x => x.text().includes('Benevento'))!.text().replace(/\s+/g, ' ')).toBe('1266 battaglia di Benevento Wikidata · accettata')
    // arco 1229–1303, 75 anni: la vita va dall'inizio del 1232 alla fine del 1266
    const stile = (w.find('.disegno').element as HTMLElement).style
    expect(parseFloat(stile.getPropertyValue('--vita-da'))).toBeCloseTo(4, 5)
    expect(parseFloat(stile.getPropertyValue('--vita-a'))).toBeCloseTo((38 / 75) * 100, 5)
    // gli anni in cima e in fondo sono gli stessi
    const [cima, fondo] = w.findAll('.asse')
    expect(cima.text()).not.toBe('')
    expect(cima.text()).toBe(fondo.text())
  })

  it('REQ-UI-11 senza menzioni datate la loro riga non c\'è e lo dice la nota', async () => {
    const linea = LINEA({ incoerenze: [], menzioni: { serie: [], senza_data: 663, di_un_defunto: 0 } })
    const { wrapper: w } = await monta(LineaVita, { linea })
    expect(w.find('.menzioni').exists()).toBe(false)
    expect(w.find('.note').text()).toContain('Nessuna menzione in documenti datati. 663 menzioni sono in documenti senza data.')
  })

  it('REQ-UI-11 le incoerenze hanno un segno sulla linea e una spiegazione con i documenti', async () => {
    const linea = LINEA()
    const { wrapper: w } = await monta(LineaVita, { linea })
    expect(w.findAll('.segnale')).toHaveLength(1)
    expect(w.findAll('.fatti > li.fuori')).toHaveLength(1)
    const testo = w.find('.incoerenze').text()
    expect(testo).toContain('2 menzioni sono in documenti datati dopo la morte (1266, Wikidata)')
    expect(testo).toContain('«traslazione» comincia dopo la morte (1266, Wikidata)')
    expect(testo).toContain('e altri 6 documenti')
    expect(w.find('.incoerenze a').attributes('href')).toBe('/lettore/3?documento=4')
    expect(w.text()).toContain('Una menzione dopo la morte parla già di un defunto')
  })

  it('REQ-UI-11 date in contrasto, menzioni prima della nascita e fatti finiti prima si spiegano', async () => {
    const e = (da: number, archivio: string) => ({ da, a: da, archivio })
    const linea = LINEA({ incoerenze: [
      { codice: 'date_impossibili', nascita: e(1290, 'wikidata'), morte: e(1280, 'norman-sicily') },
      ...(['nascita', 'morte', 'floruit'] as const).map(tipo => ({ codice: 'archivi_discordi' as const, tipo, date: [e(1266, 'wikidata'), e(1280, 'norman-sicily')] })),
      { codice: 'menzioni_prima', archivio: 'wikidata', anno: 1232, menzioni: 1, documenti: 1, esempi: [] },
      { codice: 'menzioni_prima', archivio: 'wikidata', anno: 1232, menzioni: 3, documenti: 1, esempi: [] },
      { codice: 'menzioni_dopo', archivio: 'wikidata', anno: 1266, menzioni: 1, documenti: 1, esempi: [] },
      { codice: 'fatto_prima', archivio: 'wikidata', anno: 1232, fatto: 99 }] })
    const { wrapper: w } = await monta(LineaVita, { linea })
    // la riga delle date in contrasto ha il segno, ma non il colore di ciò che è fuori dalla vita
    expect(w.find('.fatti > li.vita [aria-label="da controllare"]').exists()).toBe(true)
    expect(w.find('.fatti > li.vita').classes()).not.toContain('fuori')
    const testo = w.find('.incoerenze').text()
    for (const x of ['nascita 1290 (Wikidata), morte 1280 (Norman Sicily Project)', 'sulla nascita: 1266 (Wikidata), 1280 (Norman Sicily Project)', 'sulla morte:',
      'sugli anni di attività:', 'Una menzione è in un documento datato prima della nascita', '3 menzioni sono in documenti datati prima', 'Una menzione è in un documento datato dopo la morte', '«traslazione» finisce prima della nascita']) expect(testo).toContain(x)
  })

  it('REQ-UI-11 con molte voci se ne vedono dieci, ma chi è fuori posto si vede sempre', async () => {
    const tante = Array.from({ length: 14 }, (_, i) => fatto('carica', 1240 + i, 1240 + i, { etichetta: `carica ${i}`, tempo: { tempo: t(1240 + i) }, fuori: i === 13 ? 'dopo' : '' }))
    const linea = LINEA({ fatti: tante, incoerenze: [] })
    const { wrapper: w } = await monta(LineaVita, { linea })
    expect(w.findAll('.fatti > li')).toHaveLength(11)
    expect(w.find('.fatti').text()).toContain('carica 13')
    await w.findAll('button').find(b => b.text() === 'Mostra tutte le 14 voci')!.trigger('click')
    expect(w.findAll('.fatti > li')).toHaveLength(14)
  })

  it('REQ-UI-11 senza nessuna data lo dice', async () => {
    const linea = LINEA({ fatti: [], incoerenze: [], vita: { nascita: null, morte: null }, menzioni: { serie: [], senza_data: 1, di_un_defunto: 0 } })
    const { wrapper: w } = await monta(LineaVita, { linea })
    expect(w.text()).toContain('Nessuna data: né nei documenti')
    expect(w.text()).toContain('Una menzione è in un documento senza data.')
    expect(w.find('.disegno').exists()).toBe(false)
  })

  it('REQ-UI-11 REQ-UI-25 sta nella panoramica di una persona; se il server non la dà restano le menzioni per anno', async () => {
    const profilo: api.ProfiloScheda = { scheda: d.manfredi.id, ricondotte: [], menzioni: { totale: 1, dal_testo: 1, inferite: 0, per_provenienza: {} }, forme: [], fonti: [],
      anni: { serie: [{ anno: 1258, menzioni: 1 }], da: 1258, a: 1258, senza_data: 0 }, persone: [], luoghi: [], gruppi: [], relazioni: [], relazioni_totale: 0 }
    const base = { [`entita/${d.manfredi.id}/`]: d.manfredi, [`entita/${d.manfredi.id}/profilo/`]: profilo }
    const titoli = async () => (await monta(SchedaView, { id: String(d.manfredi.id) }, `/schede/${d.manfredi.id}`)).wrapper.findAll('h2').map(h => h.text())
    simulaApi({ get }, { ...base, [`entita/${d.manfredi.id}/linea/`]: LINEA() })
    expect(await titoli()).toContain('Linea del tempo')
    expect(get.mock.calls.filter(c => c[0] === `entita/${d.manfredi.id}/linea/`)).toHaveLength(1)
    simulaApi({ get }, base)
    const senza = await titoli()
    expect(senza).toContain('Negli anni')
    expect(senza).not.toContain('Linea del tempo')
  })
})
