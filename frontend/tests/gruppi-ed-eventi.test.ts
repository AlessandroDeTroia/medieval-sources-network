// Appartenenze ai gruppi ed eventi con più partecipanti (REQ-MOD-04): letti nella scheda, registrati dal Lettore.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), modifica: vi.fn(),
}))
import * as api from '../src/api'
import AppartenenzeScheda from '../src/components/AppartenenzeScheda.vue'
import EventiScheda from '../src/components/EventiScheda.vue'
import NuovaAppartenenza from '../src/components/NuovaAppartenenza.vue'
import NuovoEvento from '../src/components/NuovoEvento.vue'
import { dimenticaVocabolario, estremi, periodo } from '../src/gruppi-ed-eventi'
import { azzeraSessione, sessione } from '../src/sessione'
import vocabolario from '../../backend/rfm/config/appartenenze.json'
import { monta, simulaApi } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const modifica = api.modifica as unknown as ReturnType<typeof vi.fn>
const UGO = { id: 1, label: 'Ugo', kind: 'person' }, ORDINE = { id: 9, label: 'Ordine di prova', kind: 'group' }
const LUOGO = { fonte: 'Cronaca', versione: 3, documento: 7, titolo: 'Sezione I', passo: 'Ugo magister ordinis venit.' }
const VOCE: api.Appartenenza = {
  id: 5, persona: UGO, gruppo: ORDINE, ruolo: 'guida', ruolo_etichetta: 'guida', ruolo_nella_fonte: 'magister', certezza: 'medium',
  sostegno: 'debole', sostegno_etichetta: 'un solo tipo di indizio', contrari: 0, stato: 'attiva', motivazione: '',
  periodo: { da: '1250-01-01', a: '1266-12-31', origine: 'studioso', nota: 'dal titolo' },
  indizi: [{ id: 11, tipo: 'titolo', etichetta: 'titolo', contrario: false, conta: true, da: null, a: null, nota: 'lo chiama magister', ...LUOGO }],
}
const menzione = (id: number, label: string, kind: string) => ({ start: 0, end: 3, surface: label, entity: id, kind, label, provenance: 'prov-edition', cert: 'high' })
const PASSO = [menzione(1, 'Ugo', 'person'), menzione(2, 'Aldo', 'person'), menzione(9, 'Ordine di prova', 'group'), menzione(4, 'Lucera', 'place')]
const amministra = () => { sessione.value = { ...sessione.value, autenticato: true, amministratore: true } }
type Montato = Awaited<ReturnType<typeof monta>>['wrapper']
async function apri(w: Montato) {
  const d = w.find('details')
  ;(d.element as HTMLDetailsElement).open = true
  await d.trigger('toggle'); await flushPromises()
}

beforeEach(() => { azzeraSessione(); dimenticaVocabolario(); get.mockReset(); post.mockReset(); modifica.mockReset(); simulaApi({ get }, {}) })

describe('Appartenenze nella scheda', () => {
  it('REQ-MOD-04 ruolo, periodo, quanto è sostenuta e il passo; dice che non viene dalla co-presenza', async () => {
    const { wrapper: w } = await monta(AppartenenzeScheda, { scheda: UGO, voci: [VOCE] })
    expect(w.find('h2').text()).toBe('Appartenenze ai gruppi')
    expect(w.findAll('.capo > *').map(x => x.text())).toEqual(['Ordine di prova', 'guida («magister»)', '1250–1266', 'un solo tipo di indizio', 'certezza media'])
    expect(w.find('.sostegno').attributes('title')).toContain('non una prova')
    expect(w.find('blockquote').text()).toBe(LUOGO.passo)
    expect(w.text()).toContain('Non si ricava dal comparire insieme')
    expect(w.findAll('button')).toHaveLength(0)              // chi legge non ha comandi, e non si chiedono le possibili
    expect(get).not.toHaveBeenCalled()
  })

  it('REQ-MOD-04 dalla scheda del gruppo si leggono i membri', async () => {
    const { wrapper: w } = await monta(AppartenenzeScheda, { scheda: ORDINE, voci: [VOCE] })
    expect([w.find('h2').text(), w.find('.capo a').text()]).toEqual(['Membri', 'Ugo'])
  })

  it('REQ-MOD-04 una relazione letta si registra solo a mano; se il ruolo c\'è già diventa un altro indizio', async () => {
    amministra()
    const p = { fattoide: 70, persona: UGO, gruppo: ORDINE, relazione: 'è re, duca o capo di (gruppo)', ruolo: 'guida', stato: 'non verificato', ...LUOGO }
    simulaApi({ get }, { 'appartenenze/possibili/': [p, { ...p, fattoide: 71, ruolo: 'membro' }] })
    post.mockResolvedValue(VOCE)
    const { wrapper: w } = await monta(AppartenenzeScheda, { scheda: UGO, voci: [VOCE] })
    const pulsanti = w.findAll('.possibili button')
    await pulsanti[0].trigger('click'); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('appartenenze/5/indizi/', { fattoide: 70 })
    await pulsanti[1].trigger('click'); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('appartenenze/', { persona: 1, gruppo: 9, ruolo: 'membro', indizio: { fattoide: 71 } })
    expect(w.emitted('cambiate')).toHaveLength(2)
  })

  it('REQ-MOD-04 si modifica e si ritira, con il motivo; l\'errore del server si legge', async () => {
    amministra()
    simulaApi({ get }, { 'appartenenze/possibili/': [], 'appartenenze/vocabolario/': vocabolario })
    const { wrapper: w } = await monta(AppartenenzeScheda, { scheda: UGO, voci: [VOCE] })
    const [mod, rit] = w.findAll('.comandi button')
    await mod.trigger('click'); await flushPromises()
    modifica.mockRejectedValueOnce(new Error('la certezza non può essere alta'))
    await w.find('form').trigger('submit'); await flushPromises()
    expect(modifica).toHaveBeenCalledWith('appartenenze/5/', expect.objectContaining({ da: '1250-01-01', a: '1266-12-31', periodo_nota: 'dal titolo', ruolo: 'guida' }))
    expect(w.find('[role=alert]').text()).toContain('non può essere alta')
    await rit.trigger('click')
    await w.find('form input').setValue('è un omonimo')
    await w.find('form').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('appartenenze/5/ritira/', { motivo: 'è un omonimo' })
  })
})

describe('Registrare dal Lettore', () => {
  it('REQ-MOD-04 serve dire che indizio è e che cosa prova il passo', async () => {
    simulaApi({ get }, { 'appartenenze/vocabolario/': vocabolario, 'appartenenze/': [] })
    post.mockResolvedValue(VOCE)
    const { wrapper: w } = await monta(NuovaAppartenenza, { segmento: 30, soggetto: PASSO[0], menzioni: PASSO })
    await apri(w)
    await w.find('form .secondary').trigger('click'); await flushPromises()          // il gruppo citato nel passo
    expect(w.find('button[type=submit]').attributes('disabled')).toBeDefined()
    const tipo = w.findAll('select').find(s => s.text().includes('giuramento'))!
    expect(tipo.text()).not.toMatch(/co-?presenza/i)
    await tipo.setValue('giuramento')
    expect(w.text()).toContain('Da solo non basta a provarla.')
    await w.find('textarea').setValue('giura al maestro')
    await w.find('form').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('appartenenze/', expect.objectContaining({ persona: 1, gruppo: 9, da: '', a: '',
      indizio: { segmento: 30, tipo: 'giuramento', nota: 'giura al maestro', contrario: false } }))
    expect(w.find('[role=status]').text()).toContain('un solo tipo di indizio')
  })

  it('REQ-MOD-04 se l\'appartenenza c\'è già il passo le si aggiunge, anche contro', async () => {
    simulaApi({ get }, { 'appartenenze/vocabolario/': vocabolario, 'appartenenze/': [VOCE] })
    post.mockResolvedValue(VOCE)
    const { wrapper: w } = await monta(NuovaAppartenenza, { segmento: 30, soggetto: PASSO[2], menzioni: PASSO })
    await apri(w)
    await w.find('form .secondary').trigger('click'); await flushPromises()
    await w.findAll('select')[1].setValue('altro')
    await w.find('textarea').setValue('lo dice nemico')
    await w.find('input[type=checkbox]').setValue(true)
    await w.find('form').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('appartenenze/5/indizi/', { segmento: 30, tipo: 'altro', nota: 'lo dice nemico', contrario: true })
  })

  it('REQ-MOD-04 un evento: nome, tipo, luogo e chi vi partecipa, con ruolo e parte', async () => {
    simulaApi({ get }, { 'appartenenze/vocabolario/': vocabolario, 'eventi/': [] })
    post.mockResolvedValue({ nome: 'Assedio', partecipanti: [{}] })
    const { wrapper: w } = await monta(NuovoEvento, { segmento: 30, menzioni: PASSO })
    await apri(w)
    expect(w.findAll('.riga').map(r => r.text())).toEqual(['Ugo', 'Aldo', 'Ordine di prova'])   // un luogo non partecipa
    await w.find('input[type=text]').setValue('Assedio')
    const [tipo, dove] = w.findAll('select')
    await tipo.setValue('assedio'); await dove.setValue(4)
    await w.find('.riga input[type=checkbox]').setValue(true)
    await w.find('.riga select').setValue('guida')
    await w.find('.riga input[type=text]').setValue('Svevi')
    await w.find('form').trigger('submit'); await flushPromises()
    expect(post).toHaveBeenCalledWith('eventi/', { segmento: 30, tipo: 'assedio', nome: 'Assedio', luogo: 4,
      partecipanti: [{ scheda: 1, ruolo: 'guida', parte: 'Svevi' }] })
  })
})

describe('Eventi nella scheda', () => {
  const EVENTO: api.EventoScheda = { id: 8, tipo: 'battaglia', tipo_etichetta: 'battaglia', nome: 'Battaglia di prova', luogo: null, certezza: 'medium',
    periodo: { da: '1266-02-26', a: '1266-02-26', origine: 'studioso' }, partecipanti: [{ id: 80, scheda: UGO, ruolo: 'guida', ruolo_etichetta: 'guida o promotore', parte: 'Svevi', nota: '', ...LUOGO }] }
  it('REQ-MOD-04 partecipanti con ruolo e parte; toglierli è di chi amministra', async () => {
    const { wrapper: w } = await monta(EventiScheda, { scheda: UGO, voci: [EVENTO] })
    expect(w.text()).toContain('non vuol dire far parte dello stesso gruppo')
    expect(w.find('.questa').text().replace(/\s+/g, ' ')).toBe('Ugo guida o promotore · Svevi · Cronaca')
    amministra(); await flushPromises()
    await w.find('.chi button').trigger('click'); await flushPromises()
    expect(post).toHaveBeenCalledWith('eventi/8/togli-partecipante/', { partecipazione: 80 })
    expect(w.emitted('cambiati')).toHaveLength(1)
  })
})

it('REQ-MOD-04 il periodo dei passi dice quando è attestata, non quanto durò', () => {
  expect(periodo({ da: '1250-01-01', a: '1250-12-31', origine: 'passi' })).toBe('attestata nei passi: 1250')
  expect(periodo({ da: null, a: null, origine: 'passi' })).toBe('periodo non noto')
  expect(estremi('1250', '')).toEqual({ da: '1250-01-01', a: '' })
  expect(estremi('boh', '')).toBeNull()
})
