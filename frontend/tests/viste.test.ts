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
import { dimenticaSchede } from '../src/schede'
import { aggiungiFonte, monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>


/** Le righe delle anomalie sono compatte: il dettaglio con le scelte si apre con un clic sul messaggio (REQ-UI-35). */
async function apriTutte(w: { findAll: (s: string) => { trigger: (e: string) => Promise<void> }[] }) {
  for (const b of w.findAll('li.anomalia .messaggio')) await b.trigger('click')
}

beforeEach(() => { get.mockReset(); post.mockReset(); dimenticaSchede(); azzeraSessione() })

describe('Fonti e corpus', () => {
  it('REQ-UI-01 REQ-UI-27 elenca le fonti con versione, esito e revisione; REQ-QUA-03 mostra gli indicatori', async () => {
    simulaApi(api as never, { 'fonti/panoramica/': d.panoramica, 'versioni/7/': d.versioni[0] })
    const { wrapper } = await monta(FontiView)
    expect(wrapper.text()).toContain('4 fonti, 1 gruppo')
    expect(wrapper.text()).toContain('Pseudo-Iamsilla, Historia')
    expect(wrapper.text()).toContain('Non ancora importata.')
    const iamsilla = wrapper.findAll('li.fonte').find(l => l.text().includes('Pseudo-Iamsilla'))!
    expect(iamsilla.classes()).toContain('da-rivedere')
    expect(iamsilla.find('.tag.riserva').text()).toBe('accettato con riserva')
    expect(iamsilla.text()).toContain('Textor · narrativa · 1210–1258 · F. Delle Donne · CC BY-NC-SA')
    expect(iamsilla.text()).toContain('fissata')
    expect(iamsilla.text()).toContain('2 versioni')
    expect(iamsilla.find('.contenuto').text()).toContain('1.520')
    expect(iamsilla.find('.barra').attributes('aria-label')).toBe('4 anomalie riviste su 10')
    expect(iamsilla.find('.gravita').text()).toMatch(/1.*2.*3.*1/)
    expect(iamsilla.find('a.esterno').attributes('href')).toBe('https://example.org/iamsilla')
    await iamsilla.find('button[aria-label^="Indicatori di qualità"]').trigger('click')
    await flushPromises()
    const righe = wrapper.findAll('.qualita tbody tr')
    expect(righe).toHaveLength(3)
    expect(righe[0].text()).toContain('0.504')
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
  it('REQ-UI-02 REQ-CON-03 REQ-ANA-08 evidenzia le menzioni e ne mostra la provenienza', async () => {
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
    expect(wrapper.find('aside').text()).toMatch(/Provenienza: inferenza\s*Certezza: media\s*Responsabile: Procedura di conversione/)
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

  it('REQ-VAL-32 sotto il titolo, lo stesso atto nelle altre edizioni; le proposte rimandano alla casella', async () => {
    const testo = structuredClone(d.testo) as api.TextPage
    testo.documents[0].concordanze = [
      { id: 3, relazione: 'regesto', relazione_etichetta: "regesto dell'atto", stato: 'accettata', origine: 'tavola',
        tavola: 'Concordanza RI–CD (1950)', documento: 41, versione: 9, titolo: 'RI V,1 n. 4790', fonte: 'Regesta Imperii' },
      { id: 4, relazione: 'copia', relazione_etichetta: 'copia o inserto', stato: 'proposta', origine: 'proposta',
        tavola: 'rfm.concordanze 0.1', documento: 52, versione: 10, titolo: 'n. 12', fonte: 'Codice diplomatico' }]
    simulaApi(api as never, { 'versioni/7/testo/': testo, 'versioni/7/indice/': d.indice })
    const { wrapper } = await monta(LettoreView, { version: '7' }, '/lettore/7')
    const righe = wrapper.findAll('article .gemelli li')
    expect(righe[0].text()).toBe("regesto dell'atto: RI V,1 n. 4790 · Regesta Imperii · Concordanza RI–CD (1950)")
    expect(righe[0].find('a').attributes('href')).toBe('/lettore/9?documento=41')
    expect(righe[1].find('.da-decidere').attributes('href')).toBe('/amministrazione?scheda=proposte&tipi=concordanza')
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
  const conFonti = (e: typeof d.manfredi, extra = {}) => ({ ...e, mention_count: 40, fonti: [{ id: 1, titolo: 'Pseudo-Iamsilla, Historia', n: 30 }, { id: 2, titolo: 'Saba', n: 6 }, { id: 3, titolo: 'Registri', n: 4 }], anni: { da: 1258, a: 1266 }, ...extra })
  const faccette = { tipi: { person: 2, place: 1 }, stati: { rivista: 1, 'non-rivista': 2, esclusa: 0, ricondotta: 1 }, identificata: { si: 1, no: 2 }, fonti: [{ id: 1, titolo: 'Pseudo-Iamsilla, Historia', n: 3 }] }

  it('REQ-UI-03 REQ-UI-24 carte con menzioni, fonti, anni e segni; ricerca e filtri nell\'indirizzo', async () => {
    simulaApi(api as never, { 'entita/': (p: { q?: string }) => d.page(p.q ? [conFonti(d.manfredi)] : [conFonti(d.manfredi), d.lucera]), 'entita/faccette/': faccette })
    const { wrapper, router } = await monta(SchedeView, {}, '/schede')
    expect(wrapper.find('[role=status]').text()).toBe('2 schede')
    const carta = wrapper.findAll('li.carta')[0]
    expect(carta.find('a.nome').attributes('href')).toBe('/schede/11')
    expect(carta.text()).toContain('40 menzioni · 1258–1266')
    expect(carta.findAll('.fonte-chip').map(x => x.text())).toEqual(['Pseudo-Iamsilla, Historia', 'Saba'])
    expect(carta.text()).toContain('+1')
    expect(carta.find('.segno.ok').text()).toContain('Wikidata')
    const sigla = carta.find('a.sigla')                                                 // REQ-UI-47: apre l'archivio, non la scheda
    expect([sigla.find('abbr').text(), sigla.attributes('href'), sigla.attributes('target')]).toEqual(['WD', 'https://www.wikidata.org/wiki/Q1', '_blank'])
    expect(carta.text()).toContain('da rivedere')
    expect(carta.find('a[aria-label^="Rete intorno a Manfredi"]').attributes('href')).toBe('/esplora?persona=11')
    expect(wrapper.findAll('li.carta')[1].classes()).toContain('place')
    expect(wrapper.findAll('li.carta')[1].find('a[aria-label^="Rete"]').exists()).toBe(false)
    expect(wrapper.find('.tipi').text()).toContain('Persone 2')
    await wrapper.find('.cerca input').setValue('Manfr')
    await new Promise(r => setTimeout(r, 300)); await flushPromises()
    expect(get).toHaveBeenCalledWith('entita/', { q: 'Manfr', menzioni: 'con', page: undefined })
    expect(router.currentRoute.value.query).toEqual({ q: 'Manfr' })
    expect(wrapper.find('[role=status]').text()).toBe('1 scheda con queste scelte')
    const rivista = wrapper.findAll('.filtri button').find(b => b.text().startsWith('riviste'))!
    await rivista.trigger('click'); await flushPromises()
    expect(get).toHaveBeenCalledWith('entita/faccette/', { q: 'Manfr', stato: 'rivista', menzioni: 'con' })
    expect(rivista.attributes('aria-pressed')).toBe('true')
    await rivista.trigger('click'); await flushPromises()                          // un secondo clic toglie il filtro
    expect(router.currentRoute.value.query).toEqual({ q: 'Manfr' })
    await wrapper.findAll('.tipi button')[2].trigger('click'); await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ q: 'Manfr', tipo: 'place' })
    await wrapper.find('button[aria-label="In ordine alfabetico"]').trigger('click'); await flushPromises()
    expect(get).toHaveBeenCalledWith('entita/faccette/', { q: 'Manfr', kind: 'place', ordine: 'nome', menzioni: 'con' })
    await wrapper.find('.chip.fonte select').setValue('1'); await flushPromises()
    expect(router.currentRoute.value.query.fonte).toBe('1')
    await wrapper.find('.togli').trigger('click')
    await new Promise(r => setTimeout(r, 300)); await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ tipo: 'place', ordine: 'nome' })
  })

  it('REQ-UI-24 varianti ricondotte ed escluse, filtri dall\'indirizzo, nessun risultato', async () => {
    simulaApi(api as never, { 'entita/': (p: { stato?: string }) => d.page(p.stato === 'ricondotta' ? [d.rinaldo] : []), 'entita/faccette/': faccette })
    const { wrapper } = await monta(SchedeView, {}, '/schede?stato=ricondotta&identificata=no')
    expect(get).toHaveBeenCalledWith('entita/', { stato: 'ricondotta', identificata: 'no', menzioni: 'con', page: undefined })
    const carta = wrapper.find('li.carta')
    expect(carta.find('a.segno').attributes('href')).toBe('/schede/13')                 // alla scheda principale
    expect(carta.text()).toContain('esclusa dalle reti')
    expect(carta.text()).not.toContain('da rivedere')
    await wrapper.findAll('.filtri button').find(b => b.text().startsWith('varianti'))!.trigger('click')
    await flushPromises()
    expect(wrapper.find('.vuoto').text()).toContain('Nessuna scheda con queste scelte')
    await wrapper.find('.vuoto button').trigger('click')
    await flushPromises()
    expect(get).toHaveBeenCalledWith('entita/faccette/', { menzioni: 'con' })
  })

  it('REQ-UI-24 REQ-NF-06 elenco e faccette partono insieme; una risposta superata non sovrascrive la nuova', async () => {
    const attese: Record<string, (v: unknown) => void> = {}
    get.mockImplementation((url: string, p: { q?: string } = {}) => new Promise(ok => { attese[`${url}|${p.q ?? ''}`] = ok }))
    const { wrapper } = await monta(SchedeView, {}, '/schede')
    expect(Object.keys(attese).sort()).toEqual(['entita/faccette/|', 'entita/|'])         // nessuna aspetta l'altra
    await wrapper.find('.cerca input').setValue('Manfr')
    await new Promise(r => setTimeout(r, 300)); await flushPromises()
    attese['entita/|Manfr'](d.page([d.manfredi])); attese['entita/faccette/|Manfr']({ tipi: { person: 1 }, stati: {}, identificata: {}, fonti: [] })
    await flushPromises()
    attese['entita/|'](d.page([d.manfredi, d.lucera])); attese['entita/faccette/|']({ tipi: { person: 2, place: 1 }, stati: {}, identificata: {}, fonti: [] })
    await flushPromises()                                                                    // la prima arriva tardi
    expect(wrapper.findAll('li.carta')).toHaveLength(1)
    expect(wrapper.find('.tipi').text()).toContain('Persone 1')
  })

  it('REQ-UI-24 REQ-NF-06 conteggi e totale appena arrivano, senza aspettare l\'elenco; intanto quelli vecchi attenuati', async () => {
    const attese: Record<string, (v: unknown) => void> = {}
    get.mockImplementation((url: string, p: { kind?: string } = {}) => new Promise(ok => { attese[`${url}|${p.kind ?? ''}`] = ok }))
    const { wrapper } = await monta(SchedeView, {}, '/schede')
    expect(wrapper.find('[role=status]').text()).toBe('Conto le schede…')
    expect(wrapper.find('.filtri').attributes('aria-busy')).toBe('true')
    attese['entita/faccette/|']({ tipi: { person: 2, place: 1 }, stati: { rivista: 1 }, identificata: { si: 1, no: 2 }, fonti: [] })
    await flushPromises()                                                                    // l'elenco non è ancora arrivato
    expect(wrapper.find('[role=status]').text()).toBe('3 schede')
    expect(wrapper.find('.tipi').text()).toContain('Persone 2')
    expect(wrapper.find('.filtri').classes()).not.toContain('in-arrivo')
    await wrapper.findAll('.tipi button')[1].trigger('click'); await flushPromises()         // Persone
    expect(wrapper.find('.barra').classes()).toContain('in-arrivo')                          // i numeri di prima, attenuati
    expect(wrapper.find('[role=status]').text()).toBe('Conto le schede…')
    attese['entita/|person'](d.page([d.manfredi])); await flushPromises()                   // ora l'elenco arriva per primo
    expect(wrapper.find('[role=status]').text()).toBe('1 scheda con queste scelte')
    expect(wrapper.find('.barra').classes()).toContain('in-arrivo')
    attese['entita/faccette/|person']({ tipi: { person: 2, place: 1 }, stati: {}, identificata: {}, fonti: [] })
    await flushPromises()
    expect(wrapper.find('.barra').classes()).not.toContain('in-arrivo')
    attese['entita/|'](d.page([d.manfredi, d.lucera])); await flushPromises()                // la risposta vecchia non conta
    expect(wrapper.findAll('li.carta')).toHaveLength(1)
  })

  it('REQ-UI-24 mostra altre e segnala gli errori', async () => {
    simulaApi(api as never, { 'entita/': (p: { page?: number }) => ({ ...d.page(p.page === 2 ? [d.lucera] : [d.manfredi]), count: 2, next: p.page === 2 ? null : 'x' }) })
    const { wrapper } = await monta(SchedeView, {}, '/schede')
    expect(wrapper.find('.altre').text()).toContain('ne restano 1')
    get.mockClear()
    await wrapper.find('.altre button').trigger('click'); await flushPromises()
    expect(get.mock.calls.map(c => c[0])).toEqual(['entita/'])                           // le faccette non cambiano
    expect(wrapper.findAll('li.carta')).toHaveLength(2)
    expect(wrapper.find('.altre').exists()).toBe(false)
    simulaApi(api as never, {})
    await wrapper.find('button[aria-label="In ordine alfabetico"]').trigger('click'); await flushPromises()
    expect(wrapper.find('.error').text()).toContain('404')
  })

  it('REQ-CON-03 la certezza di un identificativo si legge nella scheda quando non è alta', async () => {
    const [chiave, wd] = d.manfredi.external_ids
    const e = { ...d.manfredi, external_ids: [chiave, wd, { scheme: 'geonames', value: 'https://sws.geonames.org/9/', cert: 'medium', ignored: false }] }
    simulaApi(api as never, { 'entita/11/': e, 'entita/11/profilo/': d.profilo, 'entita/11/menzioni/': d.page([]) })
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11?vista=archivi')
    const righe = wrapper.findAll('.identificatori li').map(x => x.text())
    expect(righe).toHaveLength(2)
    expect(righe[0]).not.toContain('certezza')
    expect(righe[1]).toContain('certezza media')
  })

  it('REQ-UI-03 REQ-UI-25 REQ-ANA-06 la scheda come profilo: testata, numeri, panoramica, rete', async () => {
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/profilo/': d.profilo, 'entita/11/menzioni/': d.page([]) })
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11')
    expect(wrapper.find('h1').text()).toBe('Manfredi di Svevia')
    expect(wrapper.find('.sotto').text()).toContain('persona')
    expect(wrapper.find('.sotto').text()).toContain('identificata')
    expect(wrapper.findAll('.forma').map(x => x.text())).toEqual(['Manfredus', 'Maynfredus'])       // il nome preferito non si ripete
    const numeri = Object.fromEntries(wrapper.findAll('.numeri > div').map(x => [x.find('dt').text(), x.find('dd').text()]))
    expect(numeri).toEqual({ menzioni: '40', fonti: '2', anni: '1258–1260', 'citata con': '2' })
    expect(wrapper.find('.numeri').text()).toContain('5 inferite')
    expect(wrapper.findAll('.profilo .azioni a').find(a => a.text() === 'Rete')!.attributes('href')).toBe('/esplora?persona=11')
    expect(wrapper.find('.profilo a.sigla').attributes('href')).toBe('https://www.wikidata.org/wiki/Q1')
    expect(wrapper.find('.profilo a.sigla').text()).toContain('Q1')
    expect(wrapper.findAll('.barre rect')).toHaveLength(3)                              // 1258, 1259 a zero, 1260
    expect(wrapper.find('.fonti').text()).toContain('Saba Malaspina, Chronica')
    expect(wrapper.find('.vicini a').attributes('href')).toBe('/schede/12')
    expect(wrapper.text()).toContain('Non vuol dire che si conoscessero')
    expect(wrapper.find('.relazioni').text()).toContain('fratello o sorella di Galvano Lancia')
    expect(wrapper.find('dl.attributi').text()).toContain('categoria')
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: vi.fn(async () => {}) }, configurable: true })
    await wrapper.find('button[aria-label="Copia la citazione della scheda"]').trigger('click'); await flushPromises()
    expect((navigator.clipboard.writeText as ReturnType<typeof vi.fn>).mock.calls[0][0]).toContain('«Manfredi di Svevia», scheda 11, in Medieval Sources Network, a cura di Alessandro De Troia e Fulvio Delle Donne, ')
    expect(wrapper.find('.esito').text()).toBe('Citazione copiata.')
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: vi.fn(async () => { throw new Error('no') }) }, configurable: true })
    await wrapper.find('button[aria-label="Copia l\'indirizzo della scheda"]').trigger('click'); await flushPromises()
    expect(wrapper.find('.esito').text()).toContain('Copia non riuscita')
  })

  it('REQ-UI-25 menzioni come parola nel contesto, filtri per fonte e forma, altre pagine', async () => {
    const occ = { surface: 'Manfredus', provenance: 'prov-inference', cert: 'high', fonte: 'Historia', fonte_id: 1, versione: 7, documento: 1, titolo: 'Libro I', data: '1258-08-10', testo: 'Tunc Manfredus princeps venit' }
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/profilo/': d.profilo,
      'entita/11/menzioni/': (p: { page?: number }) => ({ ...d.page([occ]), count: 2, next: p.page === 2 ? null : 'x' }) })
    const { wrapper, router } = await monta(SchedaView, { id: '11' }, '/schede/11')
    await wrapper.find('.forma').trigger('click'); await flushPromises()                // dalla forma nella testata
    expect(router.currentRoute.value.query).toEqual({ vista: 'menzioni' })
    expect(get).toHaveBeenLastCalledWith('entita/11/menzioni/', { fonte: undefined, forma: 'Manfredus', page: undefined })
    await flushPromises()
    const voce = wrapper.find('.voce')
    expect(voce.find('mark').text()).toBe('Manfredus')
    expect(voce.find('.kwic').text()).toBe('Tunc Manfredus princeps venit')
    expect(voce.text()).toContain('Libro I')
    expect(voce.text()).toContain('1258')
    expect(voce.find('.inferita').text()).toContain('inferenza')
    expect(voce.find('a.apri').attributes('href')).toBe('/lettore/7?documento=1')
    await wrapper.find('.altre button').trigger('click'); await flushPromises()
    expect(wrapper.findAll('.voce')).toHaveLength(2)
    await wrapper.findAll('.filtri select')[0].setValue('2'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('entita/11/menzioni/', { fonte: '2', forma: 'Manfredus', page: undefined })
    await wrapper.find('.filtri .togli').trigger('click'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('entita/11/menzioni/', { fonte: undefined, forma: undefined, page: undefined })
  })

  it('REQ-UI-25 schede da tastiera, relazioni, archivi esterni e decisioni', async () => {
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/profilo/': d.profilo, 'entita/11/menzioni/': d.page([]),
      'entita/11/esterni/': [], 'entita/11/presenze/': { archivio: 'regesta-imperii', presenze: [], tappe: [] }, 'decisioni/': [] })
    const { wrapper, router } = await monta(SchedaView, { id: '11' }, '/schede/11')
    const schede = () => wrapper.findAll('[role=tab]')
    expect(schede().map(t => t.attributes('title'))).toEqual(['Panoramica', 'Menzioni', 'Relazioni', 'Archivi esterni', 'Decisioni'])
    expect(schede()[0].attributes('aria-selected')).toBe('true')
    await schede()[0].trigger('keydown', { key: 'ArrowRight' }); await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ vista: 'menzioni' })
    await schede()[1].trigger('keydown', { key: 'End' }); await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ vista: 'decisioni' })
    expect(wrapper.find('.cosa-puoi-fare').text()).toContain('Unire la scheda a un\'altra')
    await schede()[4].trigger('keydown', { key: 'ArrowRight' }); await flushPromises()      // si torna all'inizio
    expect(router.currentRoute.value.query).toEqual({})
    await schede()[0].trigger('keydown', { key: 'a' })
    await schede()[2].trigger('click'); await flushPromises()
    expect(wrapper.find('[role=tabpanel]').text()).toContain('Parentela')
    expect(wrapper.find('[role=tabpanel] a.apri').attributes('href')).toBe('/lettore/7?documento=1')
    await schede()[3].trigger('click'); await flushPromises()
    expect(wrapper.find('.identificatori a').attributes('href')).toBe('https://www.wikidata.org/wiki/Q1')
    expect(wrapper.find('details').text()).toContain('iamsilla#persona-1')
  })

  it('REQ-MOD-03 titoli e uffici nella panoramica, partecipazione agli atti tra le relazioni, ciascuno con il passo', async () => {
    const titolo = { valore: 'cavaliere', etichetta: 'cavaliere', documenti: 1, da: 1239, a: 1239, convalidato: false,
      provenienza: 'prov-inference', documento: 5, versione: 7, fonte: 'Registro' }
    const profilo = { ...d.profilo, titoli: [titolo, { ...titolo, valore: 'giudice', etichetta: 'giudice', documenti: 3, a: 1241, convalidato: true }],
      atti: [{ id: 9, ruolo: 'destinatario', etichetta: 'destinatario', atto: 'Mandato 12', documento: 6, versione: 7, fonte: 'Registro',
        da: 1239, a: 1239, provenienza: 'prov-inference', stato: 'non verificato' }], atti_totale: 1 }
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/profilo/': profilo, 'entita/11/menzioni/': d.page([]) })
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11')
    const carta = wrapper.findAll('section.card').find(s => s.find('h2').text() === 'Titoli e uffici nelle fonti')!
    const righe = carta.findAll('li')
    expect(righe[0].text()).toContain('1 documento · 1239')
    expect(righe[1].text()).toContain('3 documenti · 1239–1241')
    expect(righe.map(r => r.find('.inferita').exists())).toEqual([true, false])          // un titolo convalidato non è più un'ipotesi
    expect(righe[0].find('a').attributes('href')).toBe('/lettore/7?documento=5')
    await wrapper.findAll('[role=tab]').find(t => t.text().startsWith('Relazioni'))!.trigger('click'); await flushPromises()
    const atti = wrapper.findAll('section.card').find(s => s.find('h2').text() === 'Partecipazione agli atti')!
    expect(atti.text()).toContain('destinatario')
    expect(atti.find('a').attributes('href')).toBe('/lettore/7?documento=6')
  })

  it('REQ-UI-25 variante ricondotta, luogo, profilo assente', async () => {
    simulaApi(api as never, { 'entita/12/': d.rinaldo, 'entita/13/': { ...d.manfredi, id: 13, label: 'Rinaldo, vescovo di Ostia' },
      'entita/12/menzioni/': d.page([]), 'entita/21/': d.lucera, 'entita/21/menzioni/': d.page([]),
      'entita/21/profilo/': { ...d.profilo, persone: [], luoghi: [], gruppi: [], relazioni: [], relazioni_totale: 0, fonti: [], anni: { serie: [], da: null, a: null, senza_data: 0 } } })
    const { wrapper } = await monta(SchedaView, { id: '12' }, '/schede/12')
    expect(wrapper.find('.avviso-blu').text()).toContain('Variante ricondotta a Rinaldo, vescovo di Ostia')
    expect(wrapper.findAll('.profilo .azioni a').some(a => a.text() === 'Rete')).toBe(false)   // ricondotta ed esclusa dalle reti
    expect(wrapper.text()).toContain('esclusa dalle reti')
    expect(wrapper.text()).toContain('Il riassunto della scheda non è disponibile')
    await wrapper.setProps({ id: '21' }); await flushPromises()
    expect(wrapper.find('.profilo').classes()).toContain('place')
    expect(wrapper.find('dl.attributi').text()).toContain('41.5, 15.3')
    expect(wrapper.text()).toContain('Nessuna menzione in documenti datati')
    expect(wrapper.text()).toContain('Non compare mai con altri nello stesso passo')
    expect(wrapper.text()).toContain('non identificata')
  })

  it('REQ-MOD-11 un amministratore rovescia o annulla un\'unione sbagliata, con il motivo', async () => {
    const carlo = { ...d.manfredi, id: 12, label: "Carlo I d'Angiò", merged_into: 13, external_ids: [] }
    const karolus = { ...d.manfredi, id: 13, label: 'Karolus', merged_into: null }
    simulaApi(api as never, { 'entita/12/': carlo, 'entita/13/': karolus, 'entita/12/menzioni/': d.page([]), 'entita/13/menzioni/': d.page([]),
      'entita/13/profilo/': { ...d.profilo, ricondotte: [{ id: 12, label: "Carlo I d'Angiò" }] }, 'sessione/': { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false } })
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const { wrapper, router } = await monta(SchedaView, { id: '12' }, '/schede/12')
    const correggi = wrapper.find('.profilo .correggi-unione')
    expect(correggi.exists()).toBe(true)
    await correggi.findAll('button').find(b => b.text().includes('Rendi principale'))!.trigger('click')
    expect(correggi.find('.conferma').text()).toContain("«Carlo I d'Angiò» diventerà la scheda principale; «Karolus» e le altre sue varianti")
    await correggi.find('form').trigger('submit')                                          // senza motivo non parte
    expect(post).not.toHaveBeenCalled()
    expect(correggi.find('.error').text()).toContain('Scrivi il motivo')
    post.mockResolvedValueOnce({ ...carlo, merged_into: null })
    await correggi.find('textarea').setValue('unione nel verso sbagliato')
    await correggi.find('form').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('entita/12/inverti/', { motivo: 'unione nel verso sbagliato' })
    expect(wrapper.find('.esito').text()).toBe("«Carlo I d'Angiò» è ora la scheda principale.")
    // dalla scheda principale, nella sezione Decisioni: le varianti con le stesse azioni
    await router.push('/schede/13?vista=decisioni')
    await wrapper.setProps({ id: '13' }); await flushPromises()
    const varianti = wrapper.find('.varianti')
    expect(varianti.text()).toContain("Varianti ricondotte a questa scheda (1)")
    await varianti.findAll('button').find(b => b.text().includes("Annulla l'unione"))!.trigger('click')
    expect(varianti.find('.conferma').text()).toContain("non sarà più ricondotta a «Karolus»")
    await varianti.findAll('.conferma button')[1].trigger('click')                       // «Lascia com'è»
    expect(varianti.find('.conferma').exists()).toBe(false)
    await varianti.findAll('button').find(b => b.text().includes("Annulla l'unione"))!.trigger('click')
    post.mockRejectedValueOnce(new Error('400 – la scheda non è ricondotta a nessuna'))
    await varianti.find('textarea').setValue('persone diverse')
    await varianti.find('form').trigger('submit'); await flushPromises()
    expect(varianti.find('.error').text()).toContain('non è ricondotta')
    post.mockResolvedValueOnce({ ...carlo, merged_into: null })
    await varianti.find('form').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('entita/12/separa/', { motivo: 'persone diverse' })
    expect(router.currentRoute.value.path).toBe('/schede/12')                             // si apre la scheda separata
    azzeraSessione()
  })

  it('REQ-MOD-11 chi non amministra vede le varianti ma non le corregge', async () => {
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/profilo/': d.profilo, 'entita/11/menzioni/': d.page([]) })
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11?vista=decisioni')
    expect(wrapper.find('.varianti a').attributes('href')).toBe('/schede/12')
    expect(wrapper.find('.correggi-unione').exists()).toBe(false)
    expect(wrapper.find('.cambia-tipo').exists()).toBe(false)                            // né ne cambia il tipo
    wrapper.unmount()                                                                    // la sessione dei test che seguono non la riguarda
  })

  it('REQ-MOD-12 un amministratore cambia il tipo della scheda, con il motivo, e vede gli avvisi', async () => {
    const lucera = { ...d.manfredi, id: 14, label: 'Lucera', kind: 'person', merged_into: null }
    const profilo = { ...d.profilo, ricondotte: [{ id: 15, label: 'Luceria' }] }
    simulaApi(api as never, { 'entita/14/': lucera, 'entita/14/profilo/': profilo, 'entita/14/menzioni/': d.page([]) })
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const { wrapper } = await monta(SchedaView, { id: '14' }, '/schede/14')
    const cambia = wrapper.find('.cambia-tipo')
    await cambia.find('button.apri').trigger('click')
    expect(cambia.find('legend').text()).toBe('«Lucera» è una persona. Diventa:')
    expect(cambia.findAll('input[type=radio]').map(r => (r.element as HTMLInputElement).value)).toEqual(['place', 'group'])
    expect(cambia.text()).toContain('Cambiano anche le 1 schede ricondotte a questa.')
    await cambia.find('form').trigger('submit')                                            // senza motivo non parte
    expect(post).not.toHaveBeenCalled()
    expect(cambia.find('.error').text()).toContain('Scrivi il motivo')
    post.mockRejectedValueOnce(new Error('400 – la scheda è membro di un gruppo'))
    await cambia.find('textarea').setValue('toponimo marcato come persona')
    await cambia.find('form').trigger('submit'); await flushPromises()
    expect(cambia.find('.error').text()).toContain('membro di un gruppo')
    post.mockResolvedValueOnce({ ...lucera, kind: 'place', avvisi: ['il luogo non ha coordinate: compare sulla mappa quando lo si georeferenzia'] })
    simulaApi(api as never, { 'entita/14/': { ...lucera, kind: 'place' }, 'entita/14/profilo/': profilo, 'entita/14/menzioni/': d.page([]) })
    await cambia.find('form').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('entita/14/tipo/', { tipo: 'place', motivo: 'toponimo marcato come persona' })
    expect(wrapper.find('.esito').text()).toBe('«Lucera» ora è un luogo. · il luogo non ha coordinate: compare sulla mappa quando lo si georeferenzia')
    expect(wrapper.find('.cambia-tipo form').exists()).toBe(false)
    azzeraSessione()
  })

  it('REQ-MOD-12 una variante ricondotta non cambia tipo da sé: si cambia dalla scheda principale', async () => {
    const variante = { ...d.manfredi, id: 12, merged_into: 13 }
    simulaApi(api as never, { 'entita/12/': variante, 'entita/12/profilo/': d.profilo, 'entita/12/menzioni/': d.page([]) })
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const { wrapper } = await monta(SchedaView, { id: '12' }, '/schede/12')
    expect(wrapper.find('.cambia-tipo').exists()).toBe(false)
    azzeraSessione()
  })

  it('scheda inesistente', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(SchedaView, { id: '1' })
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})

/** Le richieste della rete. Con la mappa accanto (REQ-UI-56) a ognuna segue quella dei legami con i luoghi, uguale nei filtri
 *  ma a due tipi di nodi: qui non si conta, tranne quando «persone e luoghi» l'ha scelto chi guarda. */
const tutteLeChiamate = () => get.mock.calls.filter(([p]) => p === 'esplora/').map(([, params]) => params as Record<string, string>)
const chiamateRete = () => tutteLeChiamate().filter((p, i, tutte) => !(i && p.tipi === 'person,place' && !tutte[i - 1].tipi))

describe('Esplora', () => {
  const chiamate = chiamateRete
  const attendi = async () => { await new Promise(r => setTimeout(r, 300)); await flushPromises() }
  function risposte(extra: Record<string, unknown> = {}) {
    return {
      'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni),
      'esplora/': () => d.esplorazione(), 'reti/2/': d.rete, ...extra,
    }
  }

  it('REQ-UI-05 REQ-ANA-09 REQ-ANA-11 REQ-UI-13 parte dalla modalità base su tutto il portale: grafo, lettura, linea del tempo, mappa', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(chiamate()).toEqual([{}])
    expect(wrapper.find('.etichette').text()).toBe('tutto il portale')
    expect(wrapper.find('.conteggio').text()).toBe('3 persone con legami, 2 legami')
    expect(wrapper.find('.modo button[aria-pressed=true]').text()).toBe('Base')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('run').sha256).toBe('e'.repeat(64))
    expect(wrapper.findComponent({ name: 'PlacesMap' }).exists()).toBe(true)              // REQ-UI-56: rete e mappa affiancate
    expect(wrapper.findComponent({ name: 'TimeLine' }).props('series')).toHaveLength(3)
    expect(wrapper.text()).toContain('4 documenti datati tra 1250 e 1270; 1 senza data')
    // base: le fonti si cercano per nome e si aggiungono (REQ-UI-26); niente misure né verifiche, che restano all'avanzata
    expect(wrapper.find('.scegli-fonti').text()).toContain('Tutte le fonti (2)')
    await wrapper.find('.scegli-fonti input').setValue('mezzogiorno')                     // anche per portale
    expect(wrapper.findAll('.scegli-fonti .trovate button').map(b => b.text())).toEqual(['Codice diplomatico di prova · documentaria · Mezzogiorno medievale'])
    await wrapper.find('.scegli-fonti input').setValue('nulla del genere')
    expect(wrapper.find('.scegli-fonti').text()).toContain('Nessuna fonte con queste parole tra le 2 disponibili')
    await wrapper.find('.scegli-fonti input').setValue('')
    expect(wrapper.find('.evidenza').exists()).toBe(false)
    expect(wrapper.find('details.misure').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('Robustezza e modello nullo')
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Chi sta al centro')
    // la mappa è una vista della stessa selezione, anche da sola
    await wrapper.find('.viste button[aria-label="Mappa dei luoghi citati"]').trigger('click')
    expect(wrapper.findComponent({ name: 'PlacesMap' }).props('places')[0].label).toBe('Lucera')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).exists()).toBe(false)
  })

  it('REQ-UI-05 le misure per nodo restano chiuse finché non si aprono; poi si ordinano per colonna', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora?modo=avanzata&mostra=analisi')
    const misure = wrapper.find('details.misure')
    expect(misure.attributes('open')).toBeUndefined()
    expect(misure.find('table').exists()).toBe(false)                                  // nemmeno disegnata
    expect(misure.find('summary').text()).toContain('apri la tabella')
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

  it('REQ-ANA-09 REQ-UI-26 ambito per portale e tipo di fonte: le edizioni si restringono e l\'indirizzo cambia', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?modo=avanzata')
    const [portale, tipo] = wrapper.findAll('.pannello select')
    await portale.setValue('Textor')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor' })
    expect(router.currentRoute.value.query).toEqual({ portale: 'Textor', modo: 'avanzata' })
    await wrapper.find('.scegli-fonti input').setValue('a')                              // si restringono al portale
    expect(wrapper.findAll('.scegli-fonti .trovate button')).toHaveLength(1)
    await wrapper.find('.scegli-fonti input').trigger('keydown', { key: 'Enter' })        // Invio aggiunge la prima
    expect(wrapper.findAll('.scegli-fonti .scelte li').map(l => l.text())).toEqual(['Pseudo-Iamsilla, Historia×'])
    await wrapper.find('.scegli-fonti input').setValue('pseudo')
    expect(wrapper.find('.scegli-fonti .trovate').exists()).toBe(false)                  // già scelta: non si ripropone
    await wrapper.find('.scegli-fonti input').trigger('keydown', { key: 'Enter' })        // nulla da aggiungere
    await wrapper.find('.scegli-fonti input').setValue('')
    await tipo.setValue('narrativa')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ fonti: '1', portale: 'Textor', tipo_fonte: 'narrativa' })
    expect(wrapper.find('.etichette').text()).toContain('Pseudo-Iamsilla, Historia · portale Textor · fonti narrativa')
    await tipo.setValue('documentaria')               // l'edizione scelta non è documentaria: esce dall'ambito
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', tipo_fonte: 'documentaria' })
    expect(wrapper.find('.scegli-fonti').text()).toContain('Tutte le fonti (0)')
  })

  it('REQ-ANA-10 REQ-ANA-05 REQ-UI-50 periodo dagli anni dell\'ambito, dalla linea del tempo, con gli esclusi dichiarati', async () => {
    simulaApi(api as never, risposte({ 'esplora/': (p: Record<string, string>) => d.esplorazione(p.dal
      ? { esclusi: { documenti_non_datati: 1, documenti_fuori_periodo: 2, periodo: true } } : {}) }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(wrapper.find('.pannello').text()).not.toContain('Periodo')          // REQ-UI-50: sta con la linea del tempo
    expect(wrapper.find('.pannello input[type=number]').exists()).toBe(false)
    const [dal, al] = wrapper.findAll('.striscia-tempo .campi-periodo input')
    expect(dal.attributes('min')).toBe('1250')
    expect(al.attributes('placeholder')).toBe('1270')
    await dal.setValue('1260'); await dal.trigger('change')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ dal: '1260' })
    expect(wrapper.text()).toContain('Esclusi 1 documenti senza data e 2 fuori periodo')
    wrapper.findComponent({ name: 'TimeLine' }).vm.$emit('period', 1266, 1270)
    await attendi()
    expect(chiamate().at(-1)).toEqual({ dal: '1266', al: '1270' })
    expect(wrapper.find('.etichette').text()).toContain('1266–1270')
    await wrapper.findAll('.campi-periodo button').find(b => b.text() === 'tutto')!.trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({})
  })

  it('REQ-UI-65 solo il termine finale: con quasi tutte le date ereditate entrano anche quelle, e si possono togliere', async () => {
    const poche = () => { const e = d.esplorazione(); e.disponibili.documenti = { totale: 9, datati: 2, non_datati: 7, date_ereditate: { origini: { documento: 2, fonte: 5, nessuna: 2 }, ampiezza_media_ereditate_anni: 50 } }
      e.disponibili.anni_con_ereditate = { min: 1200, max: 1300 }; return e }
    simulaApi(api as never, risposte({ 'esplora/': poche }))
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora')
    const [dal, al] = wrapper.findAll('.campi-periodo input')
    expect(dal.attributes('placeholder')).toBe('1200')                          // gli anni della linea del tempo sotto
    const scrivi = async (c: typeof al, v: string) => { await c.setValue(v); await c.trigger('change'); await attendi() }
    await scrivi(al, '1250')
    expect(chiamate().at(-1)).toEqual({ al: '1250', date: 'ereditate' })
    expect(wrapper.find('.ereditate-automatiche').text()).toContain('solo 2 documenti hanno una data propria; altri 5')
    await scrivi(al, '')                                                        // tutte e due vuote: nessun filtro, com'era prima
    expect(chiamate().at(-1)).toEqual({})
    expect(wrapper.find('.ereditate-automatiche').exists()).toBe(false)
    await scrivi(dal, '1240')
    expect(chiamate().at(-1)).toEqual({ dal: '1240', date: 'ereditate' })
    await wrapper.find('.ereditate-automatiche .spiegazione button').trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ dal: '1240' })
    await scrivi(al, '1230')                                                    // la scelta di toglierle resta
    expect(chiamate().at(-1)).toEqual({ dal: '1230', al: '1230' })
    const prima = chiamate().length
    await scrivi(al, '12.5')
    expect(chiamate()).toHaveLength(prima)
    expect((al.element as HTMLInputElement).value).toBe('1230')
    wrapper.findComponent({ name: 'TimeLine' }).vm.$emit('anteprima', { dal: 1210, al: null })
    await flushPromises()
    expect([dal, al].map(c => (c.element as HTMLInputElement).value)).toEqual(['1210', ''])
    expect(chiamate()).toHaveLength(prima)                                      // trascinando non si calcola ancora
    // un indirizzo condiviso dà la rete di chi l'ha condiviso: le ereditate non si aggiungono da sole
    await router.push('/esplora?al=1250'); await attendi()
    expect(chiamate().at(-1)).toEqual({ al: '1250' })
  })

  it('REQ-ANA-10 periodo non applicabile senza documenti datati', async () => {
    const senzaDate = d.esplorazione()
    senzaDate.disponibili = { ...senzaDate.disponibili, anni: null, linea_del_tempo: [] }
    simulaApi(api as never, risposte({ 'esplora/': () => senzaDate }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(wrapper.text()).toContain('Nessun documento con data propria nell\'ambito: il periodo non si può applicare')
  })

  it('REQ-ANA-10 REQ-ANA-06 REQ-UI-14 rete ego dal grafo: la persona si sceglie nel grafo o si cerca fuori dalla rete disegnata', async () => {
    const nomi: Record<string, string> = { '11': 'Manfredi di Svevia', '12': 'Galvano Lancia', '13': 'Federico Lancia' }
    const tutte = [{ id: 13, label: 'Federico Lancia', menzioni: 8 }, { id: 12, label: 'Galvano Lancia', menzioni: 27 }]
    simulaApi(api as never, risposte({
      'esplora/': (p: Record<string, string>) => d.esplorazione(p.persona ? {
        persone: p.persona.split(',').map(id => ({ id: Number(id), label: nomi[id], nella_rete: id === '11' })),
        persona_nel_tempo: [{ anno: 1266, menzioni: 3 }] } : {}),
      'esplora/persone/': (p: Record<string, string>) => tutte.filter(x => x.label.toLowerCase().includes(p.q.toLowerCase())),
    }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?portale=Textor&modo=avanzata', { GraphCanvas: false })
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
    expect(wrapper.find('.pannello input[type=search][aria-label="Cerca una persona"]').exists()).toBe(false)   // niente filtro a sinistra
    expect(wrapper.find('select[aria-label="Rete ego: quanti passi"]').exists()).toBe(false)
    // dal nodo scelto nel grafo
    grafo().vm.$emit('select', '11')
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === 'Intorno a Manfredi')!.trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '11' })
    // chi non è disegnato si cerca con «trova un nodo»: il server cerca tra le persone dell'ambito
    const trova = async (testo: string) => {
      await wrapper.find('input[aria-label="Trova un nodo nel grafo"]').setValue(testo)
      await wrapper.find('form[role=search]').trigger('submit')
      await attendi()
    }
    await trova('federico')
    expect(get).toHaveBeenCalledWith('esplora/persone/', { portale: 'Textor', q: 'federico' })
    expect(wrapper.find('.fuori-rete').text()).toContain('Non è tra i nodi disegnati')
    expect(wrapper.findAll('.fuori-rete li').map(l => l.text())).toEqual(['Federico Lancia 8 menzioni'])
    await wrapper.find('.fuori-rete li button').trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '11,13' })
    expect(wrapper.findAll('.etichette li.persona').map(l => l.find('span').text())).toEqual(['intorno a Manfredi', 'intorno a Federico Lancia'])
    expect(wrapper.text()).toContain('Federico Lancia non ha legami con questi filtri')
    expect(grafo().props('focus')).toEqual([11, 13])
    expect(wrapper.findComponent({ name: 'TimeLine' }).props('quante')).toBe(2)
    await trova('nessuno')                                                          // né nel grafo né nell'ambito
    expect(wrapper.find('.fuori-rete').text()).toBe('Nessuna persona con questo nome nell\'ambito.')
    // quanti passi, tra i comandi del grafo dell'avanzata
    await wrapper.find('select[aria-label="Rete ego: quanti passi"]').setValue(2)
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '11,13', raggio: '2' })
    await wrapper.find('button[aria-label="Togli Federico Lancia"]').trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '11', raggio: '2' })
    // dal nodo scelto: un'altra persona si aggiunge, una già scelta si toglie
    grafo().vm.$emit('select', '12')
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === 'Aggiungi Galvano Lancia')!.trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '11,12', raggio: '2' })
    grafo().vm.$emit('select', '11')
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === 'Allarga: togli Manfredi')!.trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', persona: '12', raggio: '2' })
  })

  it('REQ-ANA-10 la persona dall\'indirizzo prende il nome dalla risposta; ricerca che fallisce', async () => {
    simulaApi(api as never, risposte({
      'esplora/': () => d.esplorazione({ persone: [{ id: 11, label: 'Manfredi di Svevia', nella_rete: true }] }),
      'esplora/persone/': () => { throw new Error('rete assente') },
    }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?persona=11', { GraphCanvas: false })
    expect(wrapper.find('.etichette li.persona button').attributes('aria-label')).toBe('Togli Manfredi di Svevia')
    await wrapper.find('input[aria-label="Trova un nodo nel grafo"]').setValue('federico')
    await wrapper.find('form[role=search]').trigger('submit')
    await attendi()
    expect(wrapper.text()).toContain('Nessuna persona con questo nome')
  })

  it('REQ-ANA-10 REQ-RET-03 REQ-RET-09 REQ-UI-26 avviso sulle menzioni inferite e unità di co-presenza', async () => {
    const tutte = d.esplorazione({ nodes: [], edges: [], measures: {}, stats: { nodi: 0, archi: 0 } })
    tutte.disponibili = { ...tutte.disponibili, menzioni: { totali: 38, inferite: 38 } }
    simulaApi(api as never, risposte({ 'esplora/': () => tutte }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    // la rete senza inferenze è vuota: si includono da sé e lo si dice
    await attendi()
    expect(chiamate().at(-1)).toEqual({ inferenze: '1' })
    expect(wrapper.find('.avviso.automatico').text()).toContain('100% delle menzioni sono inferenze dichiarate dalla fonte')
    expect(wrapper.findAll('.etichette li').find(l => l.text().startsWith('con menzioni inferite'))!.find('button').attributes('aria-label')).toBe('Togli le menzioni inferite')
    await wrapper.find('.scelta-filtro.accesa .togli').trigger('click')   // escluse di proposito: la scelta resta (REQ-UI-26)
    await attendi()
    expect(chiamate().at(-1)).toEqual({})
    expect(wrapper.find('.avviso.forte').text()).toContain('38 delle 38 menzioni nell\'ambito sono inferenze')
    expect(wrapper.text()).toContain('Nessun legame con questi filtri')
    await wrapper.find('.scelta-filtro.aggiungi').trigger('click')
    await wrapper.findAll('.modo button').find(b => b.text() === 'Avanzata')!.trigger('click')
    const unita = wrapper.findAll('.pannello select').find(s => s.html().includes('value="document"'))!
    await unita.setValue('document')
    await wrapper.findAll('.pannello input[type=checkbox]').find(c => c.attributes('value') === 'place')!.setValue(true)
    await attendi()
    expect(tutteLeChiamate().at(-1)).toEqual({ inferenze: '1', unita: 'document', tipi: 'person,place' })
  })

  it('REQ-RET-09 inferenze incluse da sé: cambiando ambito si torna alla scelta predefinita', async () => {
    const vuota = d.esplorazione({ nodes: [], edges: [], measures: {}, stats: { nodi: 0, archi: 0 } })
    vuota.disponibili = { ...vuota.disponibili, menzioni: { totali: 38, inferite: 38 } }
    simulaApi(api as never, risposte({ 'esplora/': (p: Record<string, string>) => p.portale ? d.esplorazione() : p.inferenze ? d.esplorazione() : vuota }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?modo=avanzata')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ inferenze: '1' })
    await wrapper.find('.pannello select').setValue('Textor')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor' })
    expect(wrapper.find('.avviso.automatico').exists()).toBe(false)
  })

  it('REQ-ANA-13 REQ-ANA-14 filtri della vista e riquadro «In evidenza» calcolato nel browser', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?modo=avanzata&mostra=analisi')
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
    const analisi = async () => { await wrapper.find('.viste button[aria-label="Analisi: in evidenza e misure per nodo"]').trigger('click'); await flushPromises() }
    expect(grafo().exists()).toBe(false)                                       // l'analisi prende il posto del grafo
    const ev = wrapper.find('.evidenza')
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
    await flushPromises()
    expect(grafo().props('selected')).toBe('12')                               // il nome scelto, di nuovo sul grafo
    expect(router.currentRoute.value.query.mostra).toBe('grafo')
    // peso minimo: si disegna meno, statistiche e misure restano della rete intera
    await wrapper.find('input[aria-label="Peso minimo dei legami disegnati"]').setValue('2')
    expect(grafo().props('run').nodes.map((n: unknown[]) => n[0])).toEqual([11, 12])
    expect(wrapper.text()).toContain('Si disegna solo una parte della rete, che intera ha 3 nodi e 2 legami. Statistiche e misure restano quelle della rete intera.')
    // i nodi nascosti sono detti accanto alle frasi, non solo nelle note; ogni frase dà misura, soglia e passi (REQ-CMP-10)
    grafo().vm.$emit('deselect'); await flushPromises()                       // via la scelta: torna la lettura
    const letture = wrapper.find('.riquadro-lettura')
    expect(letture.find('.limiti-lettura').text()).toContain('Nodi nascosti: le frasi contano solo ciò che è disegnato, nodi 2 su 3 e legami 1 su 2;')
    expect(letture.find('.base-frase').text()).toContain('misura: grado 1')
    expect(letture.find('.base-frase button').text()).toBe('Passi delle fonti')
    await analisi()
    expect(wrapper.find('.evidenza').text()).toContain('Le misure per nodo sono quelle della rete intera')
    expect(wrapper.findAll('.evidenza .spiegazione .soglia-frase')[0].text()).toMatch(/^soglia: densità/)
    await wrapper.find('input[aria-label="Peso minimo dei legami disegnati"]').setValue('9')
    expect(wrapper.find('.evidenza').exists()).toBe(false)
    await wrapper.find('.viste button[aria-label="Grafo: chi è citato con chi"]').trigger('click')
    expect(wrapper.text()).toContain('Nessun legame con il peso minimo scelto')
    await wrapper.findAll('a').find(a => a.text() === 'Disegna tutto')!.trigger('click')
    expect(grafo().props('run').nodes).toHaveLength(3)
    await wrapper.find('.vista-check input').setValue(true)
    await wrapper.find('select[aria-label="Nodi disegnati"]').setValue('100')
    expect(grafo().props('run').nodes).toHaveLength(3)
  })

  it('REQ-UI-12 nell\'avanzata quanti nodi e legami lo dice solo la testata, non note, Misure e Analisi', async () => {
    const base = d.esplorazione()
    const nodes = [...base.nodes, [31, 'Riccardo Filangieri', 1, 'person', 0], [32, 'Pier delle Vigne', 1, 'person', 0]] as typeof base.nodes
    simulaApi(api as never, risposte({ 'esplora/': () => d.esplorazione({ nodes, stats: { nodi: 5, archi: 2, densita: 0.2, componenti: 3 } }) }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?modo=avanzata&mostra=analisi')
    const premi = (testo: string) => wrapper.findAll('button').find(x => x.text() === testo)!.trigger('click')
    // chi è citato da solo sta nella rete senza legami: la testata lo conta a parte, così il totale si ricava da lì
    expect(wrapper.find('.conteggio').text()).toBe('3 persone con legami, 2 legami, 2 senza legami')
    expect(wrapper.find('.sintesi').text()).not.toMatch(/\d (nodi|archi)/)
    const misure = async () => { await premi('Misure'); return wrapper.find('.riquadro-lettura .corpo') }
    expect((await misure()).findAll('.statistiche td:first-child').map(t => t.text())).toEqual(['densità', 'componenti'])
    expect(wrapper.find('.riquadro-lettura .corpo').text()).not.toContain('Statistiche e misure della rete intera')
    expect(wrapper.find('.evidenza').text()).not.toMatch(/nodi · legami|Con 5 nodi/)
    expect(wrapper.find('.misure summary').text()).toBe('Misure per nodo apri la tabella')
    // anche se il peso minimo toglie soltanto legami si dice quant'è grande la rete intera, a cui si riferiscono le misure
    await wrapper.find('input[aria-label="Peso minimo dei legami disegnati"]').setValue('2')
    expect(wrapper.find('.conteggio').text()).toBe('2 persone con legami, 1 legami')
    expect(wrapper.find('.sintesi').text()).toContain('intera ha 5 nodi e 2 legami')
    expect(wrapper.find('.sintesi').text()).not.toContain('la rete è grande')                  // è una scelta, non una riduzione
    expect((await misure()).text()).toContain('Statistiche e misure della rete intera, non della sola parte disegnata.')
    // nella base resta il conteggio di sempre
    await wrapper.find('input[aria-label="Peso minimo dei legami disegnati"]').setValue('0')
    await premi('Base')
    expect(wrapper.find('.conteggio').text()).toBe('3 persone con legami, 2 legami')
  })

  it('REQ-ANA-13 rete molto grande: si parte dai nodi più forti', async () => {
    const n = 1600
    const nodes = Array.from({ length: n }, (_, i) => [i, `N${i}`, 1, 'person', 0] as [number, string, number, string, number])
    const edges = nodes.slice(1).map(([i]) => [0, i, 1] as [number, number, number])
    const measures = Object.fromEntries(nodes.map(([i]) => [String(i), { forza: i === 0 ? n : 1, grado: i === 0 ? n - 1 : 1, comunita: 0 }]))
    simulaApi(api as never, risposte({ 'esplora/': () => d.esplorazione({ nodes, edges, measures, stats: { nodi: n, archi: n - 1 } }) }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?modo=avanzata')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('run').nodes).toHaveLength(1000)
    expect(wrapper.text()).toContain('la rete è grande')
    await wrapper.find('.viste button[aria-label="Analisi: in evidenza e misure per nodo"]').trigger('click')
    expect(wrapper.find('.evidenza').text()).toContain('centralizzazione del grado1')
    expect(wrapper.find('.evidenza').text()).toContain('accentrata')
    await wrapper.find('.viste button[aria-label="Grafo: chi è citato con chi"]').trigger('click')
    await wrapper.findAll('a').find(a => a.text() === 'Disegna tutto')!.trigger('click')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('run').nodes).toHaveLength(n)
  })

  it('REQ-ANA-11 la combinazione nell\'indirizzo si riapre così com\'è', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora?portale=Textor&dal=1250&persona=11&inferenze=1&modo=avanzata')
    expect(chiamate()).toEqual([{ portale: 'Textor', dal: '1250', persona: '11', inferenze: '1' }])
    expect((wrapper.find('.pannello select').element as HTMLSelectElement).value).toBe('Textor')
  })

  it('REQ-UI-05 REQ-RET-06 REQ-ESP-01 apre una rete salvata con filtri, verifiche ed esportazione', async () => {
    sessione.value = { autenticato: true, utente: 'lettore', amministratore: false, accesso_riservato: false }
    const salvata = { ...d.rete, params: { ...d.rete.params, filtri: { dal: 1250, ambito: { portale: 'Textor' } } } }
    simulaApi(api as never, risposte({ 'reti/2/': salvata }))
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?rete=2&modo=avanzata')
    expect(get).toHaveBeenCalledWith('reti/2/')
    expect(chiamate()).toEqual([{ dal: '1250', portale: 'Textor', tipi: 'person,place', unita: 'paragraph' }])
    expect(router.currentRoute.value.query).toEqual({ dal: '1250', portale: 'Textor', tipi: 'person,place', unita: 'paragraph', rete: '2', modo: 'avanzata' })
    expect(wrapper.text()).toContain('Rete salvata «Persone, per paragrafo»')
    expect(wrapper.text()).toContain('dà un risultato diverso')        // impronta del calcolo attuale diversa da quella salvata
    expect(wrapper.findAll('.export').map(a => a.attributes('href')))
      .toEqual(['graphml', 'gexf', 'csv-nodi', 'csv-archi'].map(f => `/api/reti/2/esporta/?formato=${f}`))
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('run').sha256).toBe('f'.repeat(64))
    await wrapper.find('.viste button[aria-label="Analisi: in evidenza e misure per nodo"]').trigger('click')
    expect(wrapper.findComponent({ name: 'NetworkChecks' }).exists()).toBe(true)                  // le verifiche, nell'analisi
    await wrapper.findAll('.campi-periodo input')[1].setValue('1260')
    await wrapper.findAll('.campi-periodo input')[1].trigger('change')
    await attendi()
    expect(router.currentRoute.value.query.rete).toBeUndefined()      // cambiato un filtro: esplorazione libera
    expect(wrapper.findComponent({ name: 'NetworkChecks' }).exists()).toBe(false)
  })

  it('REQ-RET-06 una rete salvata prima di Esplora si riapre dall\'indirizzo con le sue versioni, e si lascia per i dati attuali', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?rete=2&modo=avanzata')
    expect(chiamate().at(-1)).toEqual({ fonti: '1', tipi: 'person,place', unita: 'paragraph' })
    expect(wrapper.text()).toContain('Rete salvata «')
    await wrapper.findAll('button').find(b => b.text() === 'Passa ai dati attuali')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).not.toContain('Rete salvata «')
    expect(router.currentRoute.value.query).toEqual({ fonti: '1', tipi: 'person,place', unita: 'paragraph', modo: 'avanzata' })
  })

  it('REQ-UI-04 niente sezione «Reti salvate»: la combinazione sta nell\'indirizzo', async () => {
    simulaApi(api as never, risposte())
    sessione.value = { autenticato: true, utente: 'studioso', amministratore: false, accesso_riservato: false }
    const { wrapper } = await monta(EsploraView, {}, '/esplora?portale=Textor&modo=avanzata')
    expect(wrapper.text()).not.toMatch(/reti salvate/i)
    expect(wrapper.findAll('button').some(b => b.text() === 'Salva')).toBe(false)
    expect(get.mock.calls.map(c => c[0])).not.toContain('reti/')
    azzeraSessione()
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
    expect(wrapper.find('.stato-calcolo.errore').text()).toContain('404 – esplora/')     // REQ-UI-21
    expect(wrapper.find('.stato-calcolo.errore').text()).toContain('Rete non aggiornata')
  })
})

describe('Esplora, banco di lavoro', () => {
  const chiamate = chiamateRete
  const attendi = async () => { await new Promise(r => setTimeout(r, 300)); await flushPromises() }
  const risposte = (esplora: (p: Record<string, string>) => unknown = () => d.esplorazione()) => ({
    'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni), 'esplora/': esplora,
  })
  const bottone = (w: ReturnType<typeof Object>, testo: string) => w.findAll('button').find((b: { text(): string }) => b.text() === testo)!
  /** una domanda del selettore, per la domanda intera (nel nome accessibile accanto al nome breve) */
  const domanda = (w: ReturnType<typeof Object>, testo: string) =>
    w.findAll('.scelta-domanda [role=radio]').find((b: { text(): string }) => b.text().endsWith(`: ${testo}`))!

  it('REQ-UI-12 REQ-CMP-10 le domande cambiano lettura, misura e colore; la matrice solo con «Quali gruppi»', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora')
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
    expect(grafo().props('sizeBy')).toBe('grado')
    expect(grafo().props('colorBy')).toBe('evidenza')
    expect(grafo().props('primi')).toEqual([11, 12, 21])
    expect(wrapper.findAll('.viste button').map(b => b.attributes('aria-label'))).toEqual([
      'Grafo: chi è citato con chi', 'Grafo e mappa affiancati, collegati nei due sensi', 'Mappa dei luoghi citati'])
    await domanda(wrapper, 'Chi fa da ponte').trigger('click')
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Chi fa da ponte')
    expect(wrapper.find('.riquadro-lettura').text()).toContain('Il nodo centrale (Manfredi di Svevia) resta fuori dall\'elenco')
    expect(grafo().props('sizeBy')).toBe('ponte')                                      // REQ-ANA-36
    expect(grafo().props('colorBy')).toBe('ponti')
    expect(grafo().props('ponti').centri).toEqual([11])
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ domanda: 'ponte' })
    await domanda(wrapper, 'Quali gruppi').trigger('click')
    expect(grafo().props('colorBy')).toBe('comunita')
    await wrapper.find('.viste button[aria-label^="Matrice"]').trigger('click')
    expect(wrapper.findComponent({ name: 'MatriceRete' }).exists()).toBe(true)
    expect(wrapper.find('.matrice').text()).toContain('Le 3 persone più collegate su 3')
    expect(wrapper.find('select[aria-label="Ordine della matrice"]').exists()).toBe(false)     // l'ordine si sceglie nell'avanzata
    await wrapper.find('.matrice tbody button').trigger('click')
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Manfredi di Svevia')
    await domanda(wrapper, 'Chi sta al centro').trigger('click')                          // la matrice non è più ammessa
    expect(wrapper.findComponent({ name: 'MatriceRete' }).exists()).toBe(false)
    expect(grafo().exists()).toBe(true)
    // un luogo dalla lettura di «Luoghi»
    await domanda(wrapper, 'Quali luoghi contano').trigger('click')
    expect(wrapper.find('.viste button[aria-selected=true]').attributes('aria-label')).toMatch(/^Grafo e mappa/)
    await wrapper.find('.riquadro-lettura .primi button').trigger('click')
    expect(wrapper.find('.riquadro-lettura h2.luogo').text()).toBe('Lucera')
  })

  it('REQ-ANA-36 nell\'avanzata «Ponti» propone il suo disegno, le schede dell\'analisi e il ruolo del nodo scelto; poi torna tutto', async () => {
    // Manfredi (11) al centro con cinque vicini; Galvano (12) porta a Lucera (21), di un altro gruppo
    const nodes = [11, 12, 21, 31, 32, 33, 34].map(i => [i, i === 11 ? 'Manfredi' : i === 12 ? 'Galvano' : i === 21 ? 'Lucera' : `N${i}`, 1, 'person', 0])
    const edges = [[11, 12, 1], [11, 31, 1], [11, 32, 1], [11, 33, 1], [11, 34, 1], [12, 21, 1]]
    const measures = Object.fromEntries(nodes.map(([i]) => [String(i), { grado: 1, forza: 1, betweenness: 0, comunita: i === 21 ? 1 : 0 }]))
    simulaApi(api as never, risposte(() => ({ ...d.esplorazione(), nodes, edges, measures })))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?modo=avanzata')
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
    expect(grafo().props('colorBy')).toBe('comunita')
    await domanda(wrapper, 'Chi fa da ponte').trigger('click')
    expect([grafo().props('sizeBy'), grafo().props('colorBy')]).toEqual(['ponte', 'ponti'])
    expect(grafo().props('ponti')).toMatchObject({ centri: [11], primi: [12] })
    grafo().vm.$emit('select', '12')
    await flushPromises()
    expect(wrapper.find('.ruolo-ponte').text()).toBe('Fa da ponte: 2 gruppi · a un passo da Manfredi.')
    await wrapper.find('.schede button[title^="Statistiche"]').trigger('click')
    expect(wrapper.find('ol.ponti-gruppi').text()).toContain('Galvano')
    await wrapper.find('.viste button[aria-label^="Analisi"]').trigger('click')
    expect(wrapper.find('.card.ponti-gruppi li').text()).toBe('Galvano 2 gruppi · a un passo da Manfredi')
    expect(wrapper.find('.card.porte-centro li').text()).toMatch(/^Galvano\s+1 nodo solo da qui$/)
    await wrapper.find('.viste button[aria-label^="Grafo:"]').trigger('click')
    await domanda(wrapper, 'Chi sta al centro').trigger('click')
    expect([grafo().props('sizeBy'), grafo().props('colorBy')]).toEqual(['forza', 'comunita'])
  })

  it('REQ-UI-33 su uno schermo grande il banco è alto quanto la finestra, con le domande sopra il grafo', async () => {
    const togli = vi.fn()
    vi.stubGlobal('matchMedia', vi.fn((q: string) => ({ matches: q.includes('min-height'), addEventListener: vi.fn(), removeEventListener: togli })))
    try {
      simulaApi(api as never, risposte())
      const { wrapper } = await monta(EsploraView, {}, '/esplora')
      const banco = wrapper.find('.banco')
      expect(banco.classes()).toContain('a-schermo')
      expect(banco.attributes('style')).toMatch(/height: \d+px/)                     // l'altezza della finestra sotto la testata
      expect(wrapper.find('.lavoro .comandi .domande').exists()).toBe(true)            // le domande, sopra il grafo
      expect(wrapper.find('.testata .domande').exists()).toBe(false)
      expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('riempi')).toBe(true)
      wrapper.unmount()
      expect(togli).toHaveBeenCalled()
    } finally {
      vi.unstubAllGlobals()
    }
    // su uno schermo piccolo la pagina scorre come prima
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    expect(wrapper.find('.banco').classes()).not.toContain('a-schermo')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('riempi')).toBe(false)
  })

  it('REQ-UI-42 filtri attivi e comandi del disegno sotto il grafo; note a richiesta; pannelli che si chiudono; tutta pagina', async () => {
    vi.stubGlobal('matchMedia', vi.fn((q: string) => ({ matches: !q.includes('max-width'), addEventListener: vi.fn(), removeEventListener: vi.fn() })))
    try {
      simulaApi(api as never, risposte(() => d.esplorazione({ esclusi: { documenti_non_datati: 3, documenti_fuori_periodo: 1, periodo: true } })))
      const { wrapper } = await monta(EsploraView, {}, '/esplora?modo=avanzata&dal=1250')
      expect(wrapper.find('.testata .etichette').exists()).toBe(false)
      expect(wrapper.find('.piede .etichette').text()).toContain('1250–…')
      expect(wrapper.find('.piede .riga-disegno select').exists()).toBe(true)
      const nota = wrapper.find('.apri-note')
      const visibile = () => (wrapper.find('.sintesi').element as HTMLElement).style.display !== 'none'
      expect(nota.text()).toMatch(/note? sulla rete/)
      expect(visibile()).toBe(false)
      await nota.trigger('click')
      expect(visibile()).toBe(true)
      expect(wrapper.find('.sintesi').text()).toContain('Esclusi 3 documenti senza data')
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); await flushPromises()
      expect(visibile()).toBe(false)
      // la lettura si chiude e si riapre
      await wrapper.find('button[aria-label="Chiudi la lettura"]').trigger('click')
      expect(wrapper.find('.riquadro-lettura .corpo').exists()).toBe(false)
      await wrapper.find('button[aria-label="Apri la lettura"]').trigger('click')
      // tutta pagina: i pannelli partono chiusi e all'uscita tornano com'erano
      await wrapper.find('button[aria-label^="Tutta pagina"]').trigger('click'); await flushPromises()
      expect(wrapper.find('.esplora').classes()).toContain('pagina')
      expect(wrapper.find('.banco').classes()).toEqual(expect.arrayContaining(['chiuso', 'senza-lettura', 'a-schermo']))
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); await flushPromises()
      expect(wrapper.find('.esplora').classes()).not.toContain('pagina')
      expect(wrapper.find('.riquadro-lettura .corpo').exists()).toBe(true)
      expect(document.documentElement.style.overflow).toBe('')
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('REQ-CMP-01 REQ-UI-13 REQ-UI-16 interruttore delle modalità: dice che cosa aggiunge o toglie e conserva ciò che si guarda', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?persona=11')
    await bottone(wrapper, 'Avanzata').trigger('click')
    await flushPromises()
    expect(wrapper.find('.nota-modo').text()).toContain('Modalità avanzata: in più la scelta della misura')
    expect(router.currentRoute.value.query).toEqual({ persona: '11', modo: 'avanzata' })
    expect(wrapper.findAll('.schede button').map(b => b.text())).toEqual(['Lettura', 'Selezione', 'Misure', 'Livelli'])
    expect(wrapper.find('.viste button[aria-label="Analisi: in evidenza e misure per nodo"]').exists()).toBe(true)        // l'analisi è una vista dell'avanzata
    await bottone(wrapper, 'Misure').trigger('click')
    expect(wrapper.find('.primi-misure').text()).toContain('Manfredi di Svevia')
    await wrapper.find('.primi-misure button').trigger('click')
    expect(wrapper.find('.misure-nodo').exists()).toBe(true)
    await bottone(wrapper, 'Misure').trigger('click')
    await bottone(wrapper, 'Base').trigger('click')
    await flushPromises()
    expect(wrapper.find('.nota-modo').text()).toContain('Modalità base: tolte')
    expect(wrapper.findAll('.schede button').map(b => b.text())).toEqual(['Lettura', 'Selezione'])
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Chi sta al centro')                   // la scheda Misure non c'è più
    expect(router.currentRoute.value.query).toEqual({ persona: '11' })
    expect(wrapper.find('.etichette').text()).toContain('intorno a Manfredi')             // la rete resta
    await wrapper.find('button[aria-label="Chiudi l\'avviso"]').trigger('click')
    expect(wrapper.find('.nota-modo').exists()).toBe(false)
    await bottone(wrapper, 'Base').trigger('click')                                       // già in base: nulla
    expect(wrapper.find('.nota-modo').exists()).toBe(false)
    // dalla base si arriva all'avanzata anche dal rimando nei filtri
    await wrapper.find('.altro a').trigger('click')
    expect(wrapper.find('.modo button[aria-pressed=true]').text()).toBe('Avanzata')
  })

  it('REQ-UI-12 le domande in un selettore a segmenti: nome breve, domanda intera, frecce da tastiera, come leggere il disegno', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora')
    const voci = wrapper.findAll('.scelta-domanda [role=radio]')
    expect(wrapper.find('.scelta-domanda [role=radiogroup]').attributes('aria-labelledby')).toBe('domanda-titolo')
    expect(voci.map(v => v.text())).toEqual(['Centro: Chi sta al centro', 'Ponti: Chi fa da ponte', 'Gruppi: Quali gruppi',
      'Relazioni: Che relazioni dichiarano le fonti', 'Tempo: Che cosa cambia nel tempo', 'Luoghi: Quali luoghi contano'])
    expect(voci.map(v => v.attributes('tabindex'))).toEqual(['0', '-1', '-1', '-1', '-1', '-1'])   // un solo punto di Tab
    expect(wrapper.find('.guida-domanda').text()).toBe('Nodi più grandi: più legami. In rosso i primi tre.')
    await voci[0].trigger('keydown', { key: 'ArrowRight' })
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ domanda: 'ponte' })
    expect(wrapper.find('.scelta-domanda [aria-checked=true]').text()).toMatch(/^Ponti/)
    await voci[1].trigger('keydown', { key: 'End' })
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Quali luoghi contano')
    await voci[5].trigger('keydown', { key: 'ArrowRight' })                           // dall'ultima si torna alla prima
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Chi sta al centro')
    await voci[0].trigger('keydown', { key: 'ArrowLeft' })
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Quali luoghi contano')
    await voci[5].trigger('keydown', { key: 'Home' })
    await voci[0].trigger('keydown', { key: 'a' })                                    // gli altri tasti non cambiano nulla
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Chi sta al centro')
    await bottone(wrapper, 'Avanzata').trigger('click')                              // nell'avanzata dimensione e colore li sceglie chi guarda
    expect(wrapper.find('.guida-domanda').exists()).toBe(false)
  })

  /** Esplora con i livelli (REQ-ANA-15): il server risponde con i livelli disponibili e, se accesi, gli archi per livello. */
  const LIVELLI = [
    { codice: 'parentela', etichetta: 'parentela e matrimonio', coppie: 2, motivo: '' },
    { codice: 'feudale', etichetta: 'feudale', coppie: 1, motivo: '' },
    { codice: 'economico', etichetta: 'economico', coppie: 0, motivo: 'Nessuna relazione di questo livello nelle fonti scelte: le relazioni lette dalle formule entrano dopo la revisione.' },
    { codice: 'politico', etichetta: 'politico', coppie: 0, motivo: 'Nessuna relazione di questo livello nelle fonti scelte: le relazioni lette dalle formule entrano dopo la revisione.' },
  ]
  const FRATELLI = { a: 11, b: 12, strati: { copresenza: 3, parentela: 1 }, tipi: ['fratello-di'], origini: { fonte: 1 }, certezze: ['high'], validato: true }
  const SIGNORE = { a: 12, b: 21, strati: { feudale: 1 }, tipi: ['signore-di'], origini: { modulo: 1 }, certezze: [], validato: false }
  function conLivelli(p: Record<string, string>, livelli = LIVELLI) {
    const accesi = (p.livelli ?? '').split(',').filter(Boolean)
    const copresenza = p.copresenza !== '0'
    const pesi = Object.fromEntries((p.pesi ?? '').split(',').filter(Boolean).map(x => x.split(':')).map(([k, v]) => [k, Number(v)]))
    const stato = { accesi, copresenza, pesi, disponibili: livelli.map(l => ({ ...l, acceso: accesi.includes(l.codice) })), avvertenze: [] as string[] }
    if (!accesi.length) return d.esplorazione({ livelli: stato })
    const archi = [FRATELLI, SIGNORE].filter(l => Object.keys(l.strati).some(k => accesi.includes(k)))
    if (copresenza) stato.avvertenze.push('La co-presenza è accesa insieme a «parentela e matrimonio»: può nascondere la loro struttura.')
    const edges: [number, number, number][] = [
      ...(copresenza ? [[11, 21, 1] as [number, number, number]] : []),
      [11, 12, (copresenza ? 3 : 0) + (accesi.includes('parentela') ? pesi.parentela ?? 1 : 0)],
      ...(accesi.includes('feudale') ? [[12, 21, 1] as [number, number, number]] : []),
    ]
    return d.esplorazione({ livelli: stato, strati: { archi, totale: archi.length }, edges: edges.filter(e => e[2] > 0), sha256: `${accesi.join()}${copresenza}`.padEnd(64, '0') })
  }

  it('REQ-UI-63 «Relazioni»: grandezza e rosso dalle relazioni dichiarate; lasciandola si spengono i livelli che ha acceso, non quelli scelti a mano', async () => {
    simulaApi(api as never, { ...risposte(conLivelli), 'livelli/': { livelli: [], tipi: [] } })
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?mostra=grafo', { GraphCanvas: false })
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' }), indirizzo = () => router.currentRoute.value.query
    await domanda(wrapper, 'Che relazioni dichiarano le fonti').trigger('click')
    await attendi()
    expect(indirizzo().livelli).toBe('feudale,parentela')
    expect([...grafo().props('valori')]).toEqual([[11, 1], [12, 2], [21, 1]])                 // Galvano ha due relazioni dichiarate
    expect(grafo().props('primi')[0]).toBe(12)
    expect(wrapper.find('.guida-domanda').text()).toMatch(/^Nodi più grandi: più relazioni dichiarate/)
    await domanda(wrapper, 'Chi sta al centro').trigger('click')
    await attendi()
    expect(indirizzo()).toEqual({ mostra: 'grafo' })
    expect(grafo().props('valori')).toBeNull()
    // cambiati dalla legenda sono una scelta di chi guarda, e restano
    await domanda(wrapper, 'Che relazioni dichiarano le fonti').trigger('click')
    await attendi()
    await wrapper.findAll('.livelli-legenda .livello')[2].trigger('click')
    await attendi()
    await domanda(wrapper, 'Chi sta al centro').trigger('click')
    await attendi()
    expect(indirizzo().livelli).toBe('parentela')
    // nell'avanzata la grandezza la sceglie chi guarda, e la guida parla solo dei legami
    await domanda(wrapper, 'Che relazioni dichiarano le fonti').trigger('click')
    await bottone(wrapper, 'Avanzata').trigger('click')
    await attendi()
    expect(grafo().props('valori')).toBeNull()
    expect(wrapper.find('.guida-domanda').text()).toMatch(/^Archi colorati/)
  })

  it('REQ-UI-63 «Tempo»: chi sta al centro periodo per periodo, in rosso nel grafo; un periodo si apre sulla linea del tempo', async () => {
    const p = (dal: number, al: number, primi: [number, string, number][]) => ({ dal, al, anni: al - dal + 1, atti: 9, persone_per_atto: 2, tipi: { charta: 9 },
      fondi: [], nodi: 3, legami: 2, primi: primi.map(([id, label, grado]) => ({ id, label, grado })) })
    const documentazione = { insieme: p(1250, 1270, []), periodi: [p(1250, 1259, [[11, 'Manfredi di Svevia', 2]]), p(1260, 1270, [[12, 'Galvano Lancia', 3], [11, 'Manfredi di Svevia', 1]])],
      confronti: [], concentrazione: null, non_datati: 0, senza_archivio: 0, soglie: { nido: .8, simile: .3, minimo_atti: 5 } }
    simulaApi(api as never, { ...risposte(() => d.esplorazione()), 'esplora/documentazione/': documentazione })
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?domanda=tempo')       // un indirizzo già salvato si apre ancora
    await attendi()
    const righe = () => wrapper.findAll('.centri-periodo dd').map(x => x.text().replace(/\s+/g, ' '))
    expect(wrapper.findAll('.centri-periodo dt').map(x => x.text())).toEqual(['1250–1259', '1260–1270'])
    expect(righe()).toEqual(['Manfredi di Svevia', 'Galvano Lancia entra, Manfredi di Svevia'])
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('primi')).toEqual([11, 12])
    expect(wrapper.find('.riquadro-lettura').text()).not.toContain('Chi sta al centro nel periodo mostrato')   // sarebbe l'elenco di «Centro»
    await wrapper.findAll('.centri-periodo dt button')[1].trigger('click')
    await attendi()
    expect(router.currentRoute.value.query).toEqual({ domanda: 'tempo', dal: '1260', al: '1270' })
    await wrapper.find('.centri-periodo dd button').trigger('click')
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Manfredi di Svevia')
  })

  it('REQ-MOD-05 un livello acceso si restringe a un tipo di relazione dalla legenda, e la scelta si vede tra i filtri', async () => {
    const t = (codice: string, etichetta: string, profondita: number, coppie: number) => ({ codice, etichetta, padre: null, profondita, generale: profondita < 2, coppie })
    const conTipi = LIVELLI.map(l => l.codice === 'parentela'
      ? { ...l, tipi: [t('parente-di', 'parente di', 0, 2), t('consanguineo-di', 'parente di sangue di', 1, 1), t('fratello-di', 'fratello o sorella di', 2, 1), t('unito-per-matrimonio', 'legato per matrimonio a', 1, 1)] }
      : { ...l, tipi: l.coppie ? [t('signore-di', 'è signore di', 0, 1)] : [] })
    const risposta = (p: Record<string, string>) => {
      const r = conLivelli(p, conTipi)
      return { ...r, livelli: { ...r.livelli!, relazioni: Object.fromEntries((p.relazioni ?? '').split(',').filter(Boolean).map(x => x.split(':'))) } }
    }
    simulaApi(api as never, { ...risposte(risposta), 'livelli/': { livelli: [], tipi: [] } })
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?livelli=feudale,parentela', { GraphCanvas: false })
    const tendine = () => wrapper.findAll('.livelli-legenda select.tipi-livello')
    const filtri = () => wrapper.findAll('.etichette li').map(l => l.find('span').text())
    expect(tendine()).toHaveLength(1)                                              // un livello con un tipo solo non ha che scegliere
    expect(tendine()[0].findAll('option').map(o => o.element.textContent)).toEqual(
      ['tutte le relazioni', 'parente di · 2', '\u2003parente di sangue di · 1', '\u2003\u2003fratello o sorella di · 1', '\u2003legato per matrimonio a · 1'])
    await tendine()[0].setValue('consanguineo-di')
    await attendi()
    expect(router.currentRoute.value.query.relazioni).toBe('parentela:consanguineo-di')
    expect(chiamate().at(-1)).toMatchObject({ livelli: 'feudale,parentela', relazioni: 'parentela:consanguineo-di' })
    expect(filtri()).toContain('con parentela e matrimonio (parente di sangue di), feudale')
    expect(wrapper.findAll('.livelli-legenda .livello')[1].text()).toMatch(/1$/)   // il numero segue la scelta
    // spento il livello, la restrizione se ne va con lui
    await wrapper.findAll('.livelli-legenda .livello')[1].trigger('click')
    await attendi()
    expect(router.currentRoute.value.query.relazioni).toBeUndefined()
    await wrapper.findAll('.livelli-legenda .livello')[1].trigger('click')
    await attendi()
    expect((tendine()[0].element as HTMLSelectElement).value).toBe('')
  })

  it('REQ-ANA-15 REQ-ANA-16 REQ-UI-12 «Relazioni»: i livelli si accendono sul grafo, con colore, legenda e lettura che li confronta con la co-presenza', async () => {
    const esplora = vi.fn(conLivelli)
    simulaApi(api as never, { ...risposte(esplora), 'livelli/': { livelli: [], tipi: [{ codice: 'fratello-di', etichetta: 'fratello di' }, { codice: 'signore-di', etichetta: 'signore di' }] } })
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?portale=Textor', { GraphCanvas: false })
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
    const legenda = () => wrapper.find('.livelli-legenda')
    // senza livelli: la sola co-presenza; la legenda offre i livelli con relazioni e dice perché gli altri sono spenti
    expect(grafo().props('relazioni')).toBeNull()
    expect(legenda().findAll('li').map(l => l.text().replace(/\s+/g, ' ').trim())).toEqual(['citati nella stessa frase', 'parentela e matrimonio 2', 'feudale 1'])
    expect(legenda().find('.livello').attributes('disabled')).toBeDefined()   // la co-presenza si spegne solo con un livello acceso
    expect(legenda().find('.spento').text()).toBe('economico, politico: Nessuna relazione di questo livello nelle fonti scelte: le relazioni lette dalle formule entrano dopo la revisione.')
    // la domanda accende i livelli con relazioni: nuova rete, misure ricalcolate dal server
    await domanda(wrapper, 'Che relazioni dichiarano le fonti').trigger('click')
    await attendi()
    expect(router.currentRoute.value.query).toMatchObject({ portale: 'Textor', domanda: 'legami', livelli: 'feudale,parentela' })
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', livelli: 'feudale,parentela' })
    expect(grafo().props('relazioni')).toEqual([{ a: 11, b: 12, colore: expect.any(String), inferita: false }, { a: 12, b: 21, colore: expect.any(String), inferita: true }])
    const [p, f] = grafo().props('relazioni') as { colore: string }[]
    expect(p.colore).not.toBe(f.colore)
    expect(grafo().props('fissa')).toBe(true)                                         // cambiano solo i livelli: la figura resta
    expect(grafo().props('accesi')).toEqual([11, 12, 21])
    const testo = wrapper.find('.riquadro-lettura').text()
    expect(testo).toContain('Le fonti dichiarano 2 relazioni tra 3 persone della rete: 1 parentela e matrimonio, 1 feudale. Un\'altra lega persone o luoghi non disegnati.')
    expect(testo).toContain('1 su 2 (50%) compaiono anche nella stessa frase; l\'altra è legata senza essere citata insieme')
    expect(wrapper.findAll('.riquadro-lettura .primi li').map(l => l.text())[0]).toMatch(/^Galvano Lancia\s*2 relazioni: parentela e matrimonio, feudale$/)
    expect(wrapper.find('.avvertenza-livelli').text()).toContain('può nascondere la loro struttura')
    expect(legenda().text()).toContain('Colore più tenue: relazione inferita, da rivedere')
    expect(wrapper.findAll('.etichette li').map(l => l.find('span').text())).toContain('con parentela e matrimonio, feudale')
    // spento un livello dalla legenda
    await legenda().findAll('.livello')[2].trigger('click')
    await attendi()
    expect(router.currentRoute.value.query.livelli).toBe('parentela')
    expect(grafo().props('relazioni')).toEqual([{ a: 11, b: 12, colore: p.colore, inferita: false }])   // il colore del livello resta il suo
    // spenta la co-presenza: la rete delle sole relazioni
    await legenda().find('.livello').trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', livelli: 'parentela', copresenza: '0' })
    expect(wrapper.find('.riquadro-lettura').text()).toContain('La co-presenza è spenta: la rete e le sue misure seguono solo le relazioni dichiarate.')
    expect(wrapper.findAll('.etichette li').map(l => l.find('span').text())).toContain('con parentela e matrimonio, senza co-presenza')
    expect(wrapper.find('.avvertenza-livelli').exists()).toBe(false)
    // nella modalità avanzata il peso di ogni livello acceso
    await legenda().find('.livello').trigger('click')
    await bottone(wrapper, 'Avanzata').trigger('click')
    await attendi()
    expect(legenda().findAll('input.peso').map(i => i.attributes('aria-label'))).toEqual(['Peso della co-presenza', 'Peso del livello parentela e matrimonio'])
    await legenda().find('input[aria-label="Peso del livello parentela e matrimonio"]').setValue('2.5')
    await legenda().find('input[aria-label="Peso del livello parentela e matrimonio"]').trigger('change')
    await legenda().find('input[aria-label="Peso della co-presenza"]').setValue('0')   // un peso nullo non vale
    await legenda().find('input[aria-label="Peso della co-presenza"]').trigger('change')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor', livelli: 'parentela', pesi: 'parentela:2.5' })
    expect(legenda().find('.nota').text()).toContain('il legame pesa la somma dei livelli per il loro peso')
    // la chip toglie tutti i livelli; la rete torna quella del testo
    await wrapper.find('.etichette button[aria-label="Spegni i livelli delle relazioni"]').trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ portale: 'Textor' })
    expect(grafo().props('relazioni')).toBeNull()
    expect(wrapper.find('.riquadro-lettura').text()).toContain('Nessun livello delle relazioni è acceso')
  })

  it('REQ-UI-43 la legenda dei legami sta sul disegno della rete, come sulla mappa: aperta con la sola rete, chiusa accanto alla mappa', async () => {
    simulaApi(api as never, risposte(conLivelli))
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?mostra=grafo', { GraphCanvas: false })
    const legenda = () => wrapper.find('.riquadro-grafo .livelli-legenda')
    const testa = () => legenda().find('.testa')
    expect(wrapper.findAll('.livelli-legenda')).toHaveLength(1)                          // non più tra i filtri
    expect(testa().attributes('aria-expanded')).toBe('true')
    expect(testa().text().replace(/\s+/g, ' ')).toBe('▾Legami 1 di 3')
    await legenda().findAll('.livello')[1].trigger('click')
    await attendi()
    expect(router.currentRoute.value.query.livelli).toBe('parentela')
    expect(legenda().findAll('.livello').map(b => b.attributes('aria-pressed'))).toEqual(['true', 'true', 'false'])
    expect(testa().text()).toContain('2 di 3')
    await router.push('/esplora?livelli=parentela&mostra=insieme'); await attendi()
    expect(testa().attributes('aria-expanded')).toBe('false')
    await testa().trigger('click')
    expect(testa().attributes('aria-expanded')).toBe('true')
  })

  it('REQ-ANA-15 REQ-ANA-16 «Relazioni» senza relazioni nelle fonti scelte e con relazioni fuori dalla rete disegnata', async () => {
    const vuoti = LIVELLI.map(l => ({ ...l, coppie: 0, motivo: 'Nessuna relazione di questo livello nelle fonti scelte.' }))
    simulaApi(api as never, risposte(p => p.unita === 'paragraph'
      ? { ...conLivelli(p, [{ ...LIVELLI[0], coppie: 1 }]), strati: { archi: [{ ...FRATELLI, a: 98, b: 99 }], totale: 1 } }
      : { ...conLivelli(p, vuoti), strati: { archi: [], totale: 0 }, edges: d.rete.edges }))
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?domanda=legami', { GraphCanvas: false })
    const lettura = () => wrapper.find('.riquadro-lettura').text()
    await domanda(wrapper, 'Che relazioni dichiarano le fonti').trigger('click')       // nessun livello con relazioni: nulla da accendere
    await attendi()
    expect(router.currentRoute.value.query.livelli).toBeUndefined()
    expect(lettura()).toContain('Nessun livello delle relazioni è acceso')
    expect(wrapper.findAll('.livelli-legenda li')).toHaveLength(1)                       // solo la co-presenza
    expect(wrapper.find('.livelli-legenda .spento').text()).toContain('parentela e matrimonio, feudale, economico, politico: Nessuna relazione')
    await router.push('/esplora?domanda=legami&livelli=parentela')                         // acceso dall'indirizzo, ma vuoto
    await attendi()
    expect(lettura()).toContain('Le fonti dell\'ambito non dichiarano relazioni (parentele, uffici, signorie) già riviste nei livelli accesi')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('accesi')).toBeNull()
    await router.push('/esplora?domanda=legami&livelli=parentela&unita=paragraph')
    await attendi()
    expect(lettura()).toContain('Nell\'ambito c\'è 1 relazione dichiarata, ma nessuna tra le persone disegnate: lega persone o luoghi che questa rete non mostra.')
  })

  it('REQ-ANA-17 un clic su un legame: tipi, livelli, origine, certezza e i passi che lo provano', async () => {
    const passi = vi.fn((_p: Record<string, string>) => ({ a: 11, b: 12, unita: 'sentence', totale: 3, passi: [
      { segmento: 7, testo: 'Manfredus et Galvanus frater eius', documento: 'Historia, 12', documento_id: 4, versione: 7, fonte: 'Pseudo-Iamsilla' }] }))
    const prove = vi.fn((_p: Record<string, string>) => d.page([{ id: 1, segment: 1, soggetto: { id: 11, label: 'Manfredi di Svevia', kind: 'person' },
      oggetto: { id: 12, label: 'Galvano Lancia', kind: 'person' }, tipo: 'fratello-di', tipo_etichetta: 'fratello di', livelli: ['parentela'], fonte: 'Pseudo-Iamsilla',
      documento: 'Historia, 12', documento_id: 4, versione: 7, origine: 'fonte', provenance: 'edition', resp: '', cert: 'high', status: 'convalidato', nota: '',
      decisa_da: null, decisa_il: null, contesto: 'Galvanus frater eius' }]))
    simulaApi(api as never, { ...risposte(conLivelli), 'livelli/': { livelli: [], tipi: [{ codice: 'fratello-di', etichetta: 'fratello di' }] },
      'esplora/legame/': passi, 'esplora/relazioni/': prove })
    const { wrapper } = await monta(EsploraView, {}, '/esplora?portale=Textor&persona=11&livelli=feudale,parentela')
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
    grafo().vm.$emit('selectEdge', 12, 11)
    await flushPromises()
    expect(grafo().props('legame')).toEqual([11, 12])
    expect(grafo().props('accesi')).toEqual([11, 12])
    const pannello = () => wrapper.find('.riquadro-lettura')
    expect(pannello().find('h2').text().replace(/\s+/g, ' ')).toBe('Manfredi di Svevia — Galvano Lancia')
    expect(pannello().text()).toContain('Peso del legame nella rete: 4, somma dei livelli.')
    expect(pannello().findAll('.strati-legame li').map(l => l.text().replace(/\s+/g, ' ').trim())).toEqual([
      'co-presenza: citati insieme in 3 frasi', 'parentela e matrimonio: 1 attestazione'])
    expect(pannello().findAll('.prove-legame dt, .prove-legame dd').map(x => x.text())).toEqual(['Tipi', 'fratello di', 'Origine', 'dichiarata dalla fonte', 'Certezza', 'alta'])
    expect(passi).toHaveBeenCalledWith({ portale: 'Textor', a: '11', b: '12' })          // l'ambito, senza persona né livelli
    expect(prove).toHaveBeenCalledWith({ entita: '11', con: '12' })
    expect(pannello().findAll('.passi-legame .passo').map(x => x.text())).toEqual(['«Galvanus frater eius»', '«Manfredus et Galvanus frater eius»'])
    expect(pannello().find('.passi-legame a').attributes('href')).toContain('documento=4')
    expect(pannello().text()).toContain('E altri 2 passi.')
    // un legame che il testo non vede: inferito, mai citati insieme, nessun passo da cercare
    passi.mockClear()
    grafo().vm.$emit('selectEdge', 12, 21)
    await flushPromises()
    expect(pannello().find('.prove-legame').text()).toContain('dalle formule (inferenza) · inferita, da rivedere')
    expect(pannello().find('.avviso-blu').text()).toContain('Mai citati insieme nella stessa frase')
    expect(passi).not.toHaveBeenCalled()
    // un clic su un nome sceglie la scheda; lo sfondo toglie la scelta
    await pannello().find('h2 button').trigger('click')
    expect(grafo().props('selected')).toBe('12')
    expect(grafo().props('legame')).toBeNull()
    grafo().vm.$emit('selectEdge', 11, 12)
    await flushPromises()
    grafo().vm.$emit('deselect')
    await flushPromises()
    expect(grafo().props('legame')).toBeNull()
    expect(wrapper.find('.schede [aria-selected=true]').text()).toBe('Lettura')
  })

  it('REQ-ANA-16 REQ-ANA-17 REQ-UI-12 Selezione: il profilo per livello della scheda scelta, con i passi; un clic sullo sfondo toglie la scelta', async () => {
    const rel = (id: number, soggetto: [number, string, string], oggetto: [number, string, string], tipo: string, status: string, origine = 'fonte', livelli = ['parentela'], contesto = '') => ({
      id, segment: 1, soggetto: { id: soggetto[0], label: soggetto[1], kind: soggetto[2] }, oggetto: { id: oggetto[0], label: oggetto[1], kind: oggetto[2] },
      tipo, tipo_etichetta: tipo.replace('-', ' '), livelli, fonte: 'Pseudo-Iamsilla', documento: 'd', documento_id: 4, versione: 7, origine, provenance: 'edition', resp: '', cert: 'high',
      status, nota: '', decisa_da: null, decisa_il: null, contesto })
    const relazioni = vi.fn((p: Record<string, string>) => p.entita === '11' ? d.page([
      rel(1, [11, 'Manfredi di Svevia', 'person'], [12, 'Galvano Lancia', 'person'], 'fratello-di', 'convalidato', 'fonte', ['parentela'], 'Galvanus frater eius'),
      rel(2, [13, 'Federico II', 'person'], [11, 'Manfredi di Svevia', 'person'], 'padre-di', 'non verificato', 'modulo'),
      rel(3, [11, 'Manfredi di Svevia', 'person'], [30, 'Casa sveva', 'group'], 'membro-di', 'corretto', 'fonte', []),
      rel(4, [11, 'Manfredi di Svevia', 'person'], [21, 'Lucera', 'place'], 'signore-di', 'rifiutato', 'fonte', ['feudale']),
    ]) : d.page([]))
    simulaApi(api as never, { ...risposte(conLivelli), 'esplora/relazioni/': relazioni })
    const { wrapper } = await monta(EsploraView, {}, '/esplora?livelli=parentela')
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
    grafo().vm.$emit('deselect')                                                      // niente di scelto: nulla cambia
    await flushPromises()
    expect(wrapper.find('.schede [aria-selected=true]').text()).toBe('Lettura')
    grafo().vm.$emit('select', '11')
    await flushPromises()
    expect(relazioni).toHaveBeenCalledWith({ entita: '11' })
    const profilo = () => wrapper.find('.profilo-livelli')
    expect(profilo().findAll('h3').map(h => h.text())).toEqual(['parentela e matrimonio', 'altre relazioni · spento nel grafo'])
    const righe = profilo().findAll('li')
    expect(righe.map(r => r.text().replace(/\s+/g, ' ').trim())).toEqual([
      'Manfredi fratello di Galvano Lancia · dichiarata dalla fonte, convalidata«Galvanus frater eius»Pseudo-Iamsilla',
      'Federico II padre di Manfredi · dalle formule (inferenza), da rivedereinferita',
      'Manfredi membro di Casa sveva · dichiarata dalla fonte, corretta',
    ])                                                                               // la rifiutata non c'è
    expect(righe[0].find('a').attributes('href')).toContain('/lettore/7?documento=4')  // il passo nel lettore
    expect(righe[2].find('a').exists()).toBe(true)                                   // un gruppo non disegnato: la sua scheda
    expect(wrapper.find('.riquadro-lettura').text()).toContain('Compare nella stessa frase con 2 persone')   // il testo, non le relazioni
    await righe[0].find('button').trigger('click')                                   // nel grafo: lo si sceglie
    await flushPromises()
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Galvano Lancia')
    grafo().vm.$emit('select', '11')
    await flushPromises()
    await profilo().findAll('li')[1].find('button').trigger('click')                // non disegnato: la rete intorno a lui
    await flushPromises()
    expect(wrapper.findAll('.etichette li.persona').map(l => l.find('span').text())).toEqual(['intorno a Federico II'])
    // un clic sullo sfondo: via la scelta, si torna alla lettura
    grafo().vm.$emit('select', '12')
    await flushPromises()
    grafo().vm.$emit('deselect')
    await flushPromises()
    expect(grafo().props('selected')).toBeNull()
    expect(wrapper.find('.schede [aria-selected=true]').text()).toBe('Lettura')
  })

  it('REQ-NF-14 visitatore di un portale riservato con Esplora pubblica: niente reti salvate, schede, lettore né decisioni', async () => {
    sessione.value = { autenticato: false, utente: null, amministratore: false, accesso_riservato: true, sezioni_pubbliche: ['esplora'] }
    try {
      const passi = () => ({ a: 11, b: 12, unita: 'sentence', totale: 1, passi: [
        { segmento: 7, testo: 'Manfredus et Galvanus', documento: 'Historia, 12', documento_id: 4, versione: 7, fonte: 'Pseudo-Iamsilla' }] })
      const prove = () => d.page([{ id: 1, segment: 1, soggetto: { id: 11, label: 'Manfredi di Svevia', kind: 'person' },
        oggetto: { id: 30, label: 'Casa sveva', kind: 'group' }, tipo: 'membro-di', tipo_etichetta: 'membro di', livelli: [], fonte: 'Pseudo-Iamsilla',
        documento: 'Historia, 12', documento_id: 4, versione: 7, origine: 'fonte', provenance: 'edition', cert: 'high', status: 'convalidato',
        contesto: 'Galvanus frater eius' }])
      simulaApi(api as never, { ...risposte(conLivelli), 'esplora/legame/': passi, 'esplora/relazioni/': prove })
      const { wrapper } = await monta(EsploraView, {}, '/esplora?modo=avanzata&livelli=parentela')
      await flushPromises()
      const chieste = get.mock.calls.map(c => c[0] as string)
      expect(chieste).not.toContain('reti/')
      expect(chieste).not.toContain('versioni/')
      expect(chieste).not.toContain('decisioni/')
      expect(chieste.filter(c => !c.startsWith('esplora/') && !['livelli/', 'multilivello/', 'sessione/', 'progetto/'].includes(c))).toEqual([])
      expect(wrapper.text()).not.toContain('Reti salvate')
      const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
      grafo().vm.$emit('select', '11')
      await flushPromises()
      const lettura = () => wrapper.find('.riquadro-lettura')
      expect(lettura().text()).not.toContain('Apri la scheda')
      expect(lettura().find('.profilo-livelli').text()).toContain('Casa sveva')            // il gruppo resta nominato…
      expect(lettura().findAll('a').filter(x => /\/(schede|lettore)\//.test(x.attributes('href') ?? ''))).toEqual([])  // …senza collegamenti
      grafo().vm.$emit('selectEdge', 12, 11)
      await flushPromises()
      expect(lettura().find('.passi-legame .passo').exists()).toBe(true)                    // i passi si leggono…
      expect(lettura().find('.passi-legame a').exists()).toBe(false)                         // …ma il lettore non si apre
      expect(lettura().find('.passi-legame .apri').text()).toContain('Pseudo-Iamsilla')
    } finally { azzeraSessione() }
  })

  it('REQ-UI-56 rete e mappa affiancate di norma; la vista scelta resta nell\'indirizzo; nella base si riposizionano i nodi', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora', { GraphCanvas: false })
    const viste = () => ['GraphCanvas', 'PlacesMap'].map(name => wrapper.findComponent({ name }).exists())
    expect(viste()).toEqual([true, true])
    expect(wrapper.find('.modo button[aria-pressed=true]').text()).toBe('Base')
    expect(wrapper.findAll('.disposizioni button').map(b => b.text())).toEqual(['Forze', 'Da capo', 'Cerchio', 'Comunità', 'Distanzia'])
    await wrapper.find('.viste button[aria-label="Grafo: chi è citato con chi"]').trigger('click')
    await flushPromises()
    expect(viste()).toEqual([true, false])
    expect(router.currentRoute.value.query).toEqual({ mostra: 'grafo' })
    await domanda(wrapper, 'Quali luoghi contano').trigger('click')                                       // «Luoghi» ha bisogno della mappa
    await flushPromises()
    expect(viste()).toEqual([true, true])
    await router.push('/esplora?mostra=mappa'); await attendi()
    expect(viste()).toEqual([false, true])
    await domanda(wrapper, 'Quali luoghi contano').trigger('click')                                       // la sola mappa basta già
    await flushPromises()
    expect(viste()).toEqual([false, true])
  })

  it('REQ-UI-17 Indietro e Avanti sui passi di significato', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    const indietro = () => wrapper.find('button[aria-label^="Indietro"]'), avanti = () => wrapper.find('button[aria-label^="Avanti"]')
    expect(indietro().attributes('aria-disabled')).toBe('true')
    expect(avanti().attributes('aria-disabled')).toBe('true')
    await domanda(wrapper, 'Chi fa da ponte').trigger('click')
    await flushPromises()
    await aggiungiFonte(wrapper as never, 'pseudo')                                       // una fonte sola
    await attendi()
    expect(chiamate().at(-1)).toEqual({ fonti: '1' })
    expect(indietro().attributes('aria-disabled')).toBeUndefined()
    await indietro().trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({})
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Chi fa da ponte')
    await indietro().trigger('click')
    await flushPromises()
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Chi sta al centro')
    expect(indietro().attributes('aria-disabled')).toBe('true')
    await avanti().trigger('click')
    await avanti().trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ fonti: '1' })
    expect(avanti().attributes('aria-disabled')).toBe('true')
    await indietro().trigger('click')                                                     // la fonte dalle etichette
    await attendi()
    await domanda(wrapper, 'Chi sta al centro').trigger('click')                          // un passo nuovo cancella il futuro
    await flushPromises()
    expect(avanti().attributes('aria-disabled')).toBe('true')
    await aggiungiFonte(wrapper as never, 'codice')
    await attendi()
    await wrapper.find('button[aria-label="Torna a tutte le fonti"]').trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({})
  })

  it('REQ-ANA-22 REQ-UI-15 grafo e mappa si rispondono: la persona accende i luoghi, il luogo le persone', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora?domanda=dove')
    await flushPromises()
    expect(tutteLeChiamate().at(-1)).toEqual({ tipi: 'person,place' })                            // legami persona–luogo
    const mappa = () => wrapper.findComponent({ name: 'PlacesMap' })
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
    expect(mappa().props('accesi')).toBeNull()
    expect(wrapper.find('.guida-mappa').text()).toMatch(/^Tocca un luogo/)
    grafo().vm.$emit('select', '11')
    await flushPromises()
    expect(mappa().props('accesi')).toEqual([21])
    for (const [id, testo] of Object.entries({ 21: 'Manfredi: citati insieme in 1 frase' })) expect(mappa().props('note')(Number(id))).toBe(testo)
    expect(wrapper.find('.guida-mappa').text()).toContain('1 luogo citato nella stessa frase con Manfredi di Svevia, colorato per tipo di legame. Non dice che la persona vi sia stata.')
    expect(grafo().props('accesi')).toEqual([11, 12, 21])                                  // il nodo e i suoi vicini
    expect(wrapper.find('.riquadro-lettura').text()).toContain('Luoghi legati')
    // Lucera è anche un nodo della rete: qui si sceglie il luogo, nell'elenco dei luoghi
    await wrapper.findAll('.riquadro-lettura .primi button').filter(b => b.text() === 'Lucera').at(-1)!.trigger('click')
    expect(grafo().props('accesi')).toEqual([11])
    expect(mappa().props('scelto')).toBe(21)
    expect(wrapper.find('.riquadro-lettura h2.luogo').text()).toBe('Lucera')
    expect(wrapper.find('.riquadro-lettura').text()).toContain('Citati nella stessa frase non vuol dire presenti nel luogo')
    expect(wrapper.find('.avviso-blu').text()).toBe('1 persona legata a Lucera; le altre sono attenuate.')
    expect(wrapper.find('.etichette li.luogo').text()).toContain('luogo: Lucera')
    expect(wrapper.find('.guida-mappa').text()).toContain('Lucera: nel grafo restano accese le 1 persone')
    await wrapper.find('.riquadro-lettura .primi button').trigger('click')                         // dal luogo alla persona
    expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Manfredi di Svevia')
    mappa().vm.$emit('select', 21)
    await flushPromises()
    await bottone(wrapper, 'Togli la selezione').trigger('click')
    expect(mappa().props('scelto')).toBeNull()
    expect(wrapper.find('.riquadro-lettura').text()).toContain('Tocca una persona nel grafo o un luogo sulla mappa')
    mappa().vm.$emit('select', 21)
    await flushPromises()
    await wrapper.find('button[aria-label="Togli il luogo Lucera"]').trigger('click')
    expect(grafo().props('accesi')).toBeNull()
  })

  it('REQ-ANA-22 dal luogo a una persona che la rete ridotta non disegna: la rete le si stringe intorno, e resta scelta', async () => {
    const legami_luoghi: api.LegamiLuoghi = {
      tipi: [{ codice: 'ufficio-in', etichetta: 'ha un ufficio in', significato: 'vi esercita un ufficio', origine: 'fonte', coppie: 1 }],
      legami: [[99, 22, 'ufficio-in', 1, 1, []]], totale: 1, luoghi: [{ id: 22, label: 'Foggia', lat: 41, lon: 15 }], senza_coordinate: 0, fuori: {}, persone: { 99: 'Federico II' },
    }
    const rete = d.esplorazione({ legami_luoghi })
    const attorno = { ...rete, nodes: [...rete.nodes, [99, 'Federico II', 3, 'person', 0]] as typeof rete.nodes }
    simulaApi(api as never, risposte(p => p.persona ? attorno : rete))
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    await flushPromises()
    wrapper.findComponent({ name: 'PlacesMap' }).vm.$emit('select', 22)
    await flushPromises()
    await wrapper.findAll('.riquadro-lettura .primi button').find(b => b.text() === 'Federico II')!.trigger('click')
    await vi.waitFor(() => expect(wrapper.find('.riquadro-lettura h2').text()).toBe('Federico II'))
    expect(tutteLeChiamate().some(c => c.persona === '99')).toBe(true)
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('selected')).toBe('99')
  })

  it('REQ-UI-63 «Luoghi»: accende la rete tra luoghi, dice quali legano più persone e chi è legato a più luoghi; lasciandola si spegne', async () => {
    const luogoDi = (id: number, label: string) => ({ id, label, lat: 41, lon: 15 })
    const legami_luoghi: api.LegamiLuoghi = {
      tipi: [{ codice: 'ufficio-in', etichetta: 'ha un ufficio in', significato: 'vi esercita un ufficio', origine: 'fonte', coppie: 4 }],
      legami: [[11, 22, 'ufficio-in', 1, 1, []], [12, 22, 'ufficio-in', 1, 1, []], [12, 23, 'ufficio-in', 1, 1, []], [99, 22, 'ufficio-in', 1, 1, []], [99, 23, 'ufficio-in', 1, 1, []]],
      totale: 5, luoghi: [luogoDi(22, 'Foggia'), luogoDi(23, 'Bari')], senza_coordinate: 0, fuori: {}, persone: { 99: 'Federico II' },
    }
    simulaApi(api as never, risposte(() => d.esplorazione({ legami_luoghi })))
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora')
    await flushPromises()
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' }), testo = () => wrapper.find('.riquadro-lettura').text()
    await domanda(wrapper, 'Quali luoghi contano').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ domanda: 'dove', reteluoghi: 'auto' })
    expect(wrapper.findComponent({ name: 'PlacesMap' }).props('legami')).toEqual([[22, 23, 2]])
    expect(testo()).toContain('Il luogo legato a più persone è Foggia: 3 persone. Il più citato è invece Lucera, con 2 menzioni.')
    expect(testo()).toContain('I due luoghi più uniti sono Foggia e Bari: 2 persone legate a entrambi.')
    expect(testo()).toContain('Legami con più luoghi: ')
    expect(wrapper.findAll('.riquadro-lettura .primi li').map(x => x.text())[0]).toMatch(/^Foggia\s*3 persone$/)
    expect(grafo().props('valori').get(12)).toBe(2)                                           // e non Federico II, che non è disegnato
    expect(grafo().props('valori').has(99)).toBe(false)
    expect(grafo().props('primi')).toContain(12)
    await domanda(wrapper, 'Chi sta al centro').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({})
    // con una soglia scelta a mano la rete tra luoghi resta anche dopo
    await domanda(wrapper, 'Quali luoghi contano').trigger('click')
    await wrapper.find('.rete-luoghi input').setValue('1')
    await domanda(wrapper, 'Chi sta al centro').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ reteluoghi: '1' })
  })

  it('REQ-ANA-04 rete tra luoghi: si accende nel riquadro della mappa, si sceglie un legame e si vede chi unisce i due luoghi', async () => {
    const luogoDi = (id: number, label: string, lat: number) => ({ id, label, lat, lon: 15 })
    const legami_luoghi: api.LegamiLuoghi = {
      tipi: [{ codice: 'ufficio-in', etichetta: 'ha un ufficio in', significato: 'vi esercita un ufficio', origine: 'fonte', coppie: 5 }],
      legami: [[11, 22, 'ufficio-in', 1, 1, ['f1']], [99, 21, 'ufficio-in', 1, 1, ['f2']], [99, 22, 'ufficio-in', 1, 1, ['f3']],
        [99, 23, 'ufficio-in', 1, 1, ['f4']]],
      totale: 4, luoghi: [luogoDi(21, 'Lucera', 41.5), luogoDi(22, 'Foggia', 41.46), luogoDi(23, 'Bari', 41.1)], senza_coordinate: 0, fuori: {},
      persone: { 11: 'Manfredi di Svevia', 99: 'Federico II' },
    }
    simulaApi(api as never, risposte(() => d.esplorazione({ legami_luoghi })))
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?domanda=dove')
    await flushPromises()
    const mappa = () => wrapper.findComponent({ name: 'PlacesMap' }), lettura = () => wrapper.find('.riquadro-lettura')
    const interruttore = () => wrapper.find('.accendi-rete')
    expect(mappa().props('legami')).toEqual([])                                            // spenta all'inizio
    expect(interruttore().attributes('aria-pressed')).toBe('false')
    await interruttore().trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.reteluoghi).toBe('auto')
    // Manfredi e Federico II sono legati a Lucera e a Foggia; Bari ha il solo Federico II e resta sotto la soglia automatica
    expect(mappa().props('legami')).toEqual([[21, 22, 2]])
    expect(wrapper.find('.conta-luoghi').text()).toBe('1 di 3 legami')
    expect(wrapper.find('.significato-rete-luoghi').text()).toContain('non dice che tra i luoghi ci fosse una strada, un viaggio o un rapporto')

    // REQ-ANA-04 a riquadro chiuso resta solo il numero: soglia e conteggio per esteso coprivano la mappa
    const testa = () => wrapper.find('.testa-pannello'), breve = () => wrapper.find('.soglia-breve')
    expect(testa().attributes('aria-expanded')).toBe('false')
    expect(breve().text()).toBe('≥ 2')
    expect(breve().attributes('aria-label')).toBe('Persone in comune, almeno 2 · 1 di 3 legami')
    expect(wrapper.find('#pannello-mappa-corpo').attributes('style')).toContain('display: none')
    expect(wrapper.find('#pannello-mappa-corpo .rete-luoghi input').exists()).toBe(true)   // sta dentro ciò che si chiude
    await breve().trigger('click')
    expect(testa().attributes('aria-expanded')).toBe('true')
    expect(breve().exists()).toBe(false)

    // soglia a mano, nell'indirizzo, e ritorno all'automatica
    const soglia = () => wrapper.find('.rete-luoghi input')
    await soglia().setValue('1')
    await flushPromises()
    expect(router.currentRoute.value.query.reteluoghi).toBe('1')
    expect(mappa().props('legami')).toHaveLength(3)
    await wrapper.find('.conta-luoghi button').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.reteluoghi).toBe('auto')
    await soglia().setValue('')
    expect(mappa().props('legami')).toHaveLength(1)

    // un luogo: tutti i suoi legami, anche con una persona sola
    mappa().vm.$emit('select', 23)
    await flushPromises()
    expect(mappa().props('legami')).toEqual([[21, 23, 1], [22, 23, 1]])
    expect(mappa().props('accesi')).toEqual([21, 23, 22])
    expect(lettura().find('.luoghi-uniti').text()).toContain('Lucera 1 persona')
    await lettura().find('.luoghi-uniti button').trigger('click')                          // Bari – Lucera, sotto la soglia: resta disegnato
    expect(mappa().props('legameScelto')).toEqual([21, 23])
    expect(mappa().props('legami')).toEqual([[21, 22, 2], [21, 23, 1]])
    expect(lettura().find('h2').text()).toMatch(/^Lucera\s+–\s+Bari$/)

    // un legame: chi unisce i due luoghi, acceso anche nel grafo
    mappa().vm.$emit('selectLegame', 21, 22)
    await flushPromises()
    expect(mappa().props('accesi')).toEqual([21, 22])
    expect(lettura().findAll('.persone-coppia li').map(x => x.text())).toEqual(['Manfredi di Svevia 2 luoghi', 'Federico II 3 luoghi'])
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('accesi')).toEqual([11, 99])
    mappa().vm.$emit('deselect')
    await flushPromises()
    expect(mappa().props('legameScelto')).toBeNull()

    // la persona scelta: solo i legami tra i suoi luoghi
    wrapper.findComponent({ name: 'GraphCanvas' }).vm.$emit('select', '11')
    await flushPromises()
    expect(mappa().props('legami')).toEqual([[21, 22, 2]])
    // la scheda esportata dice che cosa significa e quanti sono
    await wrapper.find('button[aria-label^="Esporta"]').trigger('click')
    expect(wrapper.find('[role=dialog]').text()).toContain('Disegnati 1 legame su 1, con almeno 2 persone in comune.')

    await interruttore().trigger('click')
    await flushPromises()
    expect(mappa().props('legami')).toEqual([])
    expect(router.currentRoute.value.query.reteluoghi).toBeUndefined()
    await wrapper.find('button[aria-label^="Indietro"]').trigger('click')                  // Indietro la riaccende
    await flushPromises()
    expect(mappa().props('legami')).toHaveLength(1)
  })

  it('REQ-ARR-23 REQ-UI-15 REQ-ANA-04 REQ-ANA-37 tipi di legame persona–luogo: colore e significato scritto, si accendono dalla legenda', async () => {
    const legami_luoghi: api.LegamiLuoghi = {
      tipi: [
        { codice: 'ufficio-in', etichetta: 'ha un ufficio in', significato: 'vi esercita un ufficio: dice dove agiva', origine: 'fonte', coppie: 1 },
        { codice: 'signore-di', etichetta: 'è signore di', significato: 'ne è signore', origine: 'fonte', coppie: 0 },
        { codice: 'presenza', etichetta: 'presenza (Regesta Imperii)', significato: 'il sovrano era nel luogo', origine: 'esterno', coppie: 1 },
      ],
      legami: [[11, 22, 'ufficio-in', 2, 1, ['f1', 'f2']], [99, 21, 'presenza', 3, 0, ['e1']]],
      totale: 2, luoghi: [{ id: 21, label: 'Lucera', lat: 41.5, lon: 15.3 }, { id: 22, label: 'Foggia', lat: 41.46, lon: 15.55 }],
      senza_coordinate: 1, fuori: { inferenze_non_riviste: 2 }, persone: { 11: 'Manfredi di Svevia', 99: 'Federico II' },
    }
    simulaApi(api as never, risposte(() => d.esplorazione({ legami_luoghi })))
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?domanda=dove')
    await flushPromises()
    const mappa = () => wrapper.findComponent({ name: 'PlacesMap' })
    // Foggia è legata solo da un ufficio: entra sulla mappa anche se nessuno la cita insieme a qualcuno
    expect(mappa().props('places').map((l: { id: number }) => l.id)).toEqual([21, 22])
    const tipi = wrapper.findAll('.tipo-luogo')
    expect(tipi.map(b => b.text())).toEqual(['citati insieme nella stessa frase 1', 'ha un ufficio in 1', 'è signore di 0', 'presenza (Regesta Imperii) 1'])
    expect(tipi[2].attributes('disabled')).toBeDefined()                         // nessun legame di questo tipo
    expect(tipi.every(b => b.attributes('aria-pressed') !== 'false' || b.attributes('disabled') !== undefined)).toBe(true)
    // il significato di ogni tipo acceso è scritto sopra la mappa, il dato esterno dichiarato
    const significati = wrapper.find('.significati').text()
    expect(significati).toContain('citati insieme nella stessa frase: persona e luogo nominati nella stessa frase: non dice che la persona vi sia stata')
    expect(significati).toContain('ha un ufficio in: vi esercita un ufficio: dice dove agiva')
    expect(significati).toContain('presenza (Regesta Imperii): il sovrano era nel luogo dato esterno')
    expect(significati).not.toContain('è signore di')

    // REQ-ANA-37: i colori della legenda valgono anche senza una persona scelta; vince il legame che dice di più
    const campione = (i: number) => (wrapper.findAll('.tipo-luogo .campione')[i].element as HTMLElement).style.background
    const diSfondo = (c: string) => { const e = document.createElement('i'); e.style.background = c; return e.style.background }
    const senza = mappa().props('colori') as Record<number, string>
    expect(mappa().props('accesi')).toBeNull()
    expect([diSfondo(senza[21]), diSfondo(senza[22])]).toEqual([campione(3), campione(1)])
    expect(mappa().props('rilievo')).toEqual(expect.arrayContaining([21, 22]))
    await wrapper.findAll('.tipo-luogo')[3].trigger('click')                         // via le presenze: Lucera prende il colore della citazione
    await flushPromises()
    expect(diSfondo((mappa().props('colori') as Record<number, string>)[21])).toBe(campione(0))
    expect(mappa().props('rilievo')).toEqual([22])
    await wrapper.findAll('.tipo-luogo')[3].trigger('click')
    await flushPromises()
    // un clic sullo sfondo della mappa toglie il luogo scelto, come nel grafo
    mappa().vm.$emit('select', 21)
    await flushPromises()
    expect(mappa().props('scelto')).toBe(21)
    mappa().vm.$emit('deselect')
    await flushPromises()
    expect(mappa().props('scelto')).toBeNull()

    wrapper.findComponent({ name: 'GraphCanvas' }).vm.$emit('select', '11')
    await flushPromises()
    expect(mappa().props('accesi')).toEqual([22, 21])                               // prima il legame che dice di più
    for (const [id, testo] of Object.entries({ 22: 'Manfredi: ha un ufficio in (2)', 21: 'Manfredi: citati insieme in 1 frase' })) expect(mappa().props('note')(Number(id))).toBe(testo)
    const colori = mappa().props('colori') as Record<number, string>
    expect(colori[21]).not.toBe(colori[22])
    expect(wrapper.find('.guida-mappa').text()).toBe('2 luoghi legati a Manfredi di Svevia, colorati per tipo di legame.')
    expect(wrapper.find('.riquadro-lettura').text()).toContain('Foggia ha un ufficio in (2)')

    // si spegne «citati insieme»: restano i legami che dicono qualcosa di più, e l'indirizzo lo ricorda
    await wrapper.findAll('.tipo-luogo')[0].trigger('click')
    await flushPromises()
    expect(mappa().props('accesi')).toEqual([22])
    expect(router.currentRoute.value.query.tipiluogo).toBe('ufficio-in,signore-di,presenza')
    expect(wrapper.find('.significati').text()).not.toContain('citati insieme')

    // dal luogo: chi vi è legato, anche se non è disegnato nel grafo, con il nome dalla risposta
    mappa().vm.$emit('select', 21)
    await flushPromises()
    expect(wrapper.find('.riquadro-lettura h2.luogo').text()).toBe('Lucera')
    expect(wrapper.find('.riquadro-lettura .primi').text()).toContain('Federico II presenza (Regesta Imperii) (3)')
    expect(wrapper.find('.riquadro-lettura').text()).not.toContain('non vuol dire presenti nel luogo')
    await wrapper.findAll('.tipo-luogo')[0].trigger('click')                    // riaccesi tutti: l'indirizzo torna pulito
    await flushPromises()
    expect(router.currentRoute.value.query.tipiluogo).toBeUndefined()
    // ciò che resta fuori dalla mappa si dice: luoghi senza coordinate, legami del modulo da rivedere
    expect(wrapper.find('.note-mappa').classes()).toContain('limiti')            // il segno si vede anche con le note chiuse
    expect(wrapper.find('.note-mappa').text()).toContain('1 luogo legato non ha coordinate e non è sulla mappa')
    expect(wrapper.find('.nota-inferenze').text()).toContain('2 legami persona–luogo trovati dal modulo delle relazioni aspettano ancora una revisione.')
    await wrapper.find('.nota-inferenze button').trigger('click')
    await attendi()
    expect(chiamate().some(c => c.inferenze === '1' || c.inferenze === 'true')).toBe(true)
    // la scheda esportata scrive i tipi di legame accesi e il loro significato
    await wrapper.find('button[aria-label^="Esporta"]').trigger('click')
    const dialogo = wrapper.find('[role=dialog]')
    const voci = Object.fromEntries(dialogo.findAll('dt').map((dt, i) => [dt.text(), dialogo.findAll('dd')[i].text()]))
    expect(voci['Legami persona–luogo']).toContain('ha un ufficio in: vi esercita un ufficio: dice dove agiva')
    expect(voci['Legami persona–luogo']).toContain('presenza (Regesta Imperii) (dato esterno): il sovrano era nel luogo')
  })

  describe('REQ-ANA-33 la mappa segue i filtri del grafo', () => {
    const luogoDi = (id: number, label: string) => ({ id, label, lat: 41, lon: 15 })
    const legami_luoghi: api.LegamiLuoghi = {
      tipi: [{ codice: 'ufficio-in', etichetta: 'ha un ufficio in', significato: 'vi agiva', origine: 'fonte', coppie: 3 }],
      legami: [[11, 22, 'ufficio-in', 2, 1, []], [99, 23, 'ufficio-in', 5, 0, []], [99, 24, 'ufficio-in', 1, 0, []]],
      totale: 3, luoghi: [luogoDi(22, 'Foggia'), luogoDi(23, 'Bari')], senza_coordinate: 1, fuori: {}, persone: { 99: 'Federico II' },
    }
    const mappa = (w: { findComponent: (x: { name: string }) => { props: (k: string) => unknown } }) =>
      (w.findComponent({ name: 'PlacesMap' }).props('places') as { id: number; weight: number }[]).map(l => [l.id, l.weight])

    it('REQ-ANA-33 rete intorno a una persona: niente luoghi, conteggi e note di chi non è nella rete', async () => {
      simulaApi(api as never, risposte(() => d.esplorazione({ legami_luoghi })))
      const { wrapper } = await monta(EsploraView, {}, '/esplora?mostra=insieme&persona=11')
      await flushPromises()
      expect(mappa(wrapper).map(l => l[0])).toEqual([21, 22])
      expect(wrapper.findAll('.tipo-luogo')[1].text()).toBe('ha un ufficio in 1')
      expect(wrapper.find('.note-mappa').text()).not.toContain('coordinate')
    })

    it('REQ-ANA-33 filtri del disegno: solo i luoghi delle persone disegnate; tolti, la mappa torna intera', async () => {
      simulaApi(api as never, risposte(() => d.esplorazione({ legami_luoghi })))
      const { wrapper } = await monta(EsploraView, {}, '/esplora?modo=avanzata&mostra=insieme')
      await flushPromises()
      expect(mappa(wrapper).map(l => l[0])).toEqual([21, 22, 23])
      await wrapper.find('input[aria-label="Peso minimo dei legami disegnati"]').setValue(2)
      expect(mappa(wrapper)).toEqual([[22, 2]])                       // Lucera è citata con Manfredi una volta sola: sotto il minimo
      expect(wrapper.find('.note-mappa').text()).toContain('Solo i luoghi della rete disegnata')
      expect(wrapper.find('.etichette').text()).toContain('peso almeno 2')
      await wrapper.find('button[aria-label="Togli il peso minimo"]').trigger('click')
      expect(mappa(wrapper).map(l => l[0])).toEqual([21, 22, 23])
    })

    it('REQ-ANA-33 un tipo spento toglie i suoi luoghi; con tutti spenti la legenda resta', async () => {
      simulaApi(api as never, risposte(() => d.esplorazione({ legami_luoghi })))
      const { wrapper } = await monta(EsploraView, {}, '/esplora?mostra=mappa')
      await flushPromises()
      await wrapper.findAll('.tipo-luogo')[0].trigger('click')
      expect(mappa(wrapper)).toEqual([[22, 2], [23, 5]])
      await wrapper.findAll('.tipo-luogo')[1].trigger('click')
      expect(mappa(wrapper)).toEqual([])
      expect(wrapper.find('.guida-mappa').text()).toContain('Nessun tipo di legame acceso')
      expect(wrapper.findAll('.tipo-luogo')).toHaveLength(2)
    })

    it('REQ-ANA-33 i legami con i luoghi si chiedono senza i livelli; una risposta superata non torna sulla mappa', async () => {
      const lente: Record<string, (e: unknown) => void> = {}
      simulaApi(api as never, risposte(p => p.tipi === 'person,place'
        ? new Promise(r => { lente[p.dal ?? 'tutto'] = r }) as never : d.esplorazione({ legami_luoghi })))
      const { wrapper } = await monta(EsploraView, {}, '/esplora?mostra=mappa&livelli=parentela')
      await flushPromises()
      expect(tutteLeChiamate().at(-1)).toEqual({ tipi: 'person,place' })
      wrapper.findComponent({ name: 'TimeLine' }).vm.$emit('period', 1260, 1270)
      await attendi()
      const conta = () => wrapper.findAll('.tipo-luogo')[0].text()
      lente['1260'](d.esplorazione({ edges: [] })); await flushPromises()
      lente.tutto(d.esplorazione()); await flushPromises()                          // arriva dopo, ma è del periodo di prima
      expect(conta()).toBe('citati insieme nella stessa frase 0')
    })
  })

  it('REQ-ANA-22 versione dimostrativa: senza il periodo precalcolato i legami sono di tutto il periodo, e lo si dice', async () => {
    simulaApi(api as never, risposte(p => { if (p.tipi && p.dal) throw new api.NotPrecomputed('x'); return d.esplorazione() }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?mostra=mappa&dal=1260')
    await flushPromises()
    expect(tutteLeChiamate().slice(-2)).toEqual([{ tipi: 'person,place', dal: '1260' }, { tipi: 'person,place' }])
    expect(wrapper.find('.note-mappa').text()).toContain('i legami persona–luogo sono quelli di tutto il periodo')
  })

  it('REQ-ANA-22 senza legami persona–luogo né luoghi con coordinate', async () => {
    simulaApi(api as never, risposte(p => { if (p.tipi) throw new Error('500'); return d.esplorazione({ luoghi: [] }) }))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?mostra=mappa')
    await flushPromises()
    expect(wrapper.find('.pannello-mappa').exists()).toBe(false)  // senza mappa non c'è il pannello dei legami
    expect(wrapper.text()).toContain('Nessun luogo con coordinate nell\'ambito')
  })

  it('REQ-UI-42 le note della mappa stanno in un pulsante sulla mappa, chiuse finché non si toccano', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    await flushPromises()
    const note = () => wrapper.find('.riquadro-mappa > .note-mappa')
    const pulsante = () => note().find('button')
    expect(pulsante().attributes('aria-label')).toBe('Note sulla mappa')
    expect(pulsante().attributes('aria-expanded')).toBe('false')
    expect(note().classes()).not.toContain('limiti')                    // nulla resta fuori
    expect(wrapper.findAll('.riquadro-mappa > p')).toHaveLength(0)       // sotto la mappa niente testo
    await pulsante().trigger('click')
    expect(pulsante().attributes('aria-expanded')).toBe('true')
    expect(note().find('[role=tooltip]').text()).toContain('Cerchi proporzionali alle menzioni')
    await pulsante().trigger('click')                                    // un secondo tocco lo chiude
    expect(pulsante().attributes('aria-expanded')).toBe('false')
    await pulsante().trigger('click')
    document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))   // e anche un tocco altrove
    await flushPromises()
    expect(pulsante().attributes('aria-expanded')).toBe('false')
  })

  it('REQ-ANA-22 legenda e tipi di legame in un pannello dentro la mappa: aperto con la sola mappa, chiuso accanto al grafo', async () => {
    simulaApi(api as never, risposte())
    const { wrapper, router } = await monta(EsploraView, {}, '/esplora?mostra=mappa')
    await flushPromises()
    const pannello = () => wrapper.find('.mappa-con-pannello .pannello-mappa')
    const testa = () => pannello().find('button.testa-pannello')
    const aperto = () => testa().attributes('aria-expanded') === 'true' && pannello().find('.corpo-pannello').isVisible()
    expect(pannello().exists()).toBe(true)
    expect(aperto()).toBe(true)
    expect(pannello().find('.guida-mappa').exists()).toBe(true)
    await testa().trigger('click')
    expect(aperto()).toBe(false)                                         // si chiude anche con la sola mappa
    await testa().trigger('click')
    await router.push('/esplora?mostra=insieme')
    await flushPromises()
    expect(aperto()).toBe(false)                                         // accanto al grafo la mappa è stretta: il pannello si apre a richiesta
    await testa().trigger('click')
    expect(aperto()).toBe(true)
    await testa().trigger('click')
    expect(aperto()).toBe(false)                                         // e accanto al grafo si richiude
    await testa().trigger('click')
    await router.push('/esplora?mostra=mappa')
    await flushPromises()
    await testa().trigger('click')
    expect(aperto()).toBe(false)
    await router.push('/esplora?mostra=insieme')
    await flushPromises()
    expect(aperto()).toBe(true)                                          // la scelta resta per quella vista
    await router.push('/esplora?mostra=mappa')
    await flushPromises()
    expect(aperto()).toBe(false)
  })

  it('REQ-ANA-19 «Che cosa succede senza…»: esperimento sulla vista, con l\'effetto in parole', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora')
    const grafo = () => wrapper.findComponent({ name: 'GraphCanvas' })
    grafo().vm.$emit('select', '11')
    await flushPromises()
    expect(wrapper.find('.riquadro-lettura').text()).toContain('Compare nella stessa frase con 2 persone')
    expect(wrapper.findAll('.riquadro-lettura .primi').at(0)!.findAll('li').map(l => l.text())).toEqual(['Galvano Lancia 3 frasi', 'Lucera 1 frase'])
    await bottone(wrapper, 'Che cosa succede senza Manfredi').trigger('click')
    expect(grafo().props('run').nodes.map((n: unknown[]) => n[0])).toEqual([12, 21])
    expect(wrapper.find('.riquadro-lettura .avviso').text()).toContain('Senza Manfredi di Svevia la rete passa da 1 a 0 parti separate')
    expect(wrapper.find('.riquadro-lettura .avviso').text()).toContain('e 2 persone restano senza legami')
    expect(wrapper.find('.etichette li.senza').text()).toContain('senza Manfredi')
    expect(tutteLeChiamate()).toEqual([{}, { tipi: 'person,place' }])                           // la rete e i suoi luoghi, nessun ricalcolo
    await bottone(wrapper, 'Rimetti Manfredi').trigger('click')
    expect(grafo().props('run').nodes).toHaveLength(3)
    grafo().vm.$emit('select', '12')
    await flushPromises()
    await bottone(wrapper, 'Che cosa succede senza Galvano Lancia').trigger('click')
    await wrapper.find('button[aria-label="Rimetti Galvano Lancia"]').trigger('click')
    expect(grafo().props('run').nodes).toHaveLength(3)
  })

  it('REQ-ANA-25 connessione comune con due o più persone', async () => {
    const r = d.esplorazione({ edges: [[11, 12, 3], [11, 21, 1], [12, 21, 2]] })
    simulaApi(api as never, risposte(() => r))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?persona=11,12')
    expect(wrapper.findComponent({ name: 'GraphCanvas' }).props('anelli')).toEqual([21])
    expect(wrapper.find('.avviso-blu').text()).toBe('1 persona compare con tutte le persone scelte, in evidenza nel grafo: Lucera.')
    await wrapper.find('button[aria-label="Togli Galvano Lancia"]').trigger('click')
    await attendi()
    expect(wrapper.find('.avviso-blu').exists()).toBe(false)
  })

  it('REQ-ANA-25 nessuna connessione comune', async () => {
    simulaApi(api as never, risposte(() => d.esplorazione({ edges: [[11, 12, 3]] })))
    const { wrapper } = await monta(EsploraView, {}, '/esplora?persona=11,21')
    expect(wrapper.find('.avviso-blu').text()).toContain('Nessuno compare con tutte le persone scelte')
  })

  it('REQ-UI-12 etichette rimovibili delle scelte fatte nell\'avanzata', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora?portale=Textor&unita=document&tipi=person,place&persona=11&raggio=2&dal=1250')
    expect(wrapper.findAll('.etichette li').map(l => l.find('span').text())).toEqual(
      ['portale Textor', '1250–…', 'legame nello stesso documento', 'persone e luoghi', 'intorno a Manfredi', '2 passi'])
    expect(wrapper.find('.conteggio').text()).toBe('3 nodi con legami, 2 legami')
    expect(wrapper.find('.pannello').text()).toContain('Ambito scelto nella modalità avanzata: portale Textor')
    for (const aria of ['Un passo solo', 'Solo persone', 'Torna alla frase', 'Togli il periodo', 'Torna a tutte le fonti'])
      await wrapper.find(`button[aria-label="${aria}"]`).trigger('click')
    await attendi()
    expect(chiamate().at(-1)).toEqual({ persona: '11' })
  })

  it('REQ-ESP-06 REQ-ESP-07 REQ-ESP-09 esporta ciò che si vede: scheda, citazione, indirizzo e dati', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora?fonti=1')
    const scritto = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('no'))
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: scritto }, configurable: true })
    const crea = vi.fn(() => 'blob:x'), revoca = vi.fn()
    Object.assign(URL, { createObjectURL: crea, revokeObjectURL: revoca })
    const clic = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    await wrapper.find('button[aria-label^="Esporta"]').trigger('click')
    const dialogo = wrapper.find('[role=dialog]')
    const voci = Object.fromEntries(dialogo.findAll('dt').map((dt, i) => [dt.text(), dialogo.findAll('dd')[i].text()]))
    expect(voci.Domanda).toBe('Chi sta al centro')
    expect(voci.Fonti).toBe('Pseudo-Iamsilla, Historia (Textor), versione 7')
    expect(voci.Indirizzo).toMatch(/\/esplora\?fonti=1$/)
    expect(voci.Rete).toContain(`impronta ${'e'.repeat(64)}`)
    expect(voci.Avvertenze).toContain('Rete secondo l\'autore della fonte narrativa')
    expect(voci.Attribuzione).toContain('Alessandro De Troia (alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516)')
    expect(voci.Attribuzione).toContain('e da Fulvio Delle Donne (https://www.fulviodelledonne.it)')
    expect(voci.Attribuzione).toContain('progetto CESURA (https://www.cesura.info)')
    expect(voci.Citazione).toMatch(/^Alessandro De Troia e Fulvio Delle Donne, Medieval Sources Network \(versione [\d.]+, https:\/\/doi\.org\/\S+\), rete «Chi sta al centro», Pseudo-Iamsilla, Historia · modalità base, fonti: Pseudo-Iamsilla, Historia \(Textor\), versione 7, impronta eeeeeeeeeeeeeeee, /)
    await bottone(wrapper, 'Copia la citazione').trigger('click')
    await flushPromises()
    expect(scritto).toHaveBeenCalledWith(voci.Citazione)
    expect(wrapper.find('[role=dialog] [role=status]').text()).toBe('Citazione copiata.')
    await bottone(wrapper, 'Copia l\'indirizzo').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role=dialog] [role=status]').text()).toContain('Non è stato possibile copiare')
    await bottone(wrapper, 'Scheda (testo)').trigger('click')
    expect(await (crea.mock.calls[0] as unknown as [Blob])[0].text()).toContain('Domanda: Chi sta al centro\n')
    expect(clic).toHaveBeenCalledTimes(1)
    expect(wrapper.find('[role=dialog] [role=status]').text()).toMatch(/^Scaricato msn-eeeeeeeeeeee-scheda\.txt/)
    Object.assign(URL, { createObjectURL: () => { throw new Error('no') } })
    await bottone(wrapper, 'Scheda (testo)').trigger('click')
    expect(wrapper.find('[role=dialog] [role=status]').text()).toBe('Questo browser non permette di scaricare il file.')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(wrapper.find('[role=dialog]').exists()).toBe(false)
    await wrapper.find('button[aria-label^="Esporta"]').trigger('click')
    await wrapper.find('.velo').trigger('click')
    expect(wrapper.find('[role=dialog]').exists()).toBe(false)
    clic.mockRestore()
  })

  it('REQ-ESP-09 il formato scelto si vede, si copia e si scarica', async () => {
    simulaApi(api as never, risposte())
    const { wrapper } = await monta(EsploraView, {}, '/esplora?fonti=1')
    const scritto = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: scritto }, configurable: true })
    const crea = vi.fn(() => 'blob:x')
    Object.assign(URL, { createObjectURL: crea, revokeObjectURL: vi.fn() })
    const clic = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    await wrapper.find('button[aria-label^="Esporta"]').trigger('click')
    const scelta = wrapper.find('.citazione select')
    expect(scelta.findAll('option').map(o => o.text())).toEqual(['Testo', 'BibTeX', 'RIS', 'CSL-JSON'])
    for (const [valore, inizio, file] of [['bibtex', '@misc{', 'bib'], ['ris', 'TY  - ELEC', 'ris'], ['csl', '[', 'json'], ['testo', 'Alessandro De Troia', 'txt']]) {
      await scelta.setValue(valore)
      const testo = wrapper.find('.citazione pre').element.textContent!
      expect(testo.startsWith(inizio), valore).toBe(true)
      expect(testo).toContain('/esplora?fonti=1')
      await bottone(wrapper, 'Copia la citazione').trigger('click')
      await flushPromises()
      expect(scritto.mock.lastCall![0]).toBe(testo)
      await bottone(wrapper, 'Scarica la citazione').trigger('click')
      expect((await (crea.mock.lastCall as unknown as [Blob])[0].text()).trimEnd()).toBe(testo.trimEnd())
      expect(wrapper.find('[role=dialog] [role=status]').text()).toBe(`Scaricato msn-eeeeeeeeeeee-citazione.${file}.`)
    }
    clic.mockRestore()
  })
})

describe('Coda di revisione', () => {
  beforeEach(() => { sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false } })
  afterEach(() => azzeraSessione())
  it('REQ-UI-06 REQ-VAL-D4 decide con motivazione obbligatoria', async () => {
    simulaApi(api as never, { 'versioni/revisione/': { count: 0, pagina: 1, pagine: 1, riepilogo: { attive: 0, trattenute: 0, da_rivedere: 0, segnalate: 0, tutte: 0 }, gruppi: [], results: [] },
      'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
    post.mockResolvedValue({ ...d.anomalie[0], decision: 'rifiutare', decision_status: 'rivista', reason: 'Marcatura errata' })
    const { wrapper } = await monta(RevisioneView)
    await apriTutte(wrapper)
    expect(get).toHaveBeenCalledWith('anomalie/', expect.objectContaining({ decision_status: 'automatica, non rivista', attiva: 'true' }))
    expect(wrapper.text()).toContain('1 anomalie')
    await wrapper.findAll('li.anomalia button.scelta')[1].trigger('click')
    expect(wrapper.find('.conferma input[required]').exists()).toBe(true)
    await wrapper.find('.conferma input[required]').setValue('Marcatura errata')
    await wrapper.find('.conferma').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('anomalie/1/decide/', { decision: 'rifiutare', reason: 'Marcatura errata' })
    expect(wrapper.find('li.anomalia .decisione').text()).toContain('Escludi')
    expect(wrapper.find('.conferma').exists()).toBe(false)
  })

  it('REQ-VAL-D6 filtra la coda e annulla una decisione', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie, '/api/anomalie/?page=2'), 'controlli/': d.page(d.controlli) })
    globalThis.fetch = vi.fn().mockResolvedValue({ json: async () => d.page([]) }) as never
    const { wrapper } = await monta(RevisioneView)
    await apriTutte(wrapper)
    const form = wrapper.findAll('form').find(f => f.text().includes('solo le segnalate'))!
    await form.findAll('select')[0].setValue('alta')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', expect.objectContaining({ severity: 'alta' }))
    await wrapper.find('li.anomalia button.scelta').trigger('click')
    await wrapper.find('.conferma button[aria-label="Annulla"]').trigger('click')
    expect(wrapper.find('.conferma').exists()).toBe(false)
    await wrapper.find('button[aria-label="Anomalie successive"]').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('0 anomalie')
  })

  it('mostra l\'errore della decisione', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
    post.mockRejectedValue(new Error('la motivazione è obbligatoria'))
    const { wrapper } = await monta(RevisioneView)
    await apriTutte(wrapper)
    await wrapper.find('li.anomalia button.scelta').trigger('click')
    await wrapper.find('.conferma input[required]').setValue(' ')
    await wrapper.find('.conferma').trigger('submit')
    await flushPromises()
    expect(wrapper.find('li.anomalia .error').text()).toContain('obbligatoria')
  })

  it('errore di caricamento', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(RevisioneView)
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})

describe('Amministrazione', () => {
  it('REQ-UI-07 REQ-NF-01 REQ-NF-02 REQ-UI-30 mostra attribuzione; i moduli con i riferimenti sono nella loro scheda', async () => {
    simulaApi(api as never, { 'progetto/': d.progetto, 'moduli/': [] })
    const { wrapper, router } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=progetto')
    expect(wrapper.text()).toContain('Alessandro De Troia')
    expect(wrapper.text()).toContain('0009-0004-0661-6516')
    expect(wrapper.find('a[href="/admin/"]').exists()).toBe(true)
    await wrapper.find('button.link').trigger('click'); await flushPromises()
    expect(router.currentRoute.value.query.scheda).toBe('moduli')
    expect(wrapper.find('section.moduli h2').text()).toBe('Moduli')
  })

  it('errore', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(AmministrazioneView)
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})
