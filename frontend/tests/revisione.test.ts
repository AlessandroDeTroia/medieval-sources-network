// Revisione in una pagina sola (REQ-UI-34): panoramica e filtri, versioni trattenute (REQ-VAL-G8), decisioni con
// effetto (REQ-VAL-G9), segnalazioni (REQ-VAL-G5), statistiche ed esito per edizione (REQ-VAL-G4).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import type { Anomaly, EdizioneRevisione, ElencoRevisione } from '../src/api'
import { azzeraSessione, sessione } from '../src/sessione'
import RevisioneView from '../src/views/RevisioneView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const ADMIN = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
const STUDIOSO = { ...ADMIN, utente: 'studioso', amministratore: false }

function ed(over: Partial<EdizioneRevisione>): EdizioneRevisione {
  return { id: 3, fonte: 'Registri angioini IV', slug: 'mm-ra04', portale: 'Mezzogiorno medievale', versione: 'conversione 2026-11-29',
    importata: '2026-12-02T10:00:00Z', esito: 'accettato', esito_proposto: 'in quarantena', motivazione: '',
    esito_deciso_da: null, esito_deciso_il: null,
    anomalie: { aperte: 172, alta: 0, media: 21, bassa: 151, da_rivedere: 170, alta_da_rivedere: 2, media_da_rivedere: 20, riviste: 2, non_piu_rilevate: 4, segnalate: 1 },
    documenti: 1261, ultimo_controllo: '2026-12-06T08:00:00Z', rielaborata_il: '2026-12-06', stato: 'in uso', in_uso: null, fissata: false, ...over }
}
const TRATTENUTA = ed({ id: 8, fonte: 'Saba Malaspina', slug: 'saba', portale: 'Textor', versione: 'stato del 2026-12-15', esito: 'in quarantena',
  stato: 'trattenuta', in_uso: { id: 5, versione: 'stato del 2026-12-02', importata: '2026-12-02T10:00:00Z' },
  anomalie: { aperte: 4, alta: 1, media: 0, bassa: 3, da_rivedere: 4, alta_da_rivedere: 1, media_da_rivedere: 0, riviste: 0, non_piu_rilevate: 0, segnalate: 0 } })
const IN_USO = ed({ gruppo: { id: 5, nome: 'Registri', edizioni: 48 } })

function elenco(over: Partial<ElencoRevisione> = {}): ElencoRevisione {
  return { count: 2, pagina: 1, pagine: 1, riepilogo: { attive: 49, trattenute: 1, da_rivedere: 30, segnalate: 2, tutte: 120 },
    gruppi: [{ id: 5, nome: 'Registri', edizioni: 48, da_rivedere: 900, segnalate: 1, trattenute: 0 }],
    results: [TRATTENUTA, IN_USO], ...over }
}
function api_(extra: Record<string, unknown> = {}) {
  simulaApi(api as never, { 'versioni/revisione/': elenco(), 'versioni/3/revisione/': IN_USO, 'versioni/8/revisione/': TRATTENUTA,
    'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli),
    'versioni/3/statistiche/': d.statistiche, 'versioni/8/statistiche/': { ...d.statistiche, versione: 8 }, ...extra })
}
const perNome = (w: { find: (s: string) => { trigger: (e: string) => Promise<void>; exists: () => boolean; attributes: (a: string) => string | undefined } }, inizio: string) =>
  w.find(`button[aria-label^="${inizio}"]`)

/** Pulsanti con testo: si trovano per il testo. */
type Trova = { findAll: (s: string) => { text: () => string; trigger: (e: string) => Promise<void>; attributes: (a: string) => string | undefined }[] }
const bottone = (w: Trova, testo: string) => w.findAll('button').find(b => b.text() === testo)!


/** Le righe delle anomalie sono compatte: il dettaglio con le scelte si apre con un clic sul messaggio (REQ-UI-35). */
async function apriTutte(w: { findAll: (s: string) => { trigger: (e: string) => Promise<void> }[] }) {
  for (const b of w.findAll('li.anomalia .messaggio')) await b.trigger('click')
}

beforeEach(() => { get.mockReset(); post.mockReset(); azzeraSessione() })

describe('Elenco delle edizioni', () => {
  it('REQ-UI-34 panoramica come filtri, avviso per le trattenute, le prime e poi le pagine', async () => {
    api_({ 'versioni/revisione/': (p: { pagina?: number; stato?: string }) =>
      elenco(p.pagina === 2 ? { pagina: 2, pagine: 2, results: [ed({ id: 11, fonte: 'Annali' })] } : { pagine: 2 }) })
    const { wrapper } = await monta(RevisioneView, {}, '/revisione')
    expect(get).toHaveBeenCalledWith('versioni/revisione/', { stato: 'attive', pagina: 1 })
    const filtri = wrapper.findAll('.riepilogo button')
    expect(filtri.map(b => b.text())).toEqual(['49 Attive', '1 Da ammettere', '2 Segnalate', '30 Da rivedere', '120 Tutte'])
    expect(filtri[0].attributes('aria-pressed')).toBe('true')
    expect(wrapper.find('p.avviso').text()).toContain('Una versione nuova aspetta')
    const righe = wrapper.findAll('table.edizioni tbody tr')
    expect(righe[0].text()).toContain('Saba Malaspina')
    expect(righe[0].text()).toContain('trattenuta')
    expect(righe[0].text()).toContain('in uso: stato del 2026-12-02')
    expect(righe[1].text()).toContain('Registri')
    expect(righe[1].text()).toContain('2 alta')
    expect(wrapper.find('.pagine').text()).toContain('pagina 1 di 2')
    expect(wrapper.find('.prime').text()).toContain('da quella con più anomalie da rivedere')
    await perNome(wrapper, 'Edizioni successive').trigger('click'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('versioni/revisione/', { stato: 'attive', pagina: 2 })
    expect(wrapper.find('table.edizioni').text()).toContain('Annali')
    expect(wrapper.find('.prime').exists()).toBe(false)
    await wrapper.find('p.avviso button').trigger('click'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('versioni/revisione/', { stato: 'trattenute', pagina: 1 })
    expect(wrapper.find('p.avviso').exists()).toBe(false)            // già filtrate: niente avviso
  })

  it('REQ-UI-34 cerca per nome e sceglie un gruppo; dice quando non c\'è nulla', async () => {
    api_({ 'versioni/revisione/': (p: { q?: string }) => elenco(p.q ? { count: 0, results: [] } : {}) })
    const { wrapper } = await monta(RevisioneView, {}, '/revisione')
    expect(wrapper.find('.cerca select').text()).toContain('Registri (48, 900 da rivedere)')
    await wrapper.find('.cerca select').setValue('5'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('versioni/revisione/', { stato: 'attive', pagina: 1, gruppo: '5' })
    await wrapper.find('.cerca input').setValue('zzz')
    await wrapper.find('.cerca').trigger('submit'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('versioni/revisione/', { stato: 'attive', pagina: 1, q: 'zzz', gruppo: '5' })
    expect(wrapper.text()).toContain('Nessuna edizione con questi filtri.')
  })
})

describe('Un\'edizione', () => {
  it('REQ-VAL-G4 REQ-UI-34 si apre dall\'elenco e dall\'indirizzo, con stato nel portale, statistiche e anomalie', async () => {
    api_()
    const { wrapper, router } = await monta(RevisioneView, {}, '/revisione')
    expect(get).toHaveBeenCalledWith('anomalie/', expect.objectContaining({ in_uso: 'true', decision_status: 'automatica, non rivista' }))
    await wrapper.findAll('table.edizioni tbody tr')[1].find('button').trigger('click'); await flushPromises()
    expect(router.currentRoute.value.query.versione).toBe('3')
    expect(get).toHaveBeenCalledWith('versioni/3/revisione/')
    expect(get).toHaveBeenCalledWith('anomalie/', expect.objectContaining({ version: 3 }))
    expect(wrapper.find('.edizione h2').text()).toContain('Registri angioini IV')
    expect(wrapper.find('.uso').text()).toContain('È la versione che il portale usa.')
    expect(wrapper.text()).toContain('1261 documenti')
    expect(wrapper.text()).toContain('gli indicatori propongono «in quarantena»')
    expect(wrapper.find('details.statistiche summary').text()).toBe('Statistiche di qualità')
    expect(wrapper.find('.azioni').exists()).toBe(false)                         // senza accesso: si consulta
    expect(wrapper.find('.cosa-puoi-fare').text()).toContain('serve un account')
    await perNome(wrapper, 'Chiudi l\'edizione').trigger('click'); await flushPromises()
    expect(router.currentRoute.value.query.versione).toBeUndefined()
  })

  it('REQ-VAL-G8 la versione trattenuta: si ammette, con la motivazione, e allora entra nel portale', async () => {
    sessione.value = { ...ADMIN }
    api_()
    post.mockResolvedValueOnce({ ...TRATTENUTA, esito: 'accettato', stato: 'in uso' })
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=8')
    expect(wrapper.find('.uso').text()).toContain('finché non è ammessa, il portale usa la versione «stato del 2026-12-02», importata il')
    const esito = wrapper.find('form.esito')
    expect(esito.text()).toContain('Entra nel portale?')
    const ammetti = bottone(esito, 'Ammetti')
    expect(ammetti.attributes('aria-disabled')).toBe('true')                          // prima la motivazione
    await esito.find('input').setValue('controllata sul testo')
    await ammetti.trigger('click'); await flushPromises()
    expect(post).toHaveBeenCalledWith('versioni/8/esito/', { esito: 'accettato', motivazione: 'controllata sul testo' })
    expect(wrapper.find('.ok').text()).toBe('Esito della versione: accettato.')
    expect(bottone(wrapper, 'Rifiuta')).toBeDefined()
    expect(wrapper.find('p.avviso.piccolo').text()).toContain('Restano 1 anomalie')
  })

  it('REQ-AGG-10 REQ-UI-35 tutto il gruppo insieme: le sue anomalie e l\'esito di tutte le edizioni', async () => {
    sessione.value = { ...ADMIN }
    api_()
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=3&blocco=gruppo')
    const casella = wrapper.find('.gruppo-blocco input[type=checkbox]')
    expect((casella.element as HTMLInputElement).checked).toBe(true)
    expect(wrapper.find('.gruppo-blocco').text()).toContain('Tutto il gruppo «Registri» (48 edizioni) insieme')
    expect(get).toHaveBeenLastCalledWith('anomalie/', expect.objectContaining({ gruppo: 5, in_uso: 'true' }))
    expect(get.mock.calls.at(-1)![1]).not.toHaveProperty('version')
    expect(wrapper.text()).toContain('Anomalie del gruppo «Registri»')
    await wrapper.find('form.esito input').setValue('serie accettata')
    post.mockResolvedValueOnce({ ...IN_USO, esito: 'accettato con riserva', edizioni_decise: 48 })
    await bottone(wrapper.find('form.esito'), 'Ammetti con riserva').trigger('click'); await flushPromises()
    expect(post.mock.calls.at(-1)).toEqual(['versioni/3/esito/', { esito: 'accettato con riserva', motivazione: 'serie accettata', gruppo: true }])
    expect(wrapper.find('.ok').text()).toBe('Esito di 48 edizioni del gruppo: accettato con riserva.')
    await casella.setValue(false); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', expect.objectContaining({ version: 3 }))
    expect(get.mock.calls.at(-1)![1]).not.toHaveProperty('gruppo')
  })

  it('REQ-UI-35 REQ-VAL-G8 più edizioni scelte e ammesse insieme', async () => {
    sessione.value = { ...ADMIN }
    api_()
    post.mockResolvedValueOnce({ edizioni_decise: 2, esito: 'accettato' })
    const { wrapper } = await monta(RevisioneView, {}, '/revisione')
    expect(wrapper.find('.barra-edizioni').exists()).toBe(false)
    await wrapper.find('table.edizioni thead input[type=checkbox]').setValue(true)
    const barra = wrapper.find('.barra-edizioni')
    expect(barra.text()).toContain('2 edizioni scelte')
    expect(bottone(barra, 'Ammetti').attributes('aria-disabled')).toBe('true')
    await barra.find('input').setValue('controllate')
    await bottone(barra, 'Ammetti').trigger('click'); await flushPromises()
    expect(post).toHaveBeenCalledWith('versioni/esito-in-blocco/', { ids: [8, 3], esito: 'accettato', motivazione: 'controllate' })
    expect(wrapper.find('.ok').text()).toBe('Esito di 2 edizioni: accettato.')
    expect(wrapper.find('.barra-edizioni').exists()).toBe(false)
    await wrapper.findAll('table.edizioni tbody input[type=checkbox]')[1].setValue(true)
    expect(wrapper.find('.barra-edizioni').text()).toContain('1 edizioni scelte')
    await perNome(wrapper, 'Togli la scelta delle edizioni').trigger('click')
    expect(wrapper.find('.barra-edizioni').exists()).toBe(false)
  })

  it('REQ-VAL-G1 ricontrolla l\'edizione; errori mostrati', async () => {
    sessione.value = { ...ADMIN }
    api_()
    post.mockResolvedValueOnce({ stats: { nuove: 1, ancora_presenti: 3, non_piu_rilevate: 2 } }).mockRejectedValueOnce(new Error('guasto'))
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=3')
    await bottone(wrapper, 'Ricontrolla').trigger('click'); await flushPromises()
    expect(post).toHaveBeenCalledWith('versioni/3/ricontrolla/', {})
    expect(wrapper.find('.ok').text()).toBe('Controlli rieseguiti: 1 nuove, 3 ancora presenti, 2 non più rilevate.')
    await bottone(wrapper, 'Ricontrolla').trigger('click'); await flushPromises()
    expect(wrapper.find('[role=alert]').text()).toBe('guasto')
  })

  it('stati delle altre versioni detti in chiaro', async () => {
    for (const [stato, attesa] of [['precedente', 'Versione precedente: il portale usa la versione «v2»'], ['rifiutata', 'Rifiutata: non entra nel portale'],
      ['scollegata', 'La fonte è scollegata'], ['in uso', 'fissata da un amministratore']] as const) {
      api_({ 'versioni/3/revisione/': ed({ stato, fissata: stato === 'in uso', in_uso: stato === 'scollegata' || stato === 'in uso' ? null : { id: 2, versione: 'v2', importata: '2026-12-01T00:00:00Z' } }) })
      const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=3')
      expect(wrapper.find('.uso').text()).toContain(attesa)
    }
  })
})

describe('Anomalie e decisioni', () => {
  it('REQ-VAL-G9 REQ-UI-28 l\'amministratore vede le scelte con il loro effetto e decide sul posto', async () => {
    sessione.value = { ...ADMIN }
    api_()
    const decisa: Anomaly = { ...d.anomalie[0], decision: 'rifiutare', decision_status: 'rivista', decisa_da: 'admin', reason: 'omonimo' }
    post.mockResolvedValueOnce(decisa)
    const { wrapper } = await monta(RevisioneView, {}, '/revisione')
    await apriTutte(wrapper)
    const riga = wrapper.find('li.anomalia')
    expect(riga.text()).toContain('«Rinaldo» rinvia a «Alessandro IV»')
    expect(riga.find('a').attributes('href')).toBe('/schede/114')
    const scelte = riga.findAll('.scelte button.scelta')
    expect(scelte.map(b => b.text())).toEqual(['Va bene', 'Escludi'])
    expect(scelte[1].attributes('title')).toContain('non conta più in reti')
    await scelte[1].trigger('click')
    expect(riga.find('.conferma .effetto').text()).toContain('Escludi: la scheda non conta più')
    await riga.find('.conferma input').setValue('omonimo')
    await riga.find('.conferma').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('anomalie/1/decide/', { decision: 'rifiutare', reason: 'omonimo' })
    const dopo = wrapper.find('li.anomalia')
    expect(dopo.find('.decisione').text()).toContain('Escludi · deciso da admin: «omonimo»')
    expect(dopo.find('.scelte').text()).toContain('Cambia:')
    expect(get.mock.calls.filter(([p]) => p === 'versioni/revisione/').length).toBe(2)   // l'elenco si aggiorna
  })

  it('REQ-VAL-G9 una coppia di schede: va bene o unire, con il collegamento alle due schede', async () => {
    sessione.value = { ...ADMIN }
    api_({ 'anomalie/': d.page([d.anomaliaPortale]) })
    const { wrapper } = await monta(RevisioneView, {}, '/revisione')
    await apriTutte(wrapper)
    const riga = wrapper.find('li.anomalia')
    expect(riga.findAll('.dove a').map(a => a.attributes('href'))).toEqual(['/schede/3', '/schede/9'])
    expect(riga.text()).toContain('intera base')
    expect(riga.text()).toContain('non più rilevata')
    expect(riga.findAll('button.scelta').map(b => b.text())).toEqual(['Va bene', 'Unire'])
    await riga.findAll('button.scelta')[1].trigger('click')
    expect(riga.find('.effetto').text()).toContain('le due schede si uniscono subito')
    await riga.findAll('button.scelta')[1].trigger('click')                    // di nuovo: si chiude
    expect(riga.find('.conferma').exists()).toBe(false)
  })

  it('REQ-VAL-G5 REQ-UI-28 chi ha un account segnala, cambia e ritira la segnalazione; senza accesso il motivo', async () => {
    sessione.value = { ...STUDIOSO }
    api_()
    const segnalata: Anomaly = { ...d.anomalie[0], segnalazioni: [{ id: 1, autore: 'studioso', decision: 'accettare', reason: 'è giusto', aggiornata_il: '2026-12-10T10:00:00Z' }] }
    post.mockResolvedValueOnce(segnalata).mockResolvedValueOnce(d.anomalie[0])
    const { wrapper } = await monta(RevisioneView, {}, '/revisione')
    await apriTutte(wrapper)
    expect(wrapper.find('.azioni').exists()).toBe(false)
    let riga = wrapper.find('li.anomalia')
    expect(riga.find('.scelte').text()).toContain('Segnala:')
    await riga.findAll('button.scelta')[0].trigger('click')
    expect(riga.find('.effetto').text()).toContain('Decide un amministratore.')
    await riga.find('.conferma input').setValue('è giusto')
    await riga.find('.conferma').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('anomalie/1/segnala/', { decision: 'accettare', reason: 'è giusto' })
    riga = wrapper.find('li.anomalia')
    expect(riga.find('.segnalazioni').text()).toContain('studioso propone va bene: «è giusto»')
    expect(riga.find('.scelte').text()).toContain('La tua segnalazione:')
    expect(riga.find('button.scelta.attuale').text()).toBe('Va bene')
    await riga.findAll('button.scelta')[0].trigger('click')
    expect((riga.find('.conferma input').element as HTMLInputElement).value).toBe('è giusto')   // si riparte dalla propria
    await perNome(riga, 'Ritira la tua segnalazione').trigger('click'); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('anomalie/1/segnala/', { ritira: true })
    azzeraSessione()
    api_()
    const { wrapper: w2 } = await monta(RevisioneView, {}, '/revisione')
    await apriTutte(w2)
    const segnala = perNome(w2.find('li.anomalia'), 'Segnala che cosa fare')
    expect(segnala.attributes('aria-disabled')).toBe('true')
  })

  it('REQ-VAL-G5 l\'amministratore parte da una segnalazione; errori sulla decisione', async () => {
    sessione.value = { ...ADMIN }
    const segnalata: Anomaly = { ...d.anomalie[0], segnalazioni: [{ id: 1, autore: 'studioso', decision: 'rifiutare', reason: 'omonimo', aggiornata_il: '2026-12-10T10:00:00Z' }] }
    api_({ 'anomalie/': d.page([segnalata]) })
    post.mockRejectedValueOnce(new Error('decisione non valida qui'))
    const { wrapper } = await monta(RevisioneView, {}, '/revisione')
    await apriTutte(wrapper)
    const riga = wrapper.find('li.anomalia')
    await perNome(riga, 'Decidi come propone studioso').trigger('click')
    expect((riga.find('.conferma input').element as HTMLInputElement).value).toBe('Come segnalato da studioso: omonimo')
    expect(riga.find('button.scelta.premuta').text()).toBe('Escludi')
    await riga.find('.conferma').trigger('submit'); await flushPromises()
    expect(riga.find('[role=alert]').text()).toBe('decisione non valida qui')
    await perNome(riga, 'Annulla').trigger('click')
    expect(riga.find('.conferma').exists()).toBe(false)
  })

  it('REQ-UI-34 filtri delle anomalie: gravità, stato, segnalate, ricerca; pagine', async () => {
    api_({ 'anomalie/': (p: Record<string, string>) => ({ ...d.page(d.anomalie), next: p.severity ? null : '/api/anomalie/?page=2' }) })
    const fetchMock = vi.fn().mockResolvedValue({ json: () => Promise.resolve(d.page([d.anomaliaPortale])) })
    vi.stubGlobal('fetch', fetchMock)
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?gravita=alta&segnalate=true')
    await apriTutte(wrapper)
    expect(get).toHaveBeenCalledWith('anomalie/', expect.objectContaining({ severity: 'alta', segnalate: 'true' }))
    const form = wrapper.findAll('form').find(f => f.text().includes('solo le segnalate'))!
    const [gravita, stato] = form.findAll('select')
    await gravita.setValue(''); await stato.setValue('riviste'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', { in_uso: 'true', decision_status: 'rivista', segnalate: 'true' })
    await stato.setValue('non più rilevate'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', { in_uso: 'true', attiva: 'false', segnalate: 'true' })
    await stato.setValue('tutte'); await form.find('input[type=checkbox]').setValue(false); await flushPromises()
    await form.find('input[type=search]').setValue('Rinaldo')
    await form.trigger('submit'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', { in_uso: 'true', q: 'Rinaldo' })
    await perNome(wrapper, 'Anomalie successive').trigger('click'); await flushPromises()
    expect(fetchMock).toHaveBeenCalledWith('/api/anomalie/?page=2', { credentials: 'same-origin' })
    expect(wrapper.find('li.anomalia').text()).toContain('Possibile stessa persona')
    vi.unstubAllGlobals()
  })
})
