// La casella delle proposte (REQ-UI-36): proposte sulle schede (REQ-MOD-10) e sulle citazioni (REQ-MOD-13), date nel
// testo (REQ-ARR-32), dati da Wikidata e relazioni da rivedere (REQ-ARR-17) in un elenco solo, con il dettaglio a
// fianco, i filtri nell'indirizzo, i tasti rapidi e le decisioni su più voci con anteprima e conferma.
import { enableAutoUnmount, flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import MieDecisioni from '../src/components/MieDecisioni.vue'
import ProposteCoda from '../src/components/ProposteCoda.vue'
import VoceProposta from '../src/components/VoceProposta.vue'
import * as pr from '../src/proposte'
import { azzeraSessione, sessione } from '../src/sessione'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const elimina = api.elimina as unknown as ReturnType<typeof vi.fn>
const ADMIN = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
const STUDIOSA = { autenticato: true, utente: 'studiosa', amministratore: false, accesso_riservato: false }
const attendi = async (ms = 0) => { if (ms) await new Promise(r => setTimeout(r, ms)); await flushPromises() }

const comune = {
  stato: 'attesa' as api.StatoVoce, stato_proprio: 'in attesa', autore: 'studiosa', quando: '2026-12-18T10:00:00Z', fonte: null,
  contesto: null, schede: [], avvisi: [], nota: '', motivazione: '', decisa_da: null, decisa_il: null,
}
const breve = (id: number, label: string, kind = 'person'): api.SchedaBreve => ({ id, label, kind })
const CARLO = breve(1, 'Carlo I d\'Angiò')
const KAROLUS = breve(2, 'Karolus')

const SCHEDA: api.VoceCoda = {
  ...comune, voce: 'scheda:5', id: 5, tipo: 'scheda', schede: [CARLO, KAROLUS], nota: 'regesti', avvisi: ['stessa frase'],
  dettaglio: { id: 5, autore_nome: 'studiosa', entita: 1, entita_scheda: CARLO, tipo: 'unisci', bersaglio: 2, bersaglio_scheda: KAROLUS,
    nota: 'regesti', avvisi: [], stato: 'in attesa', motivazione: '', decisa_da_nome: null, decisa_il: null, creata_il: '2026-12-18T10:00:00Z' },
}
const CITAZIONE: api.VoceCoda = {
  ...comune, voce: 'citazione:31', id: 31, tipo: 'citazione', fonte: 'Pseudo-Iamsilla, Historia', schede: [breve(8, 'Federico Lancia')],
  contesto: [{ t: 'Tunc ', ruolo: null }, { t: 'Federicus Lancee', ruolo: 'proposta' }, { t: ' comes venit', ruolo: null }],
  avvisi: ['Prende il posto di «Federicus» → Federico.'], nota: 'il cognome è nel testo',
  dettaglio: {
    id: 31, autore_nome: 'studiosa', mia: true, versione: 7, fonte: 'Pseudo-Iamsilla, Historia', documento: 1, documento_xml_id: 'book 1',
    segmento: 5, start: 5, end: 21, testo: 'Federicus Lancee', contesto: { prima: 'Tunc ', testo: 'Federicus Lancee', dopo: ' comes venit' },
    entita: 8, entita_scheda: breve(8, 'Federico Lancia'), nuova_label: '', nuova_kind: '',
    prima: [{ id: 40, start: 5, end: 14, surface: 'Federicus', entita: 3, label: 'Federico', kind: 'person', provenance: 'prov-edition' }],
    avvisi: [], nota: 'il cognome è nel testo', stato: 'in attesa', motivazione: '', sostituite: [], menzione_creata: null,
    decisa_da_nome: null, decisa_il: null, creata_il: '2026-12-18T10:00:00Z',
  },
}
const DATA: api.VoceCoda = {
  ...comune, voce: 'data:7', id: 7, tipo: 'data', autore: 'non-marcati 0.1', fonte: 'Cronaca di prova', stato_proprio: 'proposta',
  contesto: [{ t: 'Datum … ', ruolo: null }, { t: 'anno Domini MCCLXVI, indictione nona', ruolo: 'data' }, { t: ' apud Fogiam', ruolo: null }],
  dettaglio: {
    id: 7, segmento: 3, documento: { id: 1, xml_id: 'd1', titolo: 'Privilegio', fonte: 'prova', versione: 1, dal: null, al: null },
    fonte_titolo: 'Cronaca di prova', start: 10, end: 40, testo: 'anno Domini MCCLXVI, indictione nona',
    contesto: { prima: 'Datum … ', data: 'anno Domini MCCLXVI, indictione nona', dopo: ' apud Fogiam' },
    del_passo: true, intorno: { inizio: 0, prima: 'Datum 𝔐 apud ', data: 'anno Domini MCCLXVI, indictione nona', dopo: ' apud Fogiam, regnante' },
    not_before: '1266-01-01', not_after: '1266-12-31', precisione: 'anno', certezza: 'high', metodo: 'rfm.date_nel_testo 0.1',
    evidenza: { indizione: { citata: 9, stile: 'bizantina', attesa: 9, concorda: true },
      stile_anno: { esito: 'intervallo', anno_scritto: 1266, ambito: 'Puglia', scelta: '', fonti: ['Cappelli 1930'], possibili: [
        { da: '1265-09-01', a: '1266-08-31', stili: ['bizantino'] }, { da: '1266-01-01', a: '1266-12-31', stili: ['moderno'] }] } },
    resp: 'non-marcati 0.1', stato: 'proposta', motivazione: '', decisa_da: null, decisa_il: null, creata_il: '2026-12-18T10:00:00Z',
  },
}
const WIKIDATA: api.VoceCoda = {
  ...comune, voce: 'wikidata:13', id: 13, tipo: 'wikidata', autore: 'Wikidata', stato_proprio: 'proposta',
  schede: [breve(4, 'Davide'), breve(5, 'Alessandro IV papa')],
  dettaglio: {
    id: 13, entita: 4, entita_scheda: breve(4, 'Davide'), archivio: 'wikidata', elemento: 'Q12345', revisione: null,
    letto_il: '2026-12-18T10:00:00Z', proprieta: 'P22', tipo: 'parentela', rapporto: 'padre', oggetto_qid: '', oggetto: 5,
    oggetto_scheda: breve(5, 'Alessandro IV papa'), etichetta: 'Alessandro IV papa', anno_da: null, anno_a: null, tempo: {}, rango: '',
    riferimenti: 2, stato: 'proposta', motivazione: '', decisa_da: null, decisa_il: null,
  } as unknown as api.DatoEsterno,
}
const relazione = (id: number, sog: string, ogg: string): api.VoceCoda => ({
  ...comune, voce: `relazione:${id}`, id, tipo: 'relazione', autore: 'rfm.relazioni.formule v0.2', quando: null, fonte: 'Cronaca di prova',
  stato_proprio: 'non verificato', schede: [breve(id * 10, sog), breve(id * 10 + 1, ogg)],
  contesto: [{ t: 'Galvanus', ruolo: 'soggetto' }, { t: ' frater ', ruolo: null }, { t: 'Manfredi', ruolo: 'oggetto' }, { t: ' venit.', ruolo: null }],
  dettaglio: {
    id, segment: 3, soggetto: breve(id * 10, sog), oggetto: breve(id * 10 + 1, ogg), tipo: 'fratello-di', tipo_etichetta: 'fratello o sorella di',
    livelli: ['parentela'], fonte: 'Cronaca di prova', documento: 'liber 1', documento_id: 2, versione: 1, origine: 'modulo',
    provenance: 'prov-inference', resp: 'rfm.relazioni.formule v0.2', cert: 'high', status: 'non verificato', nota: '', decisa_da: null,
    decisa_il: null, contesto: 'Galvanus frater Manfredi venit.', tipi_possibili: [{ codice: 'figlio-di', etichetta: 'figlio o figlia di' }],
  } as unknown as api.RelazioneInCoda,
})
const REL1 = relazione(5, 'Galvano Lancia', 'Manfredi di Svevia')
const doc = (id: number, titolo: string, fonte: string, versione: number): api.DocumentoBreve =>
  ({ id, xml_id: `d${id}`, titolo, fonte, versione, dal: '1266-02-26', al: '1266-02-26' })
const CONCORDANZA: api.VoceCoda = {
  ...comune, voce: 'concordanza:8', id: 8, tipo: 'concordanza', autore: 'rfm.concordanze 0.1', stato_proprio: 'proposta',
  fonte: 'Regesta Imperii ↔ Codice diplomatico',
  dettaglio: {
    id: 8, documento_a: doc(40, 'RI V,1 n. 4790', 'regesta', 2), documento_b: doc(41, 'CD n. 12', 'codice', 3), relazione: 'regesto',
    origine: 'proposta', tavola: 'rfm.concordanze 0.1', stato: 'proposta', motivazione: '', decisa_da: null, decisa_il: null,
    creata_il: '2026-12-18T10:00:00Z',
    evidenza: { data: 'stessa', giorni: 0, luogo: 'Foggia', persone_in_comune: ['Manfredi', 'Galvano Lancia'], contenimento_del_testo: 0.42,
      motivo: 'stessa data e stesso luogo, persone in comune' },
    estratti: { a: 'Manfred bestätigt dem Galvan Lancia…', b: 'Manfredus Dei gratia rex Sicilie…' },
    fonti: { a: 'Regesta Imperii', b: 'Codice diplomatico' },
    relazioni_possibili: [{ codice: 'stesso_atto', etichetta: 'stesso atto' }, { codice: 'regesto', etichetta: "regesto dell'atto" },
      { codice: 'copia', etichetta: 'copia o inserto' }, { codice: 'citato', etichetta: "citato nell'altro" }],
  },
}
const CONFLITTO: api.VoceCoda = {
  ...comune, voce: 'conflitto:4', id: 4, tipo: 'conflitto', autore: 'studiosa', fonte: 'Cronaca di prova', stato_proprio: 'da decidere',
  schede: [breve(70, 'Iacopo')], contesto: [{ t: 'heredes ', ruolo: null }, { t: 'Iacobi', ruolo: 'proposta' }, { t: ' de Fogia.', ruolo: null }],
  dettaglio: {
    id: 4, genere: 'menzione', caso: 'altra_scheda', perche: "la fonte ora riconduce le stesse parole a un'altra scheda",
    descrizione: '«Iacobi» → Iacopo', vale: 'fonte',
    decisione: { stato: 'convalidato', etichetta: 'Iacopo', parole: 'Iacobi', nota: 'lo dice il testamento', chi: 'studiosa', quando: '2026-12-10T10:00:00Z' },
    fonte_prima: [{ parole: 'Iacobi', etichetta: 'Iacopo', scheda: breve(70, 'Iacopo') }],
    fonte_ora: [{ parole: 'Iacobi', etichetta: 'Corrado Capece', scheda: breve(71, 'Corrado Capece') }],
    passo_prima: null, versione: 9, documento: 12, documento_titolo: 'Sezione II',
  },
}
const REL2 = relazione(6, 'Corrado', 'Manfredi di Svevia')
const VOC: api.Vocabolario = {
  livelli: [{ codice: 'parentela', etichetta: 'parentela e matrimonio' }, { codice: 'copresenza', etichetta: 'co-presenza nel testo' }],
  tipi: [
    { codice: 'unito-per-matrimonio', etichetta: 'legato per matrimonio a', inverso: 'legato per matrimonio a', livelli: ['parentela'], oggetto: 'persona', simmetrico: true, padre: null, generale: true, assegnabile: false },
    { codice: 'figlio-di', etichetta: 'figlio o figlia di', inverso: 'genitore di', livelli: ['parentela'], oggetto: 'persona', simmetrico: false, padre: null, generale: false, assegnabile: true },
    { codice: 'coniuge-di', etichetta: 'coniuge di', inverso: 'coniuge di', livelli: ['parentela'], oggetto: 'persona', simmetrico: true, padre: 'unito-per-matrimonio', generale: false, assegnabile: true }],
  regole: {},
}

let tutte: api.VoceCoda[] = []
/** La coda simulata: filtra per tipo e stato, conta per tipo senza la scelta dei tipi, come il server. */
function coda(p: Record<string, unknown>): api.PaginaCoda {
  const stato = String(p.stato ?? 'attesa')
  const tipi = String(p.tipi ?? '').split(',').filter(Boolean)
  const perStato = tutte.filter(v => ['', 'tutte'].includes(stato) || v.stato === stato)
  const per_tipo: api.PaginaCoda['per_tipo'] = {}
  for (const v of perStato) per_tipo[v.tipo] = (per_tipo[v.tipo] ?? 0) + 1
  const elenco = perStato.filter(v => !tipi.length || tipi.includes(v.tipo))
  const inizio = Number(p.inizio ?? 0)
  const quante = Number(p.quante ?? 40)
  return { totale: elenco.length, inizio, quante, per_tipo, risultati: structuredClone(elenco.slice(inizio, inizio + quante)) }
}
const esito = (decise: string[], errori: { voce: string; errore: string }[] = [], per_tipo = {}, prova = false): api.EsitoCoda =>
  ({ decise, errori, per_tipo, prova })

enableAutoUnmount(afterEach)
let larghezza = true
beforeEach(() => {
  get.mockReset(); post.mockReset(); elimina.mockReset(); azzeraSessione(); pr.fermaDaDecidere()
  sessione.value = { ...ADMIN }
  tutte = [SCHEDA, CITAZIONE, DATA, WIKIDATA, REL1, REL2].map(v => structuredClone(v))
  larghezza = true
  vi.stubGlobal('matchMedia', (q: string) => ({ matches: larghezza, media: q, addEventListener() {}, removeEventListener() {} }))
  get.mockImplementation(async (path: string, params: Record<string, unknown> = {}) => {
    if (path === 'proposte/coda/') return coda(params)
    if (path === 'livelli/') return VOC
    if (path === 'fonti/') return [{ id: 3, title: 'Cronaca di prova', attiva: true }, { id: 4, title: 'Spenta', attiva: false }]
    if (path === 'proposte/da-decidere/') return { schede: 1, citazioni: 1, date: 1, wikidata: 1, relazioni: 2, totale: 6 }
    if (path === 'decisioni/') return []
    if (path === 'sessione/') return { ...sessione.value }
    if (path === 'notifiche/conteggio/') return { non_lette: 0 }
    throw new Error(`404 – ${path}`)
  })
})
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); pr.fermaDaDecidere(); document.body.innerHTML = '' })

const AMM = '/amministrazione?scheda=proposte'
type W = Awaited<ReturnType<typeof monta>>['wrapper']
const titoli = (w: W) => w.findAll('.elenco .riga .titolo').map(t => t.text())
const aperta = (w: W) => w.find('.lato-dettaglio h3').text()
/** Un pulsante dal suo testo, fuori dagli stati («Accettate», «Rifiutate»). */
const pulsante = (w: W, inizio: string) => w.findAll('button').find(b => !b.element.closest('.stati') && b.text().startsWith(inizio))
const ultimaCoda = () => get.mock.calls.filter(c => c[0] === 'proposte/coda/').at(-1)![1] as Record<string, unknown>
const premi = async (key: string, opz: KeyboardEventInit = {}) => {
  document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...opz })); await attendi()
}

describe('Una casella sola per proposte e relazioni (REQ-UI-36)', () => {
  it('REQ-UI-36 REQ-MOD-10 REQ-MOD-13 REQ-ARR-32 REQ-ARR-17 tutti i tipi in un elenco, con i numeri; il dettaglio a fianco dice che cosa si propone', async () => {
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    expect(ultimaCoda()).toMatchObject({ tipi: '', stato: 'attesa', ordine: 'vecchie', inizio: 0, quante: 40 })
    expect(wrapper.findAll('.tipi .tipo').map(b => b.text())).toEqual(['Tutte 6', 'Conflitti –', 'Schede 1', 'Citazioni 1', 'Date 1', 'Archivi esterni 1', 'Concordanze –', 'Relazioni 2', 'Partecipazioni –', 'Titoli –'])
    expect(titoli(wrapper)).toEqual([
      'Carlo I d\'Angiò ricondotta a Karolus', '«Federicus Lancee» → Federico Lancia', '«anno Domini MCCLXVI, indictione nona» → 1266',
      'Davide: padre Alessandro IV papa', 'Galvano Lancia fratello o sorella di Manfredi di Svevia', 'Corrado fratello o sorella di Manfredi di Svevia',
    ])
    // su uno schermo largo la prima voce si apre da sola
    expect(aperta(wrapper)).toBe('Carlo I d\'Angiò ricondotta a Karolus')
    expect(wrapper.find('.lato-dettaglio .avvisi').text()).toBe('stessa frase')
    expect(wrapper.find('.lato-dettaglio .nota').text()).toBe('Nota di chi propone: regesti')
    expect(wrapper.find('.lato-dettaglio .effetti').text()).toContain('Accettando:')

    // citazione: il tratto proposto evidenziato nel passo e la marcatura che lascerebbe il posto
    await wrapper.findAll('.elenco .riga')[1].trigger('click'); await attendi()
    expect(wrapper.find('.lato-dettaglio mark.proposta').text()).toBe('Federicus Lancee')
    expect(wrapper.find('.lato-dettaglio .fatti').text()).toContain('«Federicus» → Federico')
    expect(wrapper.find('.lato-dettaglio a[href^="/lettore/7"]').exists()).toBe(true)

    // data: la data evidenziata, l'intervallo e l'indizione che concorda; la motivazione è sempre obbligatoria
    await wrapper.findAll('.elenco .riga')[2].trigger('click'); await attendi()
    expect(wrapper.find('.lato-dettaglio mark.data').text()).toBe('anno Domini MCCLXVI, indictione nona')
    expect(wrapper.find('.lato-dettaglio .fatti').text()).toContain('1266-01-01 – 1266-12-31')
    expect(wrapper.find('.lato-dettaglio .fatti').text()).toContain('citata 9, attesa 9 (bizantina): concorda')
    expect(wrapper.find('.lato-dettaglio .fatti').text()).toContain('incerto, anno scritto 1266: 1265-09-01 – 1266-08-31 (bizantino) oppure 1266-01-01 – 1266-12-31 (moderno) · Puglia')
    expect(wrapper.find('.lato-dettaglio .fatti').text()).toContain('Fonti: Cappelli 1930')
    expect(wrapper.find('.lato-dettaglio .motivo').text()).toContain('sempre obbligatoria')

    // wikidata: l'elemento e la proprietà
    await wrapper.findAll('.elenco .riga')[3].trigger('click'); await attendi()
    expect(wrapper.find('.lato-dettaglio .fatti a').attributes('href')).toBe('https://www.wikidata.org/wiki/Q12345')

    // relazione: soggetto e oggetto nel passo, origine, e i soli tipi adatti per correggerla
    await wrapper.findAll('.elenco .riga')[4].trigger('click'); await attendi()
    expect(wrapper.find('.lato-dettaglio mark.soggetto').text()).toBe('Galvanus')
    expect(wrapper.find('.lato-dettaglio mark.oggetto').text()).toBe('Manfredi')
    expect(wrapper.find('.lato-dettaglio .fatti').text()).toContain('dalle formule (inferenza)')
    expect(wrapper.findAll('select[aria-label="Tipo giusto della relazione"] option').map(o => o.text())).toEqual(['correggi il tipo…', 'figlio o figlia di'])
    expect(pulsante(wrapper, 'Convalida')).toBeTruthy()
  })

  it('REQ-UI-36 i filtri stanno nell\'indirizzo: tipo, stato, testo, scheda e ruolo, fonte; un tipo escluso si spegne', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const { wrapper, router } = await monta(ProposteCoda, {}, AMM)
    await wrapper.findAll('.tipi .tipo').find(b => b.text().startsWith('Relazioni'))!.trigger('click'); await attendi()
    expect(router.currentRoute.value.query).toMatchObject({ scheda: 'proposte', tipi: 'relazione' })
    expect(ultimaCoda()).toMatchObject({ tipi: 'relazione' })
    expect(titoli(wrapper)).toHaveLength(2)
    // per le relazioni ci sono anche livello e origine (la co-presenza non è un livello da rivedere)
    expect(wrapper.findAll('.filtri label').map(l => l.text().split(' ')[0])).toEqual(['Cerca', 'Fonte', 'Livello', 'Relazione', 'Origine'])
    expect(wrapper.findAll('.filtri select')[1].findAll('option').map(o => o.text())).toEqual(['tutti', 'parentela e matrimonio'])
    // solo le fonti attive
    expect(wrapper.findAll('.filtri select')[0].findAll('option').map(o => o.text())).toEqual(['tutte', 'Cronaca di prova'])
    await wrapper.findAll('.filtri select')[0].setValue('3'); await attendi()
    expect(ultimaCoda()).toMatchObject({ fonte: '3', tipi: 'relazione' })

    await pulsante(wrapper, 'Tutte')!.trigger('click'); await attendi()                       // «Tutte» dei tipi
    expect(router.currentRoute.value.query.tipi).toBeUndefined()
    await wrapper.findAll('.stati button').find(b => b.text() === 'Tutte')!.trigger('click'); await attendi()
    expect(router.currentRoute.value.query.stato).toBe('tutte')
    expect(ultimaCoda()).toMatchObject({ stato: 'tutte' })

    // la ricerca va nell'indirizzo poco dopo
    await wrapper.find('.cerca input').setValue('Manfredi')
    await vi.advanceTimersByTimeAsync(350); await attendi()
    expect(router.currentRoute.value.query.q).toBe('Manfredi')
    expect(ultimaCoda()).toMatchObject({ q: 'Manfredi' })

    // dalla scheda nel dettaglio: tutte le sue voci, come proposta o bersaglio
    await wrapper.find('button[aria-label="Solo le voci di Karolus"]').trigger('click'); await attendi()
    expect(router.currentRoute.value.query).toMatchObject({ entita: '2', entita_nome: 'Karolus' })
    expect(wrapper.find('.chip-scheda').text()).toContain('Scheda: Karolus')
    expect(ultimaCoda()).toMatchObject({ scheda: '2', ruolo: 'entrambe' })
    await wrapper.find('select[aria-label="Come compare la scheda"]').setValue('bersaglio'); await attendi()
    expect(ultimaCoda()).toMatchObject({ scheda: '2', ruolo: 'bersaglio' })

    // un tipo che i filtri escludono non si sceglie
    get.mockImplementationOnce(async () => ({ ...coda({ tipi: 'relazione' }), per_tipo: { relazione: 2 } }))
    await pulsante(wrapper, 'più vecchie prima')!.trigger('click'); await attendi()
    expect(ultimaCoda()).toMatchObject({ ordine: 'recenti' })
    const schede = wrapper.findAll('.tipi .tipo').find(b => b.text().startsWith('Schede'))!
    expect(schede.attributes('disabled')).toBeDefined()
    expect(schede.text()).toBe('Schede –')

    await pulsante(wrapper, 'Togli i filtri')!.trigger('click'); await attendi()
    expect(router.currentRoute.value.query).toEqual({ scheda: 'proposte', stato: 'tutte', ordine: 'recenti', voce: 'scheda:5' })
  })

  it('REQ-AGG-05 un conflitto con la fonte aggiornata: le tre letture a confronto, si tiene la decisione o si segue la fonte', async () => {
    const testo: api.VoceCoda = { ...structuredClone(CONFLITTO), voce: 'conflitto:5', id: 5, dettaglio: {
      ...CONFLITTO.dettaglio as api.Conflitto, id: 5, genere: 'relazione', descrizione: 'Galvano – fratello di – Manfredi', vale: 'decisione',
      decisione: { stato: 'convalidato', etichetta: 'fratello di', parole: '', nota: '', chi: '', quando: '' },
      fonte_prima: null, fonte_ora: [{ testo: 'Galvanus filius Manfredi' }], passo_prima: 'Galvanus frater Manfredi venit.' } }
    const vuoto: api.VoceCoda = { ...structuredClone(CONFLITTO), voce: 'conflitto:6', id: 6, stato: 'accettata', stato_proprio: 'tenuta la decisione',
      dettaglio: { ...CONFLITTO.dettaglio as api.Conflitto, id: 6, fonte_ora: [] } }
    tutte = [CONFLITTO, testo, vuoto, SCHEDA].map(v => structuredClone(v))
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    expect(wrapper.findAll('.tipi .tipo')[1].text()).toBe('Conflitti 2')
    expect(aperta(wrapper)).toBe('«Iacobi» → Iacopo')
    const c = wrapper.find('.lato-dettaglio .a-confronto')
    expect(c.findAll('dt').map(x => x.text())).toEqual(['La fonte diceva', 'Si era deciso', 'La fonte ora dice'])
    expect(c.find('dd.prima').text()).toBe('«Iacobi» → Iacopo')
    expect(c.find('dd.deciso').text()).toContain('convalidato')
    expect(c.find('dd.deciso').text()).toContain('«lo dice il testamento»')
    expect(c.find('dd.ora a').attributes('href')).toBe('/schede/71')
    expect(c.find('.intanto').text()).toContain('conta ciò che la fonte dice ora')
    expect(c.find('details').exists()).toBe(false)
    expect(wrapper.find('.lato-dettaglio a[href^="/lettore/9"]').exists()).toBe(true)
    // le due scelte si chiamano con il loro nome, e il motivo serve per tutte e due
    await pulsante(wrapper, 'Tieni la decisione')!.trigger('click')
    expect(post).not.toHaveBeenCalled()
    expect(wrapper.find('.lato-dettaglio .error').text()).toBe('Per questo tipo serve sempre una motivazione.')
    expect(wrapper.find('.lato-dettaglio .effetti').text()).toContain('Seguendo la fonte: vale ciò che la fonte dice adesso')
    await wrapper.find('.lato-dettaglio textarea').setValue('il curatore ha controllato')
    post.mockResolvedValueOnce(esito(['conflitto:4']))
    await pulsante(wrapper, 'Segui la fonte')!.trigger('click'); await attendi()
    expect(post).toHaveBeenCalledWith('proposte/coda/decidi/', { voci: ['conflitto:4'], esito: 'rifiuta', motivazione: 'il curatore ha controllato' })
    expect(wrapper.find('.avviso').text()).toBe('Seguita la fonte: «Iacobi» → Iacopo')
    // una relazione: il testo di prima si apre, ciò che non è registrato si dice
    expect(aperta(wrapper)).toBe('Galvano – fratello di – Manfredi')
    expect(wrapper.find('dd.prima').text()).toBe('non registrato')
    expect(wrapper.find('dd.ora').text()).toBe('Galvanus filius Manfredi')
    expect(wrapper.find('.a-confronto details').text()).toContain('Galvanus frater Manfredi venit.')
    expect(wrapper.find('.intanto').text()).toContain('conta la decisione già presa')
    // scegliendone solo di questo tipo anche le decisioni insieme hanno il loro nome
    await wrapper.find('.elenco input[type="checkbox"]').trigger('click'); await attendi()
    post.mockResolvedValueOnce(esito(['conflitto:5'], [], { conflitto: { decise: 1, saltate: 0 } }, true))
    await wrapper.findAll('.barra button').find(b => b.text() === 'Tieni la decisione…')!.trigger('click'); await attendi()
    expect(wrapper.find('.barra .anteprima').text()).toContain('tieni la decisione')
    // già sciolto: si legge come
    await wrapper.findAll('.stati button').find(b => b.text() === 'Accettate')!.trigger('click'); await attendi()
    expect(wrapper.find('.elenco .esito').text()).toBe('tenuta la decisione')
    expect(wrapper.find('dd.ora').text()).toBe('queste parole non sono più marcate')
    expect(pr.descrivi({ conflitti: 2, schede: 0, citazioni: 0, date: 0, totale: 2 })).toBe('2 proposte da decidere: 2 di decisioni in conflitto con la fonte')
  })

  it('REQ-AGG-05 deciso un conflitto escono anche quelli che la decisione ha messo a posto', async () => {
    const altro = (id: number): api.VoceCoda => ({ ...structuredClone(CONFLITTO), voce: `conflitto:${id}`, id,
      dettaglio: { ...CONFLITTO.dettaglio as api.Conflitto, id, descrizione: `conflitto ${id}` } })
    tutte = [structuredClone(CONFLITTO), altro(5), altro(6)]
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    await wrapper.find('.lato-dettaglio textarea').setValue('è lui')
    post.mockResolvedValueOnce({ ...esito(['conflitto:4']), chiuse: ['conflitto:5', 'conflitto:99'] })      // la 99 non è nell'elenco
    await pulsante(wrapper, 'Tieni la decisione')!.trigger('click'); await attendi()
    expect(wrapper.findAll('.tipi .tipo')[1].text()).toBe('Conflitti 1')
    expect(aperta(wrapper)).toBe('conflitto 6')
  })

  it('REQ-ARR-21 gli archivi esterni si filtrano per dato, nell\'indirizzo e nella richiesta', async () => {
    const { wrapper, router } = await monta(ProposteCoda, {}, `${AMM}&tipi=wikidata`)
    const dato = wrapper.findAll('.filtri label').find(l => l.text().startsWith('Dato'))!.find('select')
    expect(dato.findAll('option').map(o => o.text())).toEqual(['tutti', 'parentele', 'cariche', 'eventi', 'identificativi', 'luoghi'])
    await dato.setValue('identificativo'); await attendi()
    expect(router.currentRoute.value.query.dato).toBe('identificativo')
    expect(ultimaCoda()).toMatchObject({ tipi: 'wikidata', dato: 'identificativo' })
    await pulsante(wrapper, 'Togli i filtri')!.trigger('click'); await attendi()
    expect(router.currentRoute.value.query.dato).toBeUndefined()
  })

  it('REQ-ARR-21 il titolo di una voce dice l\'archivio di un identificativo e il codice di un elemento senza nome', () => {
    const voce = (d: Partial<api.DatoEsterno>) => ({ ...WIKIDATA, dettaglio: { ...WIKIDATA.dettaglio, oggetto_scheda: null, ...d } }) as api.VoceCoda
    expect(pr.titoloVoce(voce({ tipo: 'identificativo', rapporto: 'gnd', etichetta: '118577085' }))).toBe('Davide: GND 118577085')
    expect(pr.titoloVoce(voce({ tipo: 'carica', rapporto: 'carica', etichetta: '', oggetto_qid: 'Q1' }))).toBe('Davide: carica Q1')
  })

  it('REQ-UI-36 REQ-MOD-10 una decisione alla volta: le regole di ogni tipo, poi si passa da soli alla voce seguente', async () => {
    pr.avviaDaDecidere()
    const { wrapper, router } = await monta(ProposteCoda, {}, AMM)
    // rifiutare senza motivazione non parte
    await pulsante(wrapper, 'Rifiuta')!.trigger('click')
    expect(post).not.toHaveBeenCalled()
    expect(wrapper.find('.lato-dettaglio .error').text()).toBe('Per rifiutare serve una motivazione.')
    // accettare sì, con la motivazione se c'è; la voce esce e si apre la seguente
    post.mockResolvedValueOnce(esito(['scheda:5']))
    await wrapper.find('.lato-dettaglio textarea').setValue('confermato dai regesti')
    await pulsante(wrapper, 'Accetta')!.trigger('click'); await attendi()
    expect(post).toHaveBeenCalledWith('proposte/coda/decidi/', { voci: ['scheda:5'], esito: 'accetta', motivazione: 'confermato dai regesti' })
    expect(wrapper.find('.avviso').text()).toBe('Accettata: Carlo I d\'Angiò ricondotta a Karolus')
    expect(titoli(wrapper)).toHaveLength(5)
    expect(wrapper.findAll('.tipi .tipo')[2].text()).toBe('Schede 0')
    expect(aperta(wrapper)).toBe('«Federicus Lancee» → Federico Lancia')
    expect(router.currentRoute.value.query.voce).toBe('citazione:31')
    expect(wrapper.find('.lato-dettaglio textarea').element).toHaveProperty('value', '')   // la motivazione non passa alla voce seguente
    expect(get).toHaveBeenCalledWith('proposte/da-decidere/')                                  // il contatore si aggiorna

    // la data vuole sempre la motivazione
    await wrapper.findAll('.elenco .riga')[1].trigger('click'); await attendi()
    await pulsante(wrapper, 'Accetta')!.trigger('click')
    expect(wrapper.find('.lato-dettaglio .error').text()).toBe('Per questo tipo serve sempre una motivazione.')

    // correggere una relazione: tipo e nota; quello che il server non accetta si legge
    await wrapper.findAll('.elenco .riga')[3].trigger('click'); await attendi()
    await wrapper.find('select[aria-label="Tipo giusto della relazione"]').setValue('figlio-di')
    await pulsante(wrapper, 'Correggi')!.trigger('click')
    expect(wrapper.find('.lato-dettaglio .error').text()).toBe('Per correggere serve una nota.')
    await wrapper.find('.lato-dettaglio textarea').setValue('Galvano è zio')
    post.mockResolvedValueOnce(esito([], [{ voce: 'relazione:5', errore: 'ha già questo tipo' }]))
    await pulsante(wrapper, 'Correggi')!.trigger('click'); await attendi()
    expect(post).toHaveBeenLastCalledWith('proposte/coda/decidi/',
      { voci: ['relazione:5'], esito: 'correggi', motivazione: 'Galvano è zio', tipo_relazione: 'figlio-di' })
    expect(wrapper.find('.lato-dettaglio .error').text()).toBe('ha già questo tipo')
    expect(titoli(wrapper)).toHaveLength(5)
    post.mockRejectedValueOnce(new api.ErroreApi(400, 'rete assente'))
    await pulsante(wrapper, 'Convalida')!.trigger('click'); await attendi()
    expect(wrapper.find('.lato-dettaglio .error').text()).toBe('rete assente')
    post.mockResolvedValueOnce(esito(['relazione:5']))
    await pulsante(wrapper, 'Convalida')!.trigger('click'); await attendi()
    expect(wrapper.find('.avviso').text()).toBe('Convalidata: Galvano Lancia fratello o sorella di Manfredi di Svevia')
    expect(aperta(wrapper)).toBe('Corrado fratello o sorella di Manfredi di Svevia')
  })

  it('REQ-UI-36 i tasti: J e K scorrono, A accetta, R rifiuta, X sceglie (con Maiuscolo un intervallo), ? aiuta, Esc annulla', async () => {
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    await premi('j')
    expect(aperta(wrapper)).toBe('«Federicus Lancee» → Federico Lancia')
    await premi('k')
    expect(aperta(wrapper)).toBe('Carlo I d\'Angiò ricondotta a Karolus')
    await premi('?')
    expect(wrapper.find('.tasti').text()).toContain('sceglie la voce aperta')
    await premi('Escape')
    expect(wrapper.find('.tasti').exists()).toBe(false)

    // X sulla prima, poi Maiuscolo+X due voci più in basso: tre scelte, di tre tipi
    await premi('x')
    await premi('j'); await premi('j')
    await premi('X', { shiftKey: true })
    expect(wrapper.find('.barra .tutte').text()).toBe('3 scelte: 1 scheda, 1 citazione, 1 data nel testo')
    await premi('Escape')
    expect(wrapper.find('.barra .tutte').text()).toBe('Scegli le 6 mostrate')

    // R senza motivazione porta nel campo; A accetta e apre la seguente
    await premi('r')
    expect(post).not.toHaveBeenCalled()
    expect(wrapper.find('.lato-dettaglio .error').text()).toBe('Per rifiutare serve una motivazione.')
    await premi('k'); await premi('k')
    post.mockResolvedValueOnce(esito(['scheda:5']))
    await premi('a')
    expect(post).toHaveBeenCalledWith('proposte/coda/decidi/', { voci: ['scheda:5'], esito: 'accetta', motivazione: '' })
    expect(aperta(wrapper)).toBe('«Federicus Lancee» → Federico Lancia')
    // nei campi i tasti scrivono e basta
    const cerca = wrapper.find('.cerca input').element as HTMLInputElement
    cerca.dispatchEvent(new KeyboardEvent('keydown', { key: 'j', bubbles: true }))
    await attendi()
    expect(aperta(wrapper)).toBe('«Federicus Lancee» → Federico Lancia')
  })

  it('REQ-UI-36 più voci di tipi diversi: anteprima per tipo di che cosa si decide e che cosa si salta, poi la conferma', async () => {
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    const caselle = () => wrapper.findAll('.elenco input[type=checkbox]')
    expect(caselle()).toHaveLength(6)
    await caselle()[0].trigger('click')
    await caselle()[2].trigger('click', { shiftKey: true })                                   // intervallo
    await caselle()[4].trigger('click')
    expect(wrapper.find('.barra .tutte').text()).toBe('4 scelte: 1 scheda, 1 citazione, 1 data nel testo, 1 relazione')
    expect(pulsante(wrapper, 'Correggi…')).toBeUndefined()                                   // correggere solo se sono tutte relazioni
    expect(wrapper.find('.barra').text()).toContain('date, concordanze e dati da archivi esterni si decidono solo con una motivazione')

    // l'anteprima: nulla cambia ancora
    post.mockResolvedValueOnce(esito(['scheda:5', 'citazione:31'], [
      { voce: 'data:7', errore: 'serve una motivazione' }, { voce: 'relazione:5', errore: 'per rifiutare serve una motivazione' },
    ], { scheda: { decise: 1, saltate: 0 }, citazione: { decise: 1, saltate: 0 }, data: { decise: 0, saltate: 1 }, relazione: { decise: 0, saltate: 1 } }, true))
    await pulsante(wrapper, 'Accetta…')!.trigger('click'); await attendi()
    expect(post).toHaveBeenLastCalledWith('proposte/coda/decidi/',
      { voci: ['scheda:5', 'citazione:31', 'data:7', 'relazione:5'], esito: 'accetta', motivazione: '', anteprima: true })
    const anteprima = wrapper.find('.anteprima').text()
    expect(anteprima).toContain('Schede: si decidono 1 —')
    expect(anteprima).toContain('Date: si decidono 0, se ne saltano 1.')
    expect(wrapper.findAll('.saltate li').map(l => l.text())).toEqual(['saltate 1: serve una motivazione', 'saltate 1: per rifiutare serve una motivazione'])
    await pulsante(wrapper, 'Indietro')!.trigger('click')
    expect(wrapper.find('.anteprima').exists()).toBe(false)
    post.mockResolvedValueOnce(esito(['scheda:5', 'citazione:31'], [], { scheda: { decise: 1, saltate: 0 }, citazione: { decise: 1, saltate: 0 } }, true))
    await pulsante(wrapper, 'Accetta…')!.trigger('click'); await attendi()

    // la conferma: le decise escono, quelle saltate restano scelte
    post.mockResolvedValueOnce(esito(['scheda:5', 'citazione:31'], [
      { voce: 'data:7', errore: 'serve una motivazione' }, { voce: 'relazione:5', errore: 'per rifiutare serve una motivazione' }]))
    await pulsante(wrapper, 'Conferma: accetta 2')!.trigger('click'); await attendi()
    expect(post).toHaveBeenLastCalledWith('proposte/coda/decidi/',
      { voci: ['scheda:5', 'citazione:31', 'data:7', 'relazione:5'], esito: 'accetta', motivazione: '', anteprima: false })
    expect(wrapper.find('.resoconto').text()).toContain('Decise 2 voci; 2 non decise (restano scelte).')
    expect(titoli(wrapper)).toHaveLength(4)
    expect(wrapper.find('.barra .tutte').text()).toBe('2 scelte: 1 data nel testo, 1 relazione')
  })

  it('REQ-MOD-05 si filtra per tipo di relazione, in gerarchia; un tipo che raggruppa non si dà a una relazione', async () => {
    tutte = [relazione(100, 'Galvano Lancia', 'Manfredi di Svevia')]
    const { wrapper, router } = await monta(ProposteCoda, {}, `${AMM}&tipi=relazione`)
    const filtro = wrapper.findAll('.filtri label').find(l => l.text().startsWith('Relazione'))!.find('select')
    expect(filtro.findAll('option').map(o => o.element.textContent)).toEqual(['tutte', 'legato per matrimonio a', '\u2003coniuge di', 'figlio o figlia di'])
    await filtro.setValue('unito-per-matrimonio'); await attendi()
    expect(router.currentRoute.value.query.tipo_relazione).toBe('unito-per-matrimonio')
    expect(ultimaCoda()).toMatchObject({ tipo_relazione: 'unito-per-matrimonio' })
    await wrapper.find('.barra .tutte input').setValue(true)
    expect(wrapper.findAll('select[aria-label="Tipo giusto per le relazioni scelte"] option').map(o => o.attributes('value'))).toEqual(['', 'coniuge-di', 'figlio-di'])
    await pulsante(wrapper, 'Togli i filtri')!.trigger('click'); await attendi()
    expect(router.currentRoute.value.query.tipo_relazione).toBeUndefined()
  })

  it('REQ-UI-36 REQ-ARR-17 tutte le voci dei filtri, oltre quelle caricate; le relazioni si correggono insieme', async () => {
    tutte = Array.from({ length: 45 }, (_, i) => relazione(100 + i, `Persona ${i}`, 'Manfredi di Svevia'))
    const { wrapper } = await monta(ProposteCoda, {}, `${AMM}&tipi=relazione`)
    expect(titoli(wrapper)).toHaveLength(40)
    expect(pulsante(wrapper, 'Altre 5 (di 5)')).toBeTruthy()
    await wrapper.find('.barra .tutte input').setValue(true)
    expect(wrapper.find('.barra .tutte').text()).toBe('40 scelte: 40 relazioni')
    await pulsante(wrapper, 'Scegli tutte le 45 dei filtri')!.trigger('click')
    expect(wrapper.find('.barra .tutte').text()).toBe('45 scelte: 45 relazioni')
    // il tipo giusto, poi l'anteprima con i filtri al posto delle voci
    expect(pulsante(wrapper, 'Correggi…')!.attributes('disabled')).toBeDefined()
    await wrapper.find('select[aria-label="Tipo giusto per le relazioni scelte"]').setValue('figlio-di')
    await wrapper.find('input[aria-label="Motivazione per le voci scelte"]').setValue('lettura sbagliata di frater')
    post.mockResolvedValueOnce(esito([], [], { relazione: { decise: 45, saltate: 0 } }, true))
    await pulsante(wrapper, 'Correggi…')!.trigger('click'); await attendi()
    expect(post).toHaveBeenLastCalledWith('proposte/coda/decidi/', {
      filtri: { tipi: 'relazione', stato: 'attesa', q: '', scheda: '', ruolo: '', fonte: '', livello: '', tipo_relazione: '', origine: '', dato: '', ordine: 'vecchie' },
      esito: 'correggi', motivazione: 'lettura sbagliata di frater', tipo_relazione: 'figlio-di', anteprima: true,
    })
    expect(wrapper.find('.anteprima').text()).toContain('Relazioni: si correggono 45')
    // senza voci da decidere non si conferma
    expect(pulsante(wrapper, 'Conferma: correggi 0')!.attributes('disabled')).toBeDefined()
    post.mockResolvedValueOnce(esito(Array.from({ length: 45 }, (_, i) => `relazione:${100 + i}`), [], { relazione: { decise: 45, saltate: 0 } }, true))
    await pulsante(wrapper, 'Indietro')!.trigger('click')
    await pulsante(wrapper, 'Correggi…')!.trigger('click'); await attendi()
    tutte = []
    post.mockResolvedValueOnce(esito(Array.from({ length: 45 }, (_, i) => `relazione:${100 + i}`)))
    await pulsante(wrapper, 'Conferma: correggi 45')!.trigger('click'); await attendi()
    expect(wrapper.find('.resoconto').text()).toContain('Decise 45 voci')
    expect(wrapper.find('.vuota').exists()).toBe(true)
  })

  it('REQ-UI-36 REQ-MOD-10 REQ-MOD-13 chi non amministra vede le sue proposte e il loro esito, e ritira le sue', async () => {
    sessione.value = { ...STUDIOSA }
    tutte = [structuredClone(SCHEDA), { ...structuredClone(CITAZIONE), stato: 'rifiutata', stato_proprio: 'rifiutata', motivazione: 'è il padre',
      decisa_da: 'admin', decisa_il: '2026-12-18T12:00:00Z' }, structuredClone(CITAZIONE)]
    tutte[2].voce = 'citazione:32'; tutte[2].id = 32
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    expect(ultimaCoda()).toMatchObject({ stato: 'tutte' })
    expect(get).not.toHaveBeenCalledWith('livelli/')
    expect(wrapper.find('h2').text()).toBe('Le mie proposte')
    expect(wrapper.findAll('.tipi .tipo').map(b => b.text().split(' ')[0])).toEqual(['Tutte', 'Schede', 'Citazioni'])
    expect(wrapper.find('.elenco input[type=checkbox]').exists()).toBe(false)
    expect(wrapper.find('.barra').exists()).toBe(false)
    expect(wrapper.find('.lato-dettaglio').text()).toContain('In attesa della decisione di un amministratore.')
    expect(pulsante(wrapper, 'Accetta')).toBeUndefined()
    await premi('a')
    expect(post).not.toHaveBeenCalled()
    await wrapper.findAll('.elenco .riga')[1].trigger('click'); await attendi()
    expect(wrapper.find('.lato-dettaglio .decisa').text()).toContain('rifiutata da admin')
    expect(wrapper.find('.lato-dettaglio .decisa').text()).toContain('è il padre')
    expect(wrapper.findAll('.elenco .riga')[1].find('.esito').text()).toBe('rifiutata')
    await wrapper.findAll('.elenco .riga')[2].trigger('click'); await attendi()
    await pulsante(wrapper, 'Ritira la proposta')!.trigger('click'); await attendi()
    expect(elimina).toHaveBeenCalledWith('proposte-citazioni/32/')
    expect(wrapper.find('.avviso').text()).toBe('Ritirata: «Federicus Lancee» → Federico Lancia')
  })

  it('REQ-UI-36 sul telefono il dettaglio prende il posto dell\'elenco e «← Elenco» torna indietro; errori e casella vuota', async () => {
    larghezza = false
    const { wrapper, router } = await monta(ProposteCoda, {}, AMM)
    expect(wrapper.find('.lato-dettaglio h3').exists()).toBe(false)                          // niente si apre da solo
    expect(wrapper.find('.casella').classes()).not.toContain('con-dettaglio')
    await wrapper.findAll('.elenco .riga')[1].trigger('click'); await attendi()
    expect(wrapper.find('.casella').classes()).toContain('con-dettaglio')
    expect(router.currentRoute.value.query.voce).toBe('citazione:31')
    await pulsante(wrapper, 'Elenco')!.trigger('click'); await attendi()
    expect(router.currentRoute.value.query.voce).toBeUndefined()
    await wrapper.findAll('.elenco .riga')[1].trigger('click'); await attendi()
    await premi('Escape')
    expect(router.currentRoute.value.query.voce).toBeUndefined()

    tutte = []
    const vuota = (await monta(ProposteCoda, {}, AMM)).wrapper
    expect(vuota.find('.vuota').text()).toContain('Niente da decidere')
    get.mockRejectedValue(new Error('rete assente'))
    const rotta = (await monta(ProposteCoda, {}, AMM)).wrapper
    expect(rotta.find('.error').text()).toBe('rete assente')
  })
})

describe('Partecipazioni agli atti e titoli (REQ-MOD-03)', () => {
  const attributo = (tipo: 'partecipazione' | 'titolo', id: number, valore: string, altri: [string, string][]): api.VoceCoda => ({
    ...comune, voce: `${tipo}:${id}`, id, tipo, autore: 'rfm.relazioni.formule v0.2', quando: null, fonte: 'Cronaca di prova',
    stato_proprio: 'non verificato', schede: [breve(3, 'Gervasio de Matino')],
    contesto: [{ t: 'Gervasius', ruolo: 'soggetto' }, { t: ', ', ruolo: null }, { t: 'mil.', ruolo: tipo === 'titolo' ? 'titolo' : null }],
    dettaglio: {
      id, segment: 3, soggetto: breve(3, 'Gervasio de Matino'), valore, valore_etichetta: valore,
      valore_significato: tipo === 'partecipazione' ? 'a chi l\'atto è indirizzato' : '', valore_proposto: '', documento: 'Mandato 12',
      documento_id: 2, versione: 1, origine: 'modulo', resp: 'rfm.relazioni.formule v0.2', cert: 'high', status: 'non verificato',
      not_before: '1239-10-05', not_after: '1239-10-05', luogo: '', valori_possibili: altri.map(([codice, etichetta]) => ({ codice, etichetta })),
    },
  })
  const TITOLO = attributo('titolo', 41, 'cavaliere', [['notaio', 'notaio'], ['giudice', 'giudice']])
  const TITOLO2 = attributo('titolo', 42, 'giudice', [['notaio', 'notaio'], ['cavaliere', 'cavaliere']])
  const PARTE = attributo('partecipazione', 40, 'destinatario', [['testimone', 'testimone'], ['scrittore', 'notaio o scrittore']])

  it('REQ-MOD-03 REQ-VAL-G9 il passo con la persona e il titolo, il significato del ruolo, il Lettore e l\'effetto di ogni scelta', async () => {
    tutte = [PARTE, TITOLO].map(v => structuredClone(v))
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    expect(titoli(wrapper)).toEqual(['Gervasio de Matino, destinatario: Mandato 12', 'Gervasio de Matino: cavaliere'])
    expect(wrapper.find('.lato-dettaglio .fatti').text()).toContain('a chi l\'atto è indirizzato')
    expect(wrapper.find('.lato-dettaglio .effetti').text()).toContain('non crea legami nelle reti')
    await wrapper.findAll('.elenco .riga')[1].trigger('click'); await attendi()
    expect(wrapper.find('.lato-dettaglio .passo mark.titolo').text()).toBe('mil.')
    expect(wrapper.find('.lato-dettaglio .legenda').text()).toContain('è detto')
    expect(wrapper.find('.lato-dettaglio a.apri').attributes('href')).toBe('/lettore/1?documento=2')
  })

  it('REQ-MOD-03 si convalida senza nota; per correggere servono la voce del vocabolario e una nota', async () => {
    tutte = [PARTE, TITOLO].map(v => structuredClone(v))
    post.mockImplementation(async (_: string, d: { voci: string[] }) => esito(d.voci))
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    await wrapper.find('select[aria-label="Ruolo giusto nell\'atto"]').setValue('testimone')
    await pulsante(wrapper, 'Correggi')!.trigger('click'); await attendi()
    expect(post).not.toHaveBeenCalled()
    expect(wrapper.find('.lato-dettaglio [role=alert]').text()).toBe('Per correggere serve una nota.')
    await wrapper.find('.lato-dettaglio textarea').setValue('sottoscrive')
    await pulsante(wrapper, 'Correggi')!.trigger('click'); await attendi()
    expect(post).toHaveBeenLastCalledWith('proposte/coda/decidi/',
      { voci: ['partecipazione:40'], esito: 'correggi', motivazione: 'sottoscrive', valore_corretto: 'testimone' })
    expect(aperta(wrapper)).toBe('Gervasio de Matino: cavaliere')
    await premi('a')
    expect(post).toHaveBeenLastCalledWith('proposte/coda/decidi/', { voci: ['titolo:41'], esito: 'accetta', motivazione: '' })
    expect(wrapper.find('.avviso').text()).toBe('Convalidato: Gervasio de Matino: cavaliere')
  })

  it('REQ-MOD-03 REQ-UI-35 più titoli si correggono insieme; con tipi diversi no', async () => {
    tutte = [PARTE, TITOLO, TITOLO2].map(v => structuredClone(v))
    post.mockImplementation(async (_: string, d: { voci: string[]; anteprima?: boolean }) =>
      esito(d.voci, [], { titolo: { decise: d.voci.length, saltate: 0 } }, d.anteprima))
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    const caselle = wrapper.findAll('.elenco input[type=checkbox]')
    const scelta = 'select[aria-label="Titolo giusto per le voci scelte"]'
    await caselle[1].trigger('click'); await caselle[2].trigger('click')
    expect(wrapper.findAll(`${scelta} option`).map(o => o.text())).toEqual(['correggi il titolo…', 'cavaliere', 'giudice', 'notaio'])
    await wrapper.find(scelta).setValue('notaio')
    await wrapper.find('.barra .motivo').setValue('riletti')
    await pulsante(wrapper, 'Correggi…')!.trigger('click'); await attendi()
    expect(post).toHaveBeenLastCalledWith('proposte/coda/decidi/',
      { voci: ['titolo:41', 'titolo:42'], esito: 'correggi', motivazione: 'riletti', valore_corretto: 'notaio', anteprima: true })
    await pulsante(wrapper, 'Indietro')!.trigger('click')
    await wrapper.findAll('.elenco input[type=checkbox]')[0].trigger('click')
    expect(wrapper.find(scelta).exists()).toBe(false)
  })
})

describe('Correggere una data proposta (REQ-UI-41)', () => {
  it('REQ-UI-41 il tratto si allunga una parola alla volta e la data si riscrive; accettata, parte corretta', async () => {
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    await wrapper.findAll('.elenco .riga')[2].trigger('click'); await attendi()
    await premi('c')
    const riquadro = () => wrapper.find('.correggi-data')
    expect(riquadro().find('mark').text()).toBe('anno Domini MCCLXVI, indictione nona')
    expect(pulsante(wrapper, 'Accetta')!.text()).toBe('Accetta A')                     // nulla di cambiato: si accetta com'è
    await wrapper.find('button[aria-label="Aggiungi una parola alla fine"]').trigger('click')
    await wrapper.find('button[aria-label="Aggiungi una parola alla fine"]').trigger('click')
    await wrapper.find('button[aria-label="Togli una parola all\'inizio"]').trigger('click')
    expect(riquadro().find('mark').text()).toBe('Domini MCCLXVI, indictione nona apud Fogiam,')
    const [dal, al] = riquadro().findAll('input')
    await dal.setValue('10/8/1265'); await al.setValue('1264')
    expect(riquadro().find('.error').text()).toContain('prima dell\'inizio')
    await wrapper.find('.motivo textarea').setValue('riletto')
    await pulsante(wrapper, 'Accetta')!.trigger('click')
    expect(post).not.toHaveBeenCalled()                                                  // una data che non si legge non parte
    await al.setValue('1266')
    expect(riquadro().text()).toContain('1265-08-10 – 1266-12-31')
    post.mockResolvedValueOnce(esito(['data:7']))
    await pulsante(wrapper, 'Accetta corretta')!.trigger('click'); await attendi()
    // le posizioni sono in caratteri, come nel server: 𝔐 conta uno
    expect(post).toHaveBeenCalledWith('proposte/coda/decidi/', { voci: ['data:7'], esito: 'correggi', motivazione: 'riletto',
      data_corretta: { start: 18, end: 62, da: '1265-08-10', a: '1266-12-31' } })
    expect(wrapper.find('.avviso').text()).toContain('Corretta')
    expect(wrapper.find('.correggi-data').exists()).toBe(false)
  })

  it('REQ-UI-41 annullata la correzione la data si accetta com\'è; una voce corretta mostra la lettura di prima', async () => {
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    await wrapper.findAll('.elenco .riga')[2].trigger('click'); await attendi()
    await pulsante(wrapper, 'Correggi')!.trigger('click')
    await wrapper.find('.correggi-data input').setValue('1270')
    await pulsante(wrapper, 'Annulla la correzione')!.trigger('click')
    await wrapper.find('.motivo textarea').setValue('va bene')
    post.mockResolvedValueOnce(esito(['data:7']))
    await pulsante(wrapper, 'Accetta')!.trigger('click'); await attendi()
    expect(post).toHaveBeenCalledWith('proposte/coda/decidi/', { voci: ['data:7'], esito: 'accetta', motivazione: 'va bene' })

    const decisa = structuredClone(DATA) as api.VoceCoda & { tipo: 'data' }
    decisa.stato = 'accettata'
    decisa.dettaglio.evidenza.proposta = { testo: 'anno Domini', not_before: '1256-01-01', not_after: '1256-12-31' }
    tutte = [decisa]
    const altra = await monta(ProposteCoda, {}, `${AMM}&stato=accettata`)
    await attendi()
    expect(altra.wrapper.find('.lato-dettaglio .fatti').text()).toContain('«anno Domini», 1256-01-01 – 1256-12-31')
  })
})

describe('Proposte e relazioni in Amministrazione (REQ-UI-36)', () => {
  it('REQ-UI-36 REQ-MOD-08 una scheda sola «Proposte»; il vecchio indirizzo delle relazioni porta lì; le mie decisioni a parte', async () => {
    const { wrapper, router } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=relazioni')
    await attendi()
    expect(router.currentRoute.value.query).toEqual({ scheda: 'proposte', tipi: 'relazione', voce: 'relazione:5' })
    expect(wrapper.findAll('[role="tab"]').map(t => t.text()).some(t => t.startsWith('Relazioni'))).toBe(false)
    expect(wrapper.find('.coda').exists()).toBe(true)
    await wrapper.find('a[href*="vista=decisioni"]').trigger('click'); await attendi()
    expect(router.currentRoute.value.query.vista).toBe('decisioni')
    expect(wrapper.findComponent(MieDecisioni).exists()).toBe(true)
    expect(wrapper.find('.coda').exists()).toBe(false)
  })

  it('REQ-MOD-08 le mie decisioni sulle schede, con l\'esito della proposta', async () => {
    get.mockImplementation(async () => [{ id: 1, entita: 1, entita_scheda: CARLO, tipo: 'unisci', bersaglio: 2, bersaglio_scheda: KAROLUS,
      nota: 'regesti', avvisi: [], creata_il: '', aggiornata_il: '', proposta: { id: 5, stato: 'rifiutata', motivazione: 'persone diverse' } }])
    const { wrapper } = await monta(MieDecisioni)
    expect(wrapper.find('tbody tr').text()).toContain('ricondotta a Karolus')
    expect(wrapper.find('tbody tr').text()).toContain('rifiutata · persone diverse')
    expect(wrapper.find('.barra-proposta').exists()).toBe(false)
    get.mockRejectedValue(new Error('rete assente'))
    expect((await monta(MieDecisioni)).wrapper.find('.error').text()).toBe('rete assente')
  })

  it('REQ-MOD-15 le mie decisioni si filtrano, si propongono più insieme e si annullano', async () => {
    const mia = (id: number, over: object = {}) => ({ id, entita: id, entita_scheda: breve(id, `Scheda ${id}`), tipo: 'escludi', bersaglio: null,
      bersaglio_scheda: null, nota: '', avvisi: [], creata_il: '', aggiornata_il: '2026-12-26T10:00:00Z', proposta: null, ...over })
    let mie = [mia(1), mia(2, { nota: 'regesti' }), mia(3, { proposta: { id: 7, stato: 'in attesa', motivazione: '' } }),
      mia(4, { proposta: { id: 8, stato: 'rifiutata', motivazione: 'è storico' } })]
    get.mockImplementation(async (path: string) => {
      if (path === 'decisioni/') return mie
      if (path === 'proposte/da-decidere/') return { schede: 3, citazioni: 0, date: 0, totale: 3 }
      throw new Error(`404 – ${path}`)
    })
    const { wrapper } = await monta(MieDecisioni)
    const filtri = () => wrapper.findAll('.filtri-decisioni button')
    expect(filtri().map(b => b.text())).toEqual(['Tutte 4', 'Mai proposte 2', 'In attesa di risposta 1', 'Rifiutate 1'])
    // quella in attesa non si sceglie; «tutte» prende le altre
    expect(wrapper.findAll('tbody input')).toHaveLength(3)
    await wrapper.find('thead input').trigger('change')
    expect(pulsante(wrapper, 'Proponi 3 decisioni')).toBeTruthy()
    // cambiando filtro la scelta riparte
    await filtri()[1].trigger('click')
    expect(wrapper.findAll('tbody tr')).toHaveLength(2)
    expect(wrapper.find('.barra-proposta').exists()).toBe(false)
    await wrapper.findAll('tbody input')[1].setValue(true)
    expect(wrapper.find('.barra-proposta input').exists()).toBe(false)          // ha già la sua nota
    await wrapper.findAll('tbody input')[0].setValue(true)
    await wrapper.find('.barra-proposta input').setValue(' figure leggendarie ')
    post.mockImplementationOnce(async () => {
      mie = [mia(1, { proposta: { id: 9, stato: 'in attesa', motivazione: '' } }), ...mie.slice(1)]
      return { proposte: [{}], errori: [{ id: 2, errore: 'c\'è già una proposta in attesa per questa decisione' }, { id: 99, errore: 'decisione inesistente' }] }
    })
    await pulsante(wrapper, 'Proponi 2')!.trigger('click'); await attendi()
    expect(post).toHaveBeenCalledWith('decisioni/proponi/', { ids: [2, 1], nota: 'figure leggendarie' })
    expect(wrapper.find('[role=status]').text()).toMatch(/^Proposta inviata: /)
    expect(wrapper.findAll('[role=alert] li').map(l => l.text())).toEqual([
      'Scheda 2 esclusa dalle reti: c\'è già una proposta in attesa per questa decisione', 'Decisione 99: decisione inesistente'])
    expect(filtri()[2].text()).toBe('In attesa di risposta 2')
    // annullare non ritira la proposta già inviata, e lo si dice
    await filtri()[2].trigger('click')
    mie = mie.filter(x => x.id !== 1)
    await wrapper.find('tbody button').trigger('click'); await attendi()
    expect(elimina).toHaveBeenCalledWith('decisioni/1/')
    expect(wrapper.find('[role=status]').text()).toContain('resta all\'amministratore')
    elimina.mockRejectedValueOnce(new Error('rete assente'))
    await wrapper.find('tbody button').trigger('click'); await attendi()
    expect(wrapper.find('.error').text()).toBe('rete assente')
    await filtri()[3].trigger('click')
    await wrapper.find('tbody input').setValue(true)
    post.mockRejectedValueOnce(new Error('server occupato'))
    await pulsante(wrapper, 'Proponi all\'amministratore')!.trigger('click'); await attendi()
    expect(wrapper.find('.error').text()).toBe('server occupato')
    mie = []
    expect((await monta(MieDecisioni)).wrapper.text()).toContain('Si prendono dalla pagina di una scheda')
  })

  it('REQ-VAL-32 REQ-UI-36 una concordanza: i due documenti affiancati con le prove; accettando si può cambiare la relazione', async () => {
    tutte = [structuredClone(CONCORDANZA)]
    const { wrapper } = await monta(ProposteCoda, {}, AMM)
    expect(titoli(wrapper)).toEqual(["RI V,1 n. 4790 ↔ CD n. 12: regesto dell'atto"])
    const lati = wrapper.findAll('.lato-dettaglio .coppia section')
    expect(lati.map(l => l.find('h4').text())).toEqual(['RI V,1 n. 4790', 'CD n. 12'])
    expect(lati[1].find('a').attributes('href')).toBe('/lettore/3?documento=41')
    expect(lati[0].text()).toContain('Regesta Imperii · 1266-02-26')
    const fatti = wrapper.find('.lato-dettaglio .fatti').text()
    expect(fatti).toContain('stessa data e stesso luogo')
    expect(fatti).toContain('Manfredi, Galvano Lancia')
    expect(fatti).toContain('42% del più breve')
    expect(wrapper.find('.lato-dettaglio .motivo').text()).toContain('sempre obbligatoria')
    // senza motivazione non parte nulla
    await pulsante(wrapper, 'Accetta')!.trigger('click'); await attendi()
    expect(post).not.toHaveBeenCalled()
    expect(wrapper.find('.lato-dettaglio [role=alert]').text()).toContain('serve sempre una motivazione')
    await wrapper.find('.lato-dettaglio textarea').setValue('stesso atto: il regesto è dell\'originale')
    await wrapper.find('select[aria-label="Relazione tra i due documenti"]').setValue('stesso_atto')
    post.mockResolvedValueOnce(esito(['concordanza:8']))
    await pulsante(wrapper, 'Accetta')!.trigger('click'); await attendi()
    expect(post).toHaveBeenCalledWith('proposte/coda/decidi/', { voci: ['concordanza:8'], esito: 'accetta',
      motivazione: 'stesso atto: il regesto è dell\'originale', relazione_concordanza: 'stesso_atto' })
    expect(pr.descrivi({ schede: 0, citazioni: 0, date: 0, concordanze: 2, totale: 2 })).toBe('2 proposte da decidere: 2 di concordanze tra documenti')
  })
})

describe('REQ-ARR-11 una menzione tra schede omonime', () => {
  it('REQ-ARR-11 mostra certezza, candidate con le prove e la probabilità che non sia nessuna', async () => {
    if (CITAZIONE.tipo !== 'citazione') throw new Error('serve una citazione')
    const scelta: api.SceltaTraOmonime = {
      codice: 'disambiguazione', livello: 'info', messaggio: '', modulo: 'disambiguazione 0.1', certezza: 'medium', probabilita: 0.84, nessuna: 0.12,
      candidate: [
        { id: 24, label: 'Regno di Sicilia', probabilita: 0.84, prove: [{ nome: 'che cosa è il luogo', valore: 'il testo dice «regno»', peso: 2.5 }] },
        { id: 111, label: 'Sicilia', probabilita: 0.04, prove: [{ nome: 'frequenza della forma', valore: '3 altre menzioni con questo nome', peso: -1.5 }] }],
    }
    const voce: api.VoceCoda = { ...CITAZIONE, avvisi: [], dettaglio: { ...CITAZIONE.dettaglio, avvisi: [scelta] } }
    const { wrapper } = await monta(VoceProposta, { voce, amministratore: true })
    const fatti = wrapper.find('.fatti').text()
    expect(fatti).toContain('media · 84%')
    expect(fatti).toContain('che cosa è il luogo: il testo dice «regno» (+2,5)')
    expect(fatti).toContain('(−1,5)')
    expect(fatti).toContain('Nessuna di queste 12%')
    expect(wrapper.find('.omonime a').attributes('href')).toContain('/schede/24')
    expect(wrapper.find('.avvisi').exists()).toBe(false)
    // una proposta di chi legge non ha candidate
    const altra = await monta(VoceProposta, { voce: CITAZIONE, amministratore: true })
    expect(altra.wrapper.find('.omonime').exists()).toBe(false)
  })
})

describe('REQ-ARR-36 una citazione con il tipo sbagliato', () => {
  it('REQ-ARR-36 dice che cosa indica il nome, con le prove e Wikidata', async () => {
    if (CITAZIONE.tipo !== 'citazione') throw new Error('serve una citazione')
    const avviso: api.TipoDellaCitazione = {
      codice: 'tipo-citazioni', livello: 'info', messaggio: '', modulo: 'tipo-citazioni 0.1', certezza: 'high', tipo: 'group',
      prove: ['desinenza del plurale «-orum»'], wikidata: [{ id: 'Q142', scheda: 'Francia', tipo: 'place' }],
    }
    const voce: api.VoceCoda = { ...CITAZIONE, avvisi: [], dettaglio: { ...CITAZIONE.dettaglio, avvisi: [avviso], entita: null, entita_scheda: null, nuova_label: 'Francesi', nuova_kind: 'group' } }
    const { wrapper } = await monta(VoceProposta, { voce, amministratore: true })
    const fatti = wrapper.find('.fatti').text()
    expect(fatti).toContain('un popolo o un gruppo · certezza alta')
    expect(fatti).toContain('desinenza del plurale «-orum»')
    expect(fatti).toContain('Francesi (gruppo)')
    const collegamento = wrapper.find('.fatti a[href*="Q142"]')
    expect(collegamento.attributes('target')).toBe('_blank')
  })
})
