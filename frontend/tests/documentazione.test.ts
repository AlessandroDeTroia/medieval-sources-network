// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Rete o documentazione: frasi, tabella, confini da spostare, dipendenza da un fondo (REQ-CMP-13, REQ-QUA-10)
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (vero) => ({ ...(await vero<typeof import('../src/api')>()), get: vi.fn() }))
import * as api from '../src/api'
import DocumentazioneRete from '../src/components/DocumentazioneRete.vue'
import { dopoLoSpostamento, letturaConfronto, letturaFondo } from '../src/documentazione'
import type { ConfrontoPeriodi, Documentazione, FondoAtti, PeriodoDocumentato } from '../src/api'

const MV: FondoAtti = { nome: 'Archivio di Montevergine', origine: 'archivio', atti: 12, quota: 0.923, quota_legami: 0.9 }
const CODICE: FondoAtti = { nome: 'Codice', origine: 'edizione', atti: 1, quota: 0.077, quota_legami: 0.1 }
const periodo = (dal: number, al: number, altro: Partial<PeriodoDocumentato> = {}): PeriodoDocumentato => ({
  dal, al, anni: al - dal + 1, atti: 10, persone_per_atto: 2.5, tipi: { charta: 8, notitia: 2 }, fondi: [MV, CODICE], nodi: 5, legami: 6, primi: [], ...altro })
const confronto = (esito: ConfrontoPeriodi['esito'], durata = 0): ConfrontoPeriodi => ({
  documentazione: { atti: 0.1, durata, persone_per_atto: 0, tipi: 0.2, fondi: 0.6 }, rete: { nodi: 0.1, legami: 0.5, primi: 0.2 }, esito })
const persona = (id: number, label: string, posto: number, senza: number | null, quota = 1) =>
  ({ id, label, posto, grado: 3, fondo: MV, quota, posto_senza: senza, grado_senza: 0, dipende: quota >= 0.8 })
const dati = (altro: Partial<Documentazione> = {}): Documentazione => ({
  insieme: periodo(1200, 1219), periodi: [periodo(1200, 1209), periodo(1210, 1219)], confronti: [confronto('documentazione')],
  concentrazione: { fondo: MV, fondi: 2, quota_legami: 0.9, nido: true, persone: [persona(1, 'Abate', 1, 4), persona(2, 'Notaio', 2, null), persona(3, 'Priore', 3, null), persona(4, 'Conte', 4, 1, 0.5)],
    senza: { nodi: 3, legami: 3, primi: [] } },
  non_datati: 1, senza_archivio: 0.077, soglie: { nido: 0.8, simile: 0.3, minimo_atti: 5 }, ...altro })

describe('rete o documentazione, in parole', () => {
  it('REQ-CMP-13 ogni esito dice che cosa cambia di più e, se serve, la durata diversa', () => {
    const [a, b] = [periodo(1200, 1209), periodo(1210, 1210)]
    const testo = (e: ConfrontoPeriodi['esito'], durata = 0) => letturaConfronto(a, b, confronto(e, durata), 5)
    expect(testo('documentazione', 0.9)).toBe('Tra 1200–1209 e 1210 la documentazione cambia almeno quanto la rete, soprattutto per gli archivi di provenienza: '
      + 'il cambiamento della rete può venire da lì. I due periodi durano 10 e 1 anni: nel più lungo cambiano più persone.')
    expect(testo('entrambe')).toContain('cambia di più la rete (il numero dei legami), ma cambia anche la documentazione (gli archivi di provenienza)')
    expect(testo('rete')).toContain('la documentazione resta simile e la rete cambia, soprattutto per il numero dei legami')
    expect(testo('stabile')).toContain('né la rete né la documentazione')
    expect(testo('pochi_atti')).toContain('meno di 5 documenti')
  })

  it('REQ-QUA-10 dice da quale fondo dipendono la rete e chi sta al centro', () => {
    const f = letturaFondo(dati())!
    expect(f.avviso).toBe(true)
    expect(f.testo).toContain('Il 92% dei documenti e il 90% dei legami vengono da Archivio di Montevergine')
    expect(f.testo).toContain('3 su 4 li devono per almeno l\'80% a un solo fondo (Archivio di Montevergine: 3)')
    expect(f.testo).toContain('Abate passa dal 1° al 4° posto; Notaio e Priore non hanno più legami')
    const c = dati().concentrazione!
    expect(letturaFondo(dati({ concentrazione: { ...c, fondi: 1, fondo: CODICE } }))!.testo).toContain('una sola edizione, «Codice»')
    expect(letturaFondo(dati({ concentrazione: { ...c, nido: false, persone: [persona(4, 'Conte', 1, 1, 0.5)] } }))).toEqual(
      { avviso: false, testo: 'Nessun fondo domina: il maggiore è Archivio di Montevergine, con il 92% dei documenti e il 90% dei legami.' })
    expect(letturaFondo(dati({ concentrazione: null }))).toBeNull()
  })

  it('REQ-CMP-13 dopo lo spostamento dice se il risultato resta', () => {
    const ora = dati({ periodi: [periodo(1200, 1204), periodo(1205, 1219)] })
    expect(dopoLoSpostamento(dati(), ora)).toContain('(1200–1209, 1210–1219) il risultato era lo stesso')
    expect(dopoLoSpostamento(dati(), { ...ora, confronti: [confronto('rete')] })).toContain('dipende da dove si taglia')
    expect(dopoLoSpostamento(null, ora)).toBe('')
    expect(dopoLoSpostamento(ora, ora)).toBe('')
  })
})

describe('riquadro della documentazione', () => {
  const get = vi.mocked(api.get)
  beforeEach(() => { get.mockReset(); get.mockImplementation(async () => structuredClone(dati())) })
  const monta = (periodi = true) => mount(DocumentazioneRete, { props: { parametri: { fonti: '1', limite: '300', livelli: 'parentela' }, periodi } })

  it('REQ-CMP-13 tabella per periodo e confini che si spostano, si aggiungono e si tolgono', async () => {
    const w = monta()
    await flushPromises()
    expect(get.mock.calls[0]).toEqual(['esplora/documentazione/', { fonti: '1' }])       // il disegno non conta
    expect(w.find('p.avviso').text()).toContain('la documentazione cambia almeno quanto la rete')
    expect(w.findAll('.periodi thead th').map(x => x.text())).toEqual(['1200–1209', '1210–1219'])
    expect(w.find('.periodi').text()).toContain('charta 80%')
    const campo = w.find('.confini input')
    await campo.setValue('1300')                                                          // fuori dall'arco: torna com'era
    expect(get).toHaveBeenCalledTimes(1)
    expect((campo.element as HTMLInputElement).value).toBe('1210')
    get.mockImplementation(async () => dati({ periodi: [periodo(1200, 1204), periodo(1205, 1219)] }))
    await campo.setValue('1205')
    await flushPromises()
    expect(get.mock.lastCall![1]).toEqual({ fonti: '1', confini: '1205' })
    expect(w.find('.spostato').text()).toContain('il risultato era lo stesso')
    const bottone = (t: string) => w.findAll('.confini button').find(b => b.text() === t)!
    await bottone('Aggiungi un periodo').trigger('click')
    expect(get.mock.lastCall![1]).toEqual({ fonti: '1', confini: '1205,1213' })
    await flushPromises()
    await bottone('Confini di partenza').trigger('click')
    expect(get.mock.lastCall![1]).toEqual({ fonti: '1' })
    await w.setProps({ parametri: { fonti: '2' } })
    expect(get.mock.lastCall![1]).toEqual({ fonti: '2' })
  })

  it('REQ-QUA-10 la rete senza il fondo principale: posto prima e dopo, e si sceglie una persona', async () => {
    const w = monta(false)
    await flushPromises()
    expect(w.find('.periodi').exists()).toBe(false)
    expect(w.findAll('.dipendenza tbody tr')[1].text()).toContain('nessun legame')
    await w.find('.dipendenza button').trigger('click')
    expect(w.emitted('scegli')).toEqual([[1]])
  })

  it('REQ-CMP-13 se il calcolo non riesce lo dice, senza fermare la lettura', async () => {
    get.mockRejectedValue(new Error('rete assente'))
    const w = monta()
    await flushPromises()
    expect(w.text()).toContain('Documentazione non disponibile: rete assente')
  })
})
