// Test delle sette viste con API simulata. I nomi dei test riportano i requisiti verificati.
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import EsploraView from '../src/views/EsploraView.vue'
import FontiView from '../src/views/FontiView.vue'
import LettoreView from '../src/views/LettoreView.vue'
import RevisioneView from '../src/views/RevisioneView.vue'
import SchedaView from '../src/views/SchedaView.vue'
import SchedeView from '../src/views/SchedeView.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

beforeEach(() => { get.mockReset(); post.mockReset() })

describe('Fonti e corpus', () => {
  it('REQ-UI-01 elenca fonti, versioni ed esito; REQ-QUA-03 mostra gli indicatori', async () => {
    simulaApi(api as never, { 'corpora/': d.page(d.corpora), 'fonti/': d.page(d.fonti), 'versioni/': d.page(d.versioni) })
    const { wrapper } = await monta(FontiView)
    expect(wrapper.text()).toContain('Mezzogiorno')
    expect(wrapper.text()).toContain('Pseudo-Iamsilla, Historia')
    expect(wrapper.text()).toContain('non importata')
    expect(wrapper.find('.tag.riserva').text()).toBe('accettato con riserva')
    await wrapper.find('button').trigger('click')
    const righe = wrapper.findAll('section tbody tr')
    expect(righe).toHaveLength(3)
    expect(righe[0].text()).toContain('0.504')
    expect(righe[1].text()).toContain('0')
    expect(righe[2].text()).toContain('–')
    expect(wrapper.text()).toContain('solo per la pubblicazione')
    expect(wrapper.text()).toContain('Pubblicabile: no')
  })

  it('mostra l\'errore se l\'API non risponde', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(FontiView)
    expect(wrapper.find('.error').text()).toContain('404')
  })
})

describe('Lettore del testo', () => {
  it('REQ-UI-02 REQ-ANA-08 evidenzia le menzioni e ne mostra la provenienza', async () => {
    simulaApi(api as never, { 'versioni/7/testo/': d.testo, 'versioni/7/indice/': d.indice })
    const { wrapper } = await monta(LettoreView, { version: '7' }, '/lettore/7')
    expect(wrapper.text()).toContain('Documenti 1–1 di 2')
    expect(wrapper.text()).not.toContain('pagina 1 di')
    const persone = wrapper.findAll('article span.m-person')
    expect(persone.map(s => s.text())).toEqual(['Manfredus', 'princeps'])     // la menzione annidata è assorbita
    expect(persone[1].classes()).toContain('m-inferred')
    expect(wrapper.find('article span.m-place').text()).toBe('Luceriam')
    expect(wrapper.find('aside').text()).toContain('Nessuna menzione selezionata')
    await persone[1].trigger('click')
    expect(wrapper.find('aside').text()).toContain('prov-inference')
    expect(wrapper.find('aside').text()).toContain('medium')
  })

  it('REQ-UI-02 pagine di documenti e ricerca nell\'indice per segnatura, titolo o anno', async () => {
    const pagina = (n: number) => ({ ...d.testo, pagina: n, pagine: 26, totale_documenti: 1261,
      documents: [{ ...d.testo.documents[0], id: n * 100, date_not_before: '1270-04-15', date_not_after: '1270-04-15' }] })
    simulaApi(api as never, { 'versioni/3/testo/': (p: Record<string, string>) => pagina(Number(p.pagina || 1)), 'versioni/3/indice/': d.indice })
    const { wrapper, router } = await monta(LettoreView, { version: '3' }, '/lettore/3')
    expect(wrapper.text()).toMatch(/Documenti 1–1 di 1261\s+· pagina 1 di 26/)
    expect(wrapper.find('article').text()).toContain('1270-04-15')
    const [prec, succ] = wrapper.findAll('.naviga button')
    expect(prec.attributes('disabled')).toBeDefined()
    await succ.trigger('click'); await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ pagina: '2' })
    expect(get).toHaveBeenLastCalledWith('versioni/3/testo/', { pagina: '2' })
    expect(wrapper.text()).toMatch(/Documenti 51–51 di 1261\s+· pagina 2 di 26/)
    const cerca = wrapper.find('.naviga input[type=search]')
    await cerca.setValue('1266')
    expect(wrapper.findAll('.risultati li').map(li => li.text().replace(/\s+/g, ' '))).toEqual(['ra04-20-p3-1Notitia 1266-04-25'])
    await cerca.setValue('littere')
    expect(wrapper.find('.risultati').text()).toContain('1270-08-31')
    await cerca.setValue('mandatum')
    await wrapper.find('.risultati a').trigger('click'); await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ documento: '1' })
    expect(get).toHaveBeenLastCalledWith('versioni/3/testo/', { documento: '1' })
    await cerca.setValue('nessuno')
    expect(wrapper.text()).toContain('Nessun documento trovato')
  })

  it('REQ-UI-02 REQ-ANA-08 apre il documento citato e lo mette in evidenza', async () => {
    simulaApi(api as never, { 'versioni/7/testo/': d.testo, 'versioni/7/indice/': d.indice })
    const { wrapper } = await monta(LettoreView, { version: '7' }, '/lettore/7?documento=1')
    expect(get).toHaveBeenCalledWith('versioni/7/testo/', { documento: '1' })
    expect(wrapper.find('article#doc-1').classes()).toContain('cercato')
  })

  it('ricarica quando cambia la versione; senza indice resta la navigazione', async () => {
    simulaApi(api as never, { 'versioni/7/testo/': d.testo,
      'versioni/8/testo/': { version: 8, documents: [], totale_documenti: 0, pagina: 1, pagine: 1 } })
    const { wrapper } = await monta(LettoreView, { version: '7' }, '/lettore/7')
    expect(wrapper.find('.naviga input').exists()).toBe(false)
    await wrapper.setProps({ version: '8' })
    await flushPromises()
    expect(wrapper.text()).toContain('di 0')
  })

  it('segnala l\'errore', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(LettoreView, { version: '1' }, '/lettore/1')
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})

describe('Schede', () => {
  it('REQ-UI-03 cerca le entità e ne mostra lo stato', async () => {
    simulaApi(api as never, { 'entita/': (p: { q?: string }) => d.page(p.q ? [d.manfredi] : [d.manfredi, d.rinaldo]) })
    const { wrapper } = await monta(SchedeView)
    expect(wrapper.text()).toContain('2 risultati')
    expect(wrapper.text()).toContain('ricondotta')
    expect(wrapper.text()).toContain('esclusa dalle reti')
    expect(wrapper.text()).toContain('non rivista')
    await wrapper.find('input').setValue('Manfr')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('entita/', { q: 'Manfr', kind: 'person' })
    expect(wrapper.text()).toContain('1 risultati')
  })

  it('REQ-UI-03 pagina successiva', async () => {
    simulaApi(api as never, { 'entita/': d.page([d.manfredi], '/api/entita/?page=2') })
    globalThis.fetch = vi.fn().mockResolvedValue({ json: async () => d.page([d.rinaldo]) }) as never
    const { wrapper } = await monta(SchedeView)
    const [, successivi] = wrapper.findAll('button.secondary')
    await successivi.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Rinaldo di Ostia')
  })

  it('REQ-UI-03 REQ-ANA-06 la scheda mostra identificatori e menzioni', async () => {
    const occ = { surface: 'Manfredus', provenance: 'prov-editorial', cert: 'high', fonte: 'Historia', versione: 7, documento: 1, testo: 'Manfredus venit' }
    simulaApi(api as never, { 'entita/12/': d.rinaldo, 'entita/12/menzioni/': d.page([occ]) })
    const { wrapper } = await monta(SchedaView, { id: '12' })
    expect(wrapper.find('h1').text()).toBe('Rinaldo di Ostia')
    expect(wrapper.text()).toContain('ricondotta a')
    expect(wrapper.text()).toContain('ignorato dopo la validazione')
    expect(wrapper.text()).toContain('Menzioni nelle fonti (1)')
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/menzioni/': d.page([]) })
    await wrapper.setProps({ id: '11' })
    await flushPromises()
    expect(wrapper.find('a[href^="https://www.wikidata"]').exists()).toBe(true)
  })

  it('REQ-ANA-06 collegamento alla rete ego e alla cronologia della persona', async () => {
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/menzioni/': d.page([]), 'entita/12/': d.rinaldo, 'entita/12/menzioni/': d.page([]) })
    const { wrapper } = await monta(SchedaView, { id: '11' })
    expect(wrapper.find('a.ego').attributes('href')).toBe('/esplora?persona=11')
    const esclusa = await monta(SchedaView, { id: '12' })
    expect(esclusa.wrapper.find('a.ego').exists()).toBe(false)            // ricondotta ed esclusa dalle reti
  })

  it('scheda inesistente', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(SchedaView, { id: '1' })
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})

describe('Esplora', () => {
  const chiamate = () => get.mock.calls.filter(([p]) => p === 'esplora/').map(([, params]) => params)
  const attendi = async () => { await new Promise(r => setTimeout(r, 300)); await flushPromises() }
  function risposte(extra: Record<string, unknown> = {}) {
    return {
      'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni),
      'esplora/': () => d.esplorazione(), 'reti/2/': d.rete, ...extra,
    }
  }

  it('REQ-UI-05 REQ-ANA-09 REQ-ANA-11 parte da tutto il portale: grafo, statistiche, misure, linea del tempo e mappa', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(chiamate()).toEqual([{}])
    expect(wrapper.find('.sintesi').text()).toContain('tutto il portale · co-presenza nella stessa frase · persone')
    expect(wrapper.text()).toContain('3 nodi, 2 archi')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('run').sha256).toBe('e'.repeat(64))
    expect(wrapper.findComponent({ name: 'TimeLine' }).props('series')).toHaveLength(3)
    expect(wrapper.findComponent({ name: 'PlacesMap' }).props('places')[0].label).toBe('Lucera')
    expect(wrapper.text()).toContain('4 documenti datati tra 1250 e 1270; 1 senza data')
    expect(wrapper.findAll('.pannello fieldset').at(0)!.findAll('label')).toHaveLength(2)
    expect(wrapper.text()).toContain('Robustezza e modello nullo si calcolano sulle reti salvate')
  })

  it('REQ-UI-05 le misure per nodo restano chiuse finché non si aprono; poi si ordinano per colonna', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    const misure = wrapper.find('details.misure')
    expect(misure.attributes('open')).toBeUndefined()
    expect(misure.find('table').exists()).toBe(false)                                  // nemmeno disegnata
    expect(misure.find('summary').text()).toContain('3 nodi · apri la tabella')
    ;(misure.element as HTMLDetailsElement).open = true
    await misure.trigger('toggle')
    const righe = () => misure.findAll('tbody tr').map(r => r.find('td').text())
    expect(righe()).toHaveLength(3)
    expect(misure.find('summary').text()).toContain('chiudi')
    const prima = righe()
    await misure.findAll('th.sortable').find(t => t.text() === 'grado')!.trigger('click')
    expect(misure.findAll('th.sortable').find(t => t.text().startsWith('forza'))!.text()).not.toContain('▾')
    expect(misure.findAll('th.sortable').find(t => t.text().startsWith('grado'))!.text()).toContain('▾')
    expect(righe().slice().sort()).toEqual(prima.slice().sort())
    ;(misure.element as HTMLDetailsElement).open = false
    await misure.trigger('toggle')
    expect(misure.find('table').exists()).toBe(false)
  })

  it('REQ-ANA-09 ambito per portale e tipo di fonte: le edizioni si restringono e l\'indirizzo cambia', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora')
    const [portale, tipo] = wrapper.findAll('.pannello select')
    await portale.setValue('Textor')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor' })
    expect(router.currentRoute.value.query).toEqual({ portale: 'Textor' })
    const edizioni = wrapper.findAll('.pannello fieldset').at(0)!.findAll('input')
    expect(edizioni).toHaveLength(1)
    await edizioni[0].setValue(true)
    await tipo.setValue('narrativa')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ fonti: '1', portale: 'Textor', tipo_fonte: 'narrativa' })
    expect(wrapper.find('.sintesi').text()).toContain('Pseudo-Iamsilla, Historia · portale Textor · fonti narrativa')
    await tipo.setValue('documentaria')               // l'edizione scelta non è documentaria: esce dall'ambito
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', tipo_fonte: 'documentaria' })
    expect(wrapper.text()).toContain('Nessuna edizione con questi criteri')
  })

  it('REQ-ANA-10 REQ-ANA-05 periodo dagli anni dell\'ambito, dalla linea del tempo, con gli esclusi dichiarati', async () => {
    simulaApi(api as never, risposte({ 'esplora/': (p: Record<string, string>) => d.esplorazione(p.dal
      ? { esclusi: { documenti_non_datati: 1, documenti_fuori_periodo: 2, periodo: true } } : {}) }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    const [dal, al] = wrapper.findAll('.pannello input[type=number]')
    expect(dal.attributes('min')).toBe('1250')
    expect(al.attributes('placeholder')).toBe('1270')
    await dal.setValue('1260'); await dal.trigger('change')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ dal: '1260' })
    expect(wrapper.text()).toContain('esclusi 1 documenti senza data e 2 fuori periodo')
    wrapper.findComponent({ name: 'TimeLine' }).vm.$emit('period', 1266, 1270)
    await attendi()
    expect(chiamate().at(-1)).toEqual({ dal: '1266', al: '1270' })
    expect(wrapper.find('.sintesi').text()).toContain('1266–1270')
    await wrapper.findAll('.pannello button').find(b => b.text() === 'tutto')!.trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({})
  })

  it('REQ-ANA-10 periodo non applicabile senza documenti datati', async () => {
    const senzaDate = d.esplorazione()
    senzaDate.disponibili = { ...senzaDate.disponibili, anni: null, linea_del_tempo: [] }
    simulaApi(api as never, risposte({ 'esplora/': () => senzaDate }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(wrapper.text()).toContain('Nessun documento datato nell\'ambito: il periodo non si può applicare')
  })

  it('REQ-ANA-10 REQ-ANA-06 persone cercate per nome, rete ego di una o più persone, anche dal nodo scelto nel grafo', async () => {
    const nomi: Record<string, string> = { '11': 'Manfredi di Svevia', '12': 'Galvano Lancia' }
    const tutte = [{ id: 11, label: 'Manfredi di Svevia', menzioni: 40 }, { id: 12, label: 'Galvano Lancia', menzioni: 27 }]
    simulaApi(api as never, risposte({
      'esplora/': (p: Record<string, string>) => d.esplorazione(p.persona ? {
        persone: p.persona.split(',').map(id => ({ id: Number(id), label: nomi[id], nella_rete: id === '11' })),
        persona_nel_tempo: [{ anno: 1266, menzioni: 3 }] } : {}),
      'esplora/persone/': (p: Record<string, string>) => tutte.filter(x => x.label.toLowerCase().includes(p.q.toLowerCase())),
    }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?portale=Textor')
    const cerca = () => wrapper.find('input[aria-label="Cerca una persona"]')
    expect(wrapper.find('select[aria-label=Persona]').exists()).toBe(false)          // niente elenco
    expect(wrapper.text()).toContain('Le persone nell\'ambito sono 2')
    await cerca().setValue('g')
    await attendi()
    expect(wrapper.find('.trovate').exists()).toBe(false)                            // almeno due lettere
    await cerca().setValue('galv')
    await attendi()
    expect(get).toHaveBeenCalledWith('esplora/persone/', { portale: 'Textor', q: 'galv' })
    expect(wrapper.findAll('.trovate li').map(l => l.text())).toEqual(['Galvano Lancia (27)'])
    await wrapper.find('.trovate button').trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '12' })
    expect((cerca().element as HTMLInputElement).value).toBe('')
    // un'altra persona, con Invio sul primo risultato
    await cerca().setValue('svevia')
    await attendi()
    await cerca().trigger('keydown', { key: 'Enter' })
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '11,12' })
    expect(wrapper.findAll('.scelte li').map(l => l.find('span').text())).toEqual(['Galvano Lancia', 'Manfredi di Svevia'])
    expect(wrapper.find('.sintesi').text()).toContain('rete ego di Galvano Lancia, Manfredi di Svevia (1 passo)')
    expect(wrapper.text()).toContain('Galvano Lancia non ha legami con questi filtri')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('focus')).toEqual([12, 11])
    expect(wrapper.findComponent({ name: 'TimeLine' }).props('quante')).toBe(2)
    await cerca().setValue('lancia')                                                 // chi è già scelto non si ripropone
    await attendi()
    expect(wrapper.text()).toContain('Nessuna persona con questo nome')
    await cerca().trigger('keydown', { key: 'Enter' })                                // Invio senza risultati: nulla
    await cerca().setValue('')
    await wrapper.findAll('.pannello select').find(s => s.html().includes('2 passi'))!.setValue(2)
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '11,12', raggio: '2' })
    await wrapper.find('button[aria-label="Togli Galvano Lancia"]').trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '11', raggio: '2' })
    // dal nodo scelto nel grafo
    wrapper.findComponent({ name: 'GraphCanvas' }).vm.$emit('select', '12')
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === 'Aggiungi alla rete ego')!.trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '11,12', raggio: '2' })
    await wrapper.find('button[aria-label="Togli Manfredi di Svevia"]').trigger('click')
    await wrapper.find('button[aria-label="Togli Galvano Lancia"]').trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor' })
    wrapper.findComponent({ name: 'GraphCanvas' }).vm.$emit('select', '11')
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === 'Rete ego')!.trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '11', raggio: '2' })      // il raggio scelto resta
  })

  it('REQ-ANA-10 la persona dall\'indirizzo prende il nome dalla risposta; ricerca che fallisce', async () => {
    simulaApi(api as never, risposte({
      'esplora/': () => d.esplorazione({ persone: [{ id: 11, label: 'Manfredi di Svevia', nella_rete: true }] }),
      'esplora/persone/': () => { throw new Error('rete assente') },
    }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?persona=11')
    expect(wrapper.find('.scelte').text()).toContain('Manfredi di Svevia')
    await wrapper.find('input[aria-label="Cerca una persona"]').setValue('galv')
    await attendi()
    expect(wrapper.text()).toContain('Nessuna persona con questo nome')
  })

  it('REQ-ANA-10 REQ-RET-03 REQ-RET-09 avviso sulle menzioni inferite e unità di co-presenza', async () => {
    const tutte = d.esplorazione({ nodes: [], edges: [], measures: {}, stats: { nodi: 0, archi: 0 } })
    tutte.disponibili = { ...tutte.disponibili, menzioni: { totali: 38, inferite: 38 } }
    simulaApi(api as never, risposte({ 'esplora/': () => tutte }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    // la rete senza inferenze è vuota: si includono da sé e lo si dice
    await attendi()
    expect(chiamate().at(-1)).toEqual({ inferenze: '1' })
    expect(wrapper.find('.avviso.automatico').text()).toContain('100% delle menzioni sono inferenze dichiarate dalla fonte')
    await wrapper.find('.avviso.automatico a').trigger('click')       // escluse di proposito: la scelta resta
    await attendi()
    expect(chiamate().at(-1)).toEqual({})
    expect(wrapper.find('.avviso.forte').text()).toContain('38 delle 38 menzioni nell\'ambito sono inferenze')
    expect(wrapper.text()).toContain('Nessun legame con questi filtri')
    await wrapper.find('.avviso.forte a').trigger('click')
    const unita = wrapper.findAll('.pannello select').find(s => s.html().includes('value="document"'))!
    await unita.setValue('document')
    await wrapper.findAll('.pannello input[type=checkbox]').find(c => c.attributes('value') === 'place')!.setValue(true)
    await attendi()
    expect(chiamate().at(-1)).toEqual({ inferenze: '1', unita: 'document', tipi: 'person,place' })
  })

  it('REQ-RET-09 inferenze incluse da sé: cambiando ambito si torna alla scelta predefinita', async () => {
    const vuota = d.esplorazione({ nodes: [], edges: [], measures: {}, stats: { nodi: 0, archi: 0 } })
    vuota.disponibili = { ...vuota.disponibili, menzioni: { totali: 38, inferite: 38 } }
    simulaApi(api as never, risposte({ 'esplora/': (p: Record<string, string>) => p.portale ? d.esplorazione() : p.inferenze ? d.esplorazione() : vuota }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ inferenze: '1' })
    await wrapper.find('.pannello select').setValue('Textor')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor' })
    expect(wrapper.find('.avviso.automatico').exists()).toBe(false)
  })

  it('REQ-ANA-13 REQ-ANA-14 filtri della vista e riquadro «In evidenza» calcolato nel browser', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
    const ev = wrapper.find('.evidenza')
    expect(ev.text()).toContain('nodi · legami3 · 2')
    expect(ev.text()).toContain('Primi per forza')
    // spiegazioni in parole, con i termini che mostrano valore e definizione
    expect(ev.findAll('.spiegazione h3').map(h => h.text())).toEqual(['Coesione', 'Chi sta al centro', 'Chi fa da ponte', 'Gruppi e cerchie'])
    const termine = ev.find('.spiegazione .termine')
    const descr = ev.find(`#${termine.attributes('aria-describedby')}`)
    expect(descr.attributes('role')).toBe('tooltip')
    expect(descr.text()).toMatch(/^densità \d/)
    expect(termine.attributes('tabindex')).toBe('0')
    expect(ev.findAll('.card').find(c => c.text().startsWith('Primi per forza'))!.findAll('li').map(l => l.text()))
      .toEqual(['Manfredi di Svevia 4', 'Galvano Lancia 3', 'Lucera 1'])
    expect(ev.text()).toMatch(/Manfredi di Svevia\s*–\s*Galvano Lancia\s*3/)
    expect(ev.text()).toContain('2 nodi, attorno a Manfredi di Svevia')
    await ev.findAll('a').find(a => a.text() === 'Galvano Lancia')!.trigger('click')
    expect(grafo().props('selected')).toBe('12')
    // peso minimo: si disegna meno, statistiche e misure restano della rete intera
    await wrapper.find('input[aria-label="Peso minimo dei legami disegnati"]').setValue('2')
    expect(grafo().props('run').nodes.map((n: unknown[]) => n[0])).toEqual([11, 12])
    expect(wrapper.text()).toContain('Si disegnano 2 nodi su 3')
    expect(wrapper.text()).toContain('3 nodi, 2 archi')
    expect(wrapper.find('.evidenza').text()).toContain('Le misure per nodo sono quelle della rete intera')
    await wrapper.find('input[aria-label="Peso minimo dei legami disegnati"]').setValue('9')
    expect(wrapper.text()).toContain('Nessun legame con il peso minimo scelto')
    expect(wrapper.find('.evidenza').exists()).toBe(false)
    await wrapper.findAll('a').find(a => a.text() === 'Disegna tutto')!.trigger('click')
    expect(grafo().props('run').nodes).toHaveLength(3)
    await wrapper.find('.vista-check input').setValue(true)
    await wrapper.find('select[aria-label="Nodi disegnati"]').setValue('100')
    expect(grafo().props('run').nodes).toHaveLength(3)
  })

  it('REQ-ANA-13 rete molto grande: si parte dai nodi più forti', async () => {
    const n = 1600
    const nodes = Array.from({ length: n }, (_, i) => [i, `N${i}`, 1, 'person', 0] as [number, string, number, string, number])
    const edges = nodes.slice(1).map(([i]) => [0, i, 1] as [number, number, number])
    const measures = Object.fromEntries(nodes.map(([i]) => [String(i), { forza: i === 0 ? n : 1, grado: i === 0 ? n - 1 : 1, comunita: 0 }]))
    simulaApi(api as never, risposte({ 'esplora/': () => d.esplorazione({ nodes, edges, measures, stats: { nodi: n, archi: n - 1 } }) }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('run').nodes).toHaveLength(1000)
    expect(wrapper.text()).toContain('la rete è grande')
    expect(wrapper.find('.evidenza').text()).toContain('centralizzazione del grado1')
    expect(wrapper.find('.evidenza').text()).toContain('accentrata')
    await wrapper.findAll('a').find(a => a.text() === 'Disegna tutto')!.trigger('click')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('run').nodes).toHaveLength(n)
  })

  it('REQ-ANA-11 la combinazione nell\'indirizzo si riapre così com\'è', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora?portale=Textor&dal=1250&persona=11&inferenze=1')
    expect(chiamate()).toEqual([{ portale: 'Textor', dal: '1250', persona: '11', inferenze: '1' }])
    expect((wrapper.find('.pannello select').element as HTMLSelectElement).value).toBe('Textor')
  })

  it('REQ-UI-05 REQ-RET-06 REQ-ESP-01 apre una rete salvata con filtri, verifiche ed esportazione', async () => {
    const salvata = { ...d.rete, params: { ...d.rete.params, filtri: { dal: 1250, ambito: { portale: 'Textor' } } } }
    simulaApi(api as never, risposte({ 'reti/2/': salvata }))
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?rete=2')
    expect(get).toHaveBeenCalledWith('reti/2/')
    expect(chiamate()).toEqual([{ dal: '1250', portale: 'Textor', tipi: 'person,place', unita: 'paragraph' }])
    expect(router.currentRoute.value.query).toEqual({ dal: '1250', portale: 'Textor', tipi: 'person,place', unita: 'paragraph', rete: '2' })
    expect(wrapper.text()).toContain('Rete salvata «Persone, per paragrafo»')
    expect(wrapper.text()).toContain('dà un risultato diverso')        // impronta del calcolo attuale diversa da quella salvata
    expect(wrapper.findAll('.export').map(a => a.attributes('href')))
      .toEqual(['graphml', 'gexf', 'csv-nodi', 'csv-archi'].map(f => `/api/reti/2/esporta/?formato=${f}`))
    expect(wrapper.findComponent({ name: 'NetworkChecks' }).exists()).toBe(true)
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('run').sha256).toBe('f'.repeat(64))
    await wrapper.findAll('.pannello input[type=number]')[1].setValue('1260')
    await wrapper.findAll('.pannello input[type=number]')[1].trigger('change')
    await attendi()
    expect(router.currentRoute.value.query.rete).toBeUndefined()      // cambiato un filtro: esplorazione libera
    expect(wrapper.findComponent({ name: 'NetworkChecks' }).exists()).toBe(false)
  })

  it('REQ-RET-06 le reti salvate prima di Esplora si riaprono dalle loro versioni', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    await wrapper.find('select[aria-label="Rete salvata"]').setValue('2')
    await flushPromises()
    expect(chiamate().at(-1)).toEqual({ fonti: '1', tipi: 'person,place', unita: 'paragraph' })
    await wrapper.find('select[aria-label="Rete salvata"]').setValue('')
    await flushPromises()
    expect(wrapper.text()).not.toContain('Rete salvata «')
  })

  it('REQ-UI-04 REQ-RET-06 salva la combinazione come rete riproducibile', async () => {
    simulaApi(api as never, risposte({ 'reti/9/': { ...d.rete, id: 9, spec_name: 'Manfredi' } }))
    post.mockResolvedValueOnce({ task: 't', run: 9 })
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?portale=Textor')
    const salva = wrapper.findAll('button').find(b => b.text() === 'Salva questa combinazione')!
    expect(salva.attributes('disabled')).toBeDefined()
    await wrapper.find('.pannello input[placeholder^="es."]').setValue('Manfredi')
    await salva.trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('esplora/salva/', { portale: 'Textor', nome: 'Manfredi' })
    expect(router.currentRoute.value.query.rete).toBe('9')
    expect(wrapper.text()).toContain('Rete salvata «Manfredi»')
  })

  it('REQ-UI-04 salvataggio accodato ed errore', async () => {
    simulaApi(api as never, risposte())
    post.mockResolvedValueOnce({ task: 'abc' }).mockRejectedValueOnce(new Error('Credenziali assenti'))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    await wrapper.find('.pannello input[placeholder^="es."]').setValue('X')
    const salva = () => wrapper.findAll('button').find(b => b.text() === 'Salva questa combinazione')!
    await salva().trigger('click'); await flushPromises()
    expect(wrapper.text()).toContain('lavoro abc')
    await salva().trigger('click'); await flushPromises()
    expect(wrapper.find('.error').text()).toBe('Credenziali assenti')
  })

  it('REQ-ESP-05 combinazione non precalcolata nella versione dimostrativa', async () => {
    simulaApi(api as never, risposte({ 'esplora/': () => { throw new api.NotPrecomputed('x') } }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(wrapper.text()).toContain('Combinazione non precalcolata nella versione dimostrativa')
    expect(wrapper.text()).toContain('nessuna per quest\'ambito')
  })

  it('errore dell\'API', async () => {
    simulaApi(api as never, { 'esplora/ambito/': d.ambito, 'reti/': d.page([]), 'versioni/': d.page([]) })
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(wrapper.find('.error').text()).toContain('404 – esplora/')
  })
})

describe('Coda di revisione', () => {
  beforeEach(() => { sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false } })
  afterEach(() => azzeraSessione())
  it('REQ-UI-06 REQ-VAL-D4 decide con motivazione obbligatoria', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
    post.mockResolvedValue({ ...d.anomalie[0], decision: 'rifiutare', decision_status: 'rivista' })
    const { wrapper } = await monta(RevisioneView)
    expect(get).toHaveBeenCalledWith('anomalie/', expect.objectContaining({ decision_status: 'automatica, non rivista', attiva: 'true' }))
    expect(wrapper.text()).toContain('1 anomalie')
    await wrapper.findAll('button').find(b => b.text() === 'Decidi')!.trigger('click')
    expect(wrapper.find('input[required]').exists()).toBe(true)
    await wrapper.findAll('select').at(-1)!.setValue('rifiutare')
    await wrapper.find('input[required]').setValue('Marcatura errata')
    await wrapper.findAll('form').at(-1)!.trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('anomalie/1/decide/', { decision: 'rifiutare', reason: 'Marcatura errata' })
    expect(wrapper.text()).toContain('rivista')
    expect(wrapper.find('input[required]').exists()).toBe(false)
  })

  it('REQ-VAL-D6 filtra la coda e annulla una decisione', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie, '/api/anomalie/?page=2'), 'controlli/': d.page(d.controlli) })
    globalThis.fetch = vi.fn().mockResolvedValue({ json: async () => d.page([]) }) as never
    const { wrapper } = await monta(RevisioneView)
    await wrapper.findAll('select')[0].setValue('alta')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', expect.objectContaining({ severity: 'alta' }))
    await wrapper.findAll('button').find(b => b.text() === 'Decidi')!.trigger('click')
    await wrapper.findAll('button').find(b => b.text() === 'Annulla')!.trigger('click')
    expect(wrapper.find('input[required]').exists()).toBe(false)
    await wrapper.findAll('button').find(b => b.text() === 'Successive')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('0 anomalie')
  })

  it('mostra l\'errore della decisione', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
    post.mockRejectedValue(new Error('la motivazione è obbligatoria'))
    const { wrapper } = await monta(RevisioneView)
    await wrapper.findAll('button').find(b => b.text() === 'Decidi')!.trigger('click')
    await wrapper.find('input[required]').setValue(' ')
    await wrapper.findAll('form').at(-1)!.trigger('submit')
    await flushPromises()
    expect(wrapper.find('.error').text()).toContain('obbligatoria')
  })

  it('errore di caricamento', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(RevisioneView)
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})

describe('Amministrazione', () => {
  it('REQ-UI-07 REQ-NF-01 REQ-NF-02 mostra attribuzione e moduli con riferimenti', async () => {
    simulaApi(api as never, { 'progetto/': d.progetto })
    const { wrapper } = await monta(AmministrazioneView)
    expect(wrapper.text()).toContain('Alessandro De Troia')
    expect(wrapper.text()).toContain('0009-0004-0661-6516')
    expect(wrapper.text()).toContain('Bradley e Short 2005')
    expect(wrapper.find('a[href="/admin/"]').exists()).toBe(true)
  })

  it('errore', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(AmministrazioneView)
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})
