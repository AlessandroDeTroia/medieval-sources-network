// Arricchimenti dal pannello di amministrazione (REQ-ARR-25).
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import ArricchimentiPannello from '../src/components/ArricchimentiPannello.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

const MODULI: api.ModuloArricchimento[] = [
  { nome: 'wikidata-biografie', titolo: 'Dati biografici da Wikidata', descrizione: 'Date e parentele.', file: '',
    gruppo: 'Persone', breve: 'Aggiunge le date.', produce: 'dati esterni e proposte', ultimo: null,
    avviso: '', documentazione: 'docs/wikidata.md', versione: '0.1.0', riferimenti: ['Vrandečić e Krötzsch 2014'], parametri: [] },
  { nome: 'regesta-imperii', titolo: 'Presenze dei sovrani dai Regesta Imperii', descrizione: 'Luoghi e giorni.',
    file: 'regesta_raw.rds dei dati di replica', avviso: 'Il dataset non dichiara una licenza: serve il permesso degli autori.',
    documentazione: '', versione: '0.1.0', riferimenti: [],
    parametri: [{ nome: 'da', tipo: 'anno', etichetta: 'Dal', predefinito: 1190 },
      { nome: 'a', tipo: 'anno', etichetta: 'Al', predefinito: null },
      { nome: 'geonames', tipo: 'si/no', etichetta: 'Prima leggi i GeoNames', predefinito: true }] },
]
function lavoro(over: Partial<api.Arricchimento>): api.Arricchimento {
  return { id: 1, modulo: 'regesta-imperii', parametri: { da: 1190, a: null, geonames: true }, nome_file: 'regesta_raw.rds',
    stato: 'finito', esito: { righe: { righe: 2 }, presenze: { presenze: 1, luogo_non_collegato: 1 } }, errore: '',
    avviato_da: 'admin', creato_il: '2026-12-12T13:00:00Z', iniziato_il: '2026-12-12T13:00:01Z',
    finito_il: '2026-12-12T13:01:00Z', ...over }
}

let registro: api.Arricchimento[] = []
beforeEach(() => {
  get.mockReset(); post.mockReset(); azzeraSessione(); registro = []
  get.mockImplementation(async (path: string) => {
    if (path === 'arricchimenti/moduli/') return structuredClone(MODULI)
    if (path === 'arricchimenti/') return { results: structuredClone(registro) }
    if (path === 'progetto/') return { name: 'MSN', author: 'Alessandro De Troia', email: 'a@b', orcid: 'https://orcid.org/x', license: 'AGPL', plugins: [] }
    if (['decisioni/', 'proposte/'].includes(path)) return []
    throw new Error(`404 – ${path}`)
  })
})

describe('Arricchimenti dal pannello', () => {
  it('REQ-ARR-25 moduli con descrizione, versione, riferimenti, documentazione e avviso da confermare', async () => {
    const { wrapper } = await monta(ArricchimentiPannello)
    const t = wrapper.text()
    expect(t).toContain('Dati biografici da Wikidata')
    expect(t).toContain('v0.1.0')
    expect(wrapper.find('a[href="/amministrazione?scheda=moduli&modulo=enricher/wikidata-biografie"]').exists()).toBe(true)
    expect(wrapper.find('a[href$="docs/wikidata.md"]').exists()).toBe(true)
    expect(wrapper.find('.avviso').text()).toContain('serve il permesso degli autori')
    expect(t).toContain('Nessun lavoro avviato dal pannello')
    const [wiki, regesta] = wrapper.findAll('.modulo')
    expect(wiki.find('button').attributes('disabled')).toBeUndefined()
    const avvia = () => regesta.find('button')
    expect(regesta.text()).toContain('Prima di avviare: scegliere il file, confermare di aver letto l\'avviso.')
    expect(avvia().attributes('disabled')).toBeDefined()                     // né avviso letto né file
    await regesta.find('.avviso input').setValue(true)
    expect(avvia().attributes('disabled')).toBeDefined()                     // manca il file
    const input = regesta.find('input[type=file]')
    Object.defineProperty(input.element, 'files', { value: [new File(['x'], 'regesta_raw.rds')] })
    await input.trigger('change')
    expect(avvia().attributes('disabled')).toBeUndefined()
  })

  it('REQ-ARR-25 avvio con parametri e file in un modulo multipart, poi il registro si aggiorna finché il lavoro è in corso', async () => {
    vi.useFakeTimers()
    post.mockResolvedValue(lavoro({ id: 7, stato: 'in coda', esito: {}, finito_il: null }))
    const { wrapper } = await monta(ArricchimentiPannello)
    const regesta = wrapper.findAll('.modulo')[1]
    await regesta.find('.avviso input').setValue(true)
    const input = regesta.find('input[type=file]')
    Object.defineProperty(input.element, 'files', { value: [new File(['x'], 'regesta_raw.rds')] })
    await input.trigger('change')
    await regesta.find('input.anno').setValue(1200)
    await regesta.find('button').trigger('click')
    await vi.waitFor(() => expect(post).toHaveBeenCalled())
    const [percorso, dati] = post.mock.calls[0] as [string, FormData]
    expect(percorso).toBe('arricchimenti/')
    expect(dati.get('modulo')).toBe('regesta-imperii')
    expect(dati.get('da')).toBe('1200')
    expect(dati.get('a')).toBe('')
    expect(dati.get('geonames')).toBe('true')
    expect((dati.get('file') as File).name).toBe('regesta_raw.rds')
    await vi.waitFor(() => expect(wrapper.text()).toContain('in coda'))
    registro = [lavoro({ id: 7 })]
    await vi.advanceTimersByTimeAsync(3100)
    await vi.waitFor(() => expect(wrapper.text()).toContain('righe: righe'))
    expect(wrapper.findAll('.registro .numeri div').map(x => [x.find('dt').text(), x.find('dd').text()]))
      .toEqual([['righe: righe', '2'], ['presenze: presenze', '1'], ['presenze: luogo non collegato', '1']])
    const chiamate = get.mock.calls.length
    await vi.advanceTimersByTimeAsync(6000)
    expect(get.mock.calls.length).toBe(chiamate)                              // finito: non si interroga più
    expect(wrapper.text()).toContain('Dal 1190Prima leggi i GeoNames: sìregesta_raw.rds')
    wrapper.unmount()
    vi.useRealTimers()
  })

  it('REQ-ARR-25 errori: del modulo nel registro, dell\'avvio accanto al modulo, del caricamento in alto', async () => {
    registro = [lavoro({ stato: 'errore', errore: 'FormatoNonSupportato: serve il formato XDR', esito: {} }),
      lavoro({ id: 2, modulo: 'altro', stato: 'in corso', avviato_da: null, nome_file: '', parametri: {}, esito: {}, finito_il: null })]
    post.mockRejectedValue(new Error('serve il file'))
    const { wrapper } = await monta(ArricchimentiPannello)
    expect(wrapper.text()).toContain('FormatoNonSupportato: serve il formato XDR')
    expect(wrapper.find('.registro .tag.critico').text()).toBe('errore')
    expect(wrapper.find('.in-corso .tag.attenzione').text()).toBe('in corso')
    expect(wrapper.text()).toContain('altro')
    await wrapper.findAll('.modulo')[0].find('button').trigger('click')
    await vi.waitFor(() => expect(wrapper.find('.modulo .error').text()).toBe('serve il file'))
    wrapper.unmount()
    get.mockRejectedValue(new Error('403'))
    const altro = (await monta(ArricchimentiPannello)).wrapper
    expect(altro.find('.error').text()).toBe('403')
    altro.unmount()
  })

  it('REQ-UI-45 moduli per gruppo con che cosa fanno e l\'ultima esecuzione; registro con filtri e pagine', async () => {
    const vecchio = lavoro({ id: 3, modulo: 'wikidata-biografie', parametri: {}, stato: 'errore', errore: 'rete' })
    const chieste: Record<string, unknown>[] = []
    get.mockImplementation(async (path: string, p: Record<string, unknown>) => {
      if (path === 'arricchimenti/moduli/') return [{ ...MODULI[0], ultimo: vecchio }, MODULI[1]]
      if (path !== 'arricchimenti/') throw new Error(`404 – ${path}`)
      if (p.stato === 'attivi') return { count: 0, results: [] }
      chieste.push(p)
      if (p.page) return { count: 2, results: [vecchio] }
      return p.stato === 'errore' ? { count: 0, results: [] }
        : { count: 2, results: [lavoro({ id: 9, modulo: 'wikidata-biografie', parametri: {}, nome_file: '',
          esito: { lette: 1500, date_nuove: 12, gia_proposte: 4, cariche: 2, saltate: 0 } })] }
    })
    const { wrapper: w } = await monta(ArricchimentiPannello)
    expect(w.findAll('.gruppo h3').map(x => x.text())).toEqual(['Persone', 'Altri moduli'])
    const [wiki, regesta] = w.findAll('.modulo summary')
    expect(wiki.text()).toContain('Aggiunge le date.')
    expect(wiki.text()).toContain('Produce dati esterni e proposte.')
    expect(wiki.find('.tag').text()).toBe('finito')                            // il 9 è più recente del 3 detto dal server
    expect(regesta.text()).toContain('Mai avviato.')
    expect(w.find('.in-corso').exists()).toBe(false)
    const riga = w.find('#lavoro-9')
    expect(riga.findAll('.numeri dt').map(x => x.text())).toEqual(['date nuove', 'lette', 'gia proposte'])
    expect(riga.find('.altri summary').text()).toBe('Tutti i conteggi (5)')
    expect(riga.find('a[href="/amministrazione?scheda=proposte"]').exists()).toBe(true)
    await w.find('button.altri').trigger('click'); await flushPromises()
    expect(w.findAll('.registro li').map(x => x.attributes('id'))).toEqual(['lavoro-9', 'lavoro-3'])
    expect(w.find('button.altri').exists()).toBe(false)
    await w.findAll('.stati button')[2].trigger('click'); await flushPromises()
    expect(w.text()).toContain('Nessun lavoro con questi filtri')
    await w.find('.testa select').setValue('regesta-imperii'); await flushPromises()
    expect(chieste).toEqual([{ stato: 'conclusi' }, { stato: 'conclusi', page: '2' }, { stato: 'errore' }, { stato: 'errore', modulo: 'regesta-imperii' }])
  })

  it('REQ-ARR-25 nella pagina Amministrazione il pannello è solo per gli amministratori', async () => {
    let { wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=arricchimenti')
    expect(wrapper.text()).toContain('Riservati agli amministratori')
    expect(wrapper.find('.modulo').exists()).toBe(false)
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false };
    ({ wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=arricchimenti'))
    expect(wrapper.findAll('.modulo')).toHaveLength(2)
  })
})
