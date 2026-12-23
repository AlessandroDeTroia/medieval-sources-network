// Versioni in uso (REQ-AGG-08), confronto con la precedente (REQ-VAL-16) e schema dichiarato (REQ-VAL-11).
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import ConfrontoVersione from '../src/components/ConfrontoVersione.vue'
import VersioniInUso from '../src/components/VersioniInUso.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import { cambiRete, cambiamenti, piuRecente } from '../src/versioni'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

const RIASSUNTO: api.RiassuntoConfronto = {
  precedente: '5', stesso_testo: true, documenti_rimossi: 0, documenti_aggiunti: 0, segmenti_cambiati: 0,
  segmenti_rimossi: 0, segmenti_aggiunti: 0, menzioni_rimosse: 0, menzioni_aggiunte: 0, cambio_tipo: 556,
  cambio_voce: 244, identificativi_persi: 0, indicatori_peggiorati: 1,
}
function stato(over: Partial<api.StatoVersioni> = {}): api.StatoVersioni {
  return { fonte: 3, titolo: 'Saba Malaspina', slug: 'saba', portale: 'Textor', in_uso: 6, ultima: 6, fissata: false,
    motivo: '', scelta_il: null, scelta_da: null,
    versioni: [{ id: 6, etichetta: '6', importata: '2026-12-12T10:00:00Z', esito: 'in quarantena', conformita_schema: 1,
                 confronto: RIASSUNTO },
               { id: 5, etichetta: '5', importata: '2026-12-01T10:00:00Z', esito: 'in quarantena', conformita_schema: null,
                 confronto: null }], ...over }
}

beforeEach(() => { get.mockReset(); post.mockReset(); azzeraSessione() })

describe('Frasi del confronto', () => {
  it('REQ-VAL-16 cambiamenti dal più grave, prima versione e confronto non riuscito', () => {
    expect(cambiamenti(RIASSUNTO)).toEqual(['stesso testo', '556 menzioni cambiano tipo',
      '244 menzioni passano a un\'altra voce', '1 indicatore peggiora'])
    expect(cambiamenti(null)).toEqual([])
    expect(cambiamenti({ precedente: '1', errore: 'file assente' })).toEqual(['confronto non riuscito: file assente'])
    expect(cambiamenti({ precedente: '1', stesso_testo: true })).toEqual(['nessun cambiamento nel testo né nelle menzioni'])
    expect(cambiamenti({ precedente: '1', documenti_rimossi: 1, segmenti_rimossi: 2, segmenti_cambiati: 1, menzioni_rimosse: 1,
      cambio_voce: 1, identificativi_persi: 2, documenti_aggiunti: 2, segmenti_aggiunti: 1, menzioni_aggiunte: 3 }))
      .toEqual(['1 documento rimosso', '2 segmenti rimossi', 'testo cambiato in 1 segmento', '1 menzione rimossa',
        '1 menzione passa a un\'altra voce', '2 voci perdono identificativi esterni', '2 documenti nuovi',
        '1 segmento nuovo', '3 menzioni nuove'])
  })
  it('REQ-AGG-08 la versione più recente si indica solo quando ne è fissata una precedente', () => {
    expect(piuRecente(stato())).toBeNull()
    expect(piuRecente(stato({ in_uso: 5, fissata: true }))?.id).toBe(6)
  })
})

describe('Pannello «Versioni in uso»', () => {
  it('REQ-AGG-07 REQ-AGG-08 si consulta senza poter cambiare: in uso l\'ultima, con i cambiamenti di ogni versione', async () => {
    get.mockResolvedValue([stato()])
    const { wrapper } = await monta(VersioniInUso)
    expect(wrapper.text()).toContain('In uso l\'ultima versione importata')
    expect(wrapper.text()).toContain('Solo gli amministratori possono cambiarla')
    expect(wrapper.text()).toContain('556 menzioni cambiano tipo')
    expect(wrapper.text()).toContain('È la prima versione')
    expect(wrapper.find('input[type=radio]').exists()).toBe(false)
    expect(wrapper.find('.versione.in-uso').text()).toContain('in uso')
  })

  it('REQ-AGG-08 l\'amministratore fissa una versione precedente solo con il motivo, poi torna all\'ultima', async () => {
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    get.mockResolvedValue([stato()])
    post.mockResolvedValueOnce(stato({ in_uso: 5, fissata: true, motivo: 'verifica degli etnonimi', scelta_da: 'admin',
      scelta_il: '2026-12-13T00:00:00Z' }))
    const { wrapper } = await monta(VersioniInUso)
    const bottone = () => wrapper.find('form button')
    expect(bottone().attributes('disabled')).toBeDefined()                     // nulla è cambiato
    await wrapper.findAll('input[type=radio]')[1].setValue(true)
    expect(wrapper.find('textarea').exists()).toBe(true)
    expect(bottone().attributes('disabled')).toBeDefined()                     // manca il motivo
    await wrapper.find('textarea').setValue('verifica degli etnonimi')
    await wrapper.find('form').trigger('submit')
    await vi.waitFor(() => expect(post).toHaveBeenCalledWith('fonti/3/versione-in-uso/',
      { versione: 5, motivo: 'verifica degli etnonimi' }))
    await vi.waitFor(() => expect(wrapper.find('.avviso').text()).toContain('Esiste una versione più recente: 6'))
    expect(wrapper.text()).toContain('Versione fissata.')
    post.mockResolvedValueOnce(stato())
    await wrapper.findAll('input[type=radio]')[0].setValue(true)
    expect(bottone().text()).toContain('Torna all\'ultima versione')
    await wrapper.find('form').trigger('submit')
    await vi.waitFor(() => expect(post).toHaveBeenLastCalledWith('fonti/3/versione-in-uso/', { versione: null, motivo: '' }))
    await vi.waitFor(() => expect(wrapper.text()).toContain('Si usa di nuovo l\'ultima versione.'))
    post.mockRejectedValueOnce(new Error('400 – serve il motivo'))
    await wrapper.findAll('input[type=radio]')[1].setValue(true)
    await wrapper.find('textarea').setValue('x')
    await wrapper.find('form').trigger('submit')
    await vi.waitFor(() => expect(wrapper.text()).toContain('serve il motivo'))
  })

  it('REQ-AGG-08 errore di caricamento e fonte senza versioni', async () => {
    get.mockRejectedValueOnce(new Error('500 – errore'))
    const { wrapper } = await monta(VersioniInUso)
    expect(wrapper.find('.error').text()).toContain('500')
    get.mockResolvedValueOnce([stato({ versioni: [], in_uso: null, ultima: null })])
    const { wrapper: w2 } = await monta(VersioniInUso)
    expect(w2.text()).toContain('Nessuna versione importata')
  })
})

function versione(over: Partial<api.SourceVersion> = {}): api.SourceVersion {
  return { id: 6, source: 3, label: '6', doi: '', sha256: 'x', retrieved_at: '', meta: {}, diagnosis: {}, indicators: {},
    evaluation: { esito: 'accettato', pubblicabile: false, indicatori: [] }, outcome: 'accettato', outcome_reason: '', ...over }
}
const gruppo = (i: number): api.GruppoCambio => ({ da: { id: `p${i}`, etichetta: `Gallicus${i}`, tipo: 'person' },
  a: { id: `l${i}`, etichetta: `Francia${i}`, tipo: 'place' }, n: 10 - i, forme: ['Gallici'] })

describe('Schema e confronto di una versione', () => {
  it('REQ-VAL-11 REQ-VAL-16 schemi verificati, sostituiti o non verificabili; gruppi di cambi di tipo', async () => {
    const conf: api.Confronto = {
      precedente: 5, precedente_etichetta: '5', stesso_testo: true,
      documenti: { prima: 2, dopo: 1, rimossi: ['d3'], aggiunti: [] },
      segmenti: { prima: 10, dopo: 10, uguali: 10, testo_cambiato: 0, spostati: 0, rimossi: 0, aggiunti: 0 },
      menzioni: { prima: 20, dopo: 20, uguali: 10, cambio_tipo: 9, cambio_entita: 1, rimosse: 0, aggiunte: 0,
        passaggi_di_tipo: { 'person→place': 9 }, gruppi_cambio_tipo: Array.from({ length: 10 }, (_, i) => gruppo(i)),
        gruppi_cambio_entita: [] },
      entita: { prima: 3, dopo: 3, identificativi_persi: [{ entita: { id: 'p1', etichetta: 'Manfredi', tipo: 'person' },
        ora: { id: 'p1', etichetta: 'Manfredi', tipo: 'person' }, persi: ['Q2'] }] },
      indicatori: [{ codice: 'luoghi', etichetta: 'Luoghi identificati', prima: 0.9, dopo: 0.8, tolleranza: 0.01 }],
    }
    const schema: api.EsitoSchema = { file_controllati: 2, file_validi: 1, file_senza_schema: 1, conformita: 0.5,
      schemi: [{ href: 's.rng', tipo: 'relaxng', file: 2, non_validi: 1, stato: 'verificato', sostituto: true,
                 origine: 'https://tei', nota: 'ultima TEI' },
               { href: 's.sch', tipo: 'schematron', file: 2, non_validi: 0, stato: 'non verificabile', motivo: 'XSLT 2' }],
      errori: [{ file: 'a.xml', schema: 's.rng', riga: 3, messaggio: 'elemento inatteso' }] }
    const { wrapper } = await monta(ConfrontoVersione, { versione: versione({ schema, confronto: conf }) })
    const t = wrapper.text()
    expect(t).toContain('File controllati: 2, validi: 1')
    expect(t).toContain('usato https://tei')
    expect(t).toContain('non verificabile: XSLT 2')
    expect(t).toContain('riga 3')
    expect(t).toContain('persona → luogo: 9')
    expect(wrapper.findAll('tbody tr')).toHaveLength(8)
    expect(t).toContain('e altri 2 gruppi')
    expect(wrapper.find('.avviso').text()).toContain('d3')
    expect(t).toContain('Manfredi (Q2)')
    expect(t).toContain('Luoghi identificati da 0.9 a 0.8')
  })

  it('REQ-VAL-11 REQ-VAL-16 prima versione, senza schema, errori', async () => {
    const { wrapper } = await monta(ConfrontoVersione, { versione: versione({ confronto: {} }) })
    expect(wrapper.text()).toContain('non dichiara uno schema')
    expect(wrapper.text()).toContain('È la prima versione importata')
    const { wrapper: w2 } = await monta(ConfrontoVersione, { versione: versione({
      schema: { conformita: null, errore: 'file assente' },
      confronto: { precedente: 5, precedente_etichetta: '5', errore: 'non si legge' } as unknown as api.Confronto }) })
    expect(w2.text()).toContain('Controllo non riuscito: file assente')
    expect(w2.text()).toContain('Confronto con 5 non riuscito: non si legge')
  })
})

describe('Fonti disattivate', () => {
  it('REQ-AGG-09 un amministratore disattiva una fonte con il motivo e la riattiva', async () => {
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    get.mockResolvedValue([stato({ attiva: true })])
    const { wrapper } = await monta(VersioniInUso)
    expect(wrapper.find('h2').text()).toBe('Fonti e versioni in uso')
    await wrapper.find('.spegni').trigger('click')
    expect(wrapper.find('.attiva-fonte .conferma').text()).toContain('resta nella base con tutte le versioni')
    await wrapper.find('.attiva-fonte form').trigger('submit')                     // senza motivo non parte
    expect(post).not.toHaveBeenCalled()
    expect(wrapper.find('.attiva-fonte .error').text()).toContain('Scrivi il motivo')
    post.mockResolvedValueOnce(stato({ attiva: false, disattivata_motivo: 'importata per errore', disattivata_da: 'admin', disattivata_il: '2026-12-14T21:00:00Z' }))
    await wrapper.find('.attiva-fonte textarea').setValue('importata per errore')
    await wrapper.find('.attiva-fonte form').trigger('submit'); await new Promise(r => setTimeout(r, 0))
    expect(post).toHaveBeenCalledWith('fonti/3/attiva/', { attiva: false, motivo: 'importata per errore' })
    const avviso = wrapper.find('.attiva-fonte .avviso')
    expect(avviso.text()).toContain('Fonte disattivata da admin il 14/12/2026')
    expect(avviso.text()).toContain('«importata per errore»')
    post.mockRejectedValueOnce(new Error('500 – errore'))
    await avviso.find('button').trigger('click'); await new Promise(r => setTimeout(r, 0))
    expect(wrapper.find('.attiva-fonte .error').text()).toContain('500')
    post.mockResolvedValueOnce(stato({ attiva: true }))
    await wrapper.find('.attiva-fonte .avviso button').trigger('click'); await new Promise(r => setTimeout(r, 0))
    expect(post).toHaveBeenLastCalledWith('fonti/3/attiva/', { attiva: true })
    expect(wrapper.find('.attiva-fonte .avviso').exists()).toBe(false)
    await wrapper.find('.spegni').trigger('click')
    await wrapper.findAll('.attiva-fonte .conferma button')[1].trigger('click')    // «Lascia attiva»
    expect(wrapper.find('.attiva-fonte .conferma').exists()).toBe(false)
  })

  it('REQ-AGG-09 chi non amministra vede lo stato ma non lo cambia', async () => {
    get.mockResolvedValue([stato({ attiva: false, disattivata_motivo: 'da rivedere', disattivata_da: null, disattivata_il: null })])
    const { wrapper } = await monta(VersioniInUso)
    expect(wrapper.find('.attiva-fonte .avviso').text()).toContain('Fonte disattivata: «da rivedere»')
    expect(wrapper.find('.attiva-fonte button').exists()).toBe(false)
    expect(wrapper.find('.spegni').exists()).toBe(false)
  })
})

describe('Reti toccate dagli aggiornamenti', () => {
  const CAMBI: api.ReteCambiata = { precedente: 5, precedente_etichetta: '5', persone: 40, legami: 90, persone_nuove: 1, persone_perse: 2,
    legami_nuovi: 0, legami_persi: 3, legami_cambiati: 1, reti_personali: 6, piu_toccate: [
      { id: 11, nome: 'Manfredi', presente: true, legami_nuovi: 0, legami_persi: 2, legami_cambiati: 1 },
      { id: 12, nome: 'Gallicus', presente: false, legami_nuovi: 0, legami_persi: 1, legami_cambiati: 0 }] }
  const tre = () => stato({ versioni: [...stato().versioni.map(v => ({ ...v, confronto: RIASSUNTO })),
    { id: 4, etichetta: '4', importata: '2026-11-01T10:00:00Z', esito: 'accettato', conformita_schema: null, confronto: null }] })
  const rispondi = (fonte: api.StatoVersioni, cambi: () => unknown) => get.mockImplementation(async (p: string) =>
    (p === 'fonti/versioni-in-uso/' ? [fonte] : { cambi: cambi() }))

  it('REQ-AGG-07 per l\'ultima versione si vede subito, per le altre a richiesta; le persone si aprono in Esplora', async () => {
    rispondi(tre(), () => CAMBI)
    const { wrapper } = await monta(VersioniInUso)
    expect(get.mock.calls.map(c => c[0])).toEqual(['fonti/versioni-in-uso/', 'versioni/6/rete-cambiata/'])
    const [ultima, altra] = wrapper.findAll('.rete-toccata')
    expect(ultima.findAll('ul')[0].findAll('li').map(x => x.text())).toEqual(['1 persona nuova', '2 persone in meno', '3 legami in meno', '1 legame con un altro peso'])
    expect(ultima.text()).toContain('le 2 più cambiate su 6')
    expect(ultima.findAll('details li')[0].text()).toContain('2 legami in meno, 1 legame con un altro peso')
    expect(ultima.findAll('a').map(a => a.attributes('href'))).toEqual(['/esplora?fonti=3&persona=11'])   // chi è uscito non si apre
    expect(altra.text()).toBe('Che cosa cambia nella rete')
    await altra.find('button').trigger('click')
    await vi.waitFor(() => expect(altra.findAll('details li')).toHaveLength(2))
    expect(get).toHaveBeenLastCalledWith('versioni/5/rete-cambiata/')
    expect(altra.find('a').exists()).toBe(false)                                // Esplora usa la versione in uso, non questa
  })

  it('REQ-AGG-07 rete uguale, errore e nuovo tentativo', async () => {
    expect(cambiRete({ ...CAMBI, persone_nuove: 0, persone_perse: 0, legami_persi: 0, legami_cambiati: 0 })).toEqual([])
    const esiti: unknown[] = [new Error('500 – errore'), { ...CAMBI, persone_nuove: 0, persone_perse: 0, legami_persi: 0, legami_cambiati: 0, reti_personali: 0, piu_toccate: [] }]
    rispondi(stato(), () => { const e = esiti.shift(); if (e instanceof Error) throw e; return e })
    const { wrapper } = await monta(VersioniInUso)
    expect(wrapper.find('.rete-toccata .error').text()).toContain('500')
    await wrapper.find('.rete-toccata button').trigger('click')
    await vi.waitFor(() => expect(wrapper.find('.rete-toccata').text()).toContain('Resta la stessa'))
  })
})
