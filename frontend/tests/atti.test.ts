// Gli atti con i partecipanti per ruolo, nel Lettore e nella scheda (REQ-ARR-12, REQ-ARR-14).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import AttiScheda from '../src/components/AttiScheda.vue'
import AttoPartecipanti from '../src/components/AttoPartecipanti.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import LettoreView from '../src/views/LettoreView.vue'
import { monta, simulaApi } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const parte = (id: number, label: string, ruolo: string, altro: Partial<api.PartecipanteAtto> = {}): api.PartecipanteAtto => ({
  id, scheda: { id: id + 100, label, kind: 'person' }, ruolo, etichetta: ruolo, cerchia: '', provenienza: 'prov-inference',
  certezza: 'high', stato: 'non verificato', segmento: 1, ...altro })
const ATTO: api.Atto = {
  id: 1, documento: 7, versione: 3, titolo: 'Atto di prova', fonte: 'Edizione di prova', da: '1190-01-01', a: '1190-12-31',
  luogo: { id: 50, label: 'Troia', kind: 'place' },
  partecipanti: [parte(1, 'Roberto', 'autore'), parte(2, 'Leone', 'giudice'), parte(3, 'Tommaso', 'testimone', { cerchia: 'autore' }), parte(4, 'Maraldo', 'testimone')],
  nominati: [{ id: 60, label: 'Guglielmo II', kind: 'person' }] }

beforeEach(() => { azzeraSessione(); get.mockReset(); post.mockReset(); simulaApi({ get }, {}) })
const amministra = () => { sessione.value = { ...sessione.value, autenticato: true, amministratore: true } }

describe('Partecipanti di un atto', () => {
  it('REQ-ARR-12 REQ-ARR-14 ruolo per ruolo, con luogo, cerchia dei testimoni e nominati a parte', async () => {
    const { wrapper: w } = await monta(AttoPartecipanti, { atto: ATTO, scheda: 102 })
    expect(w.findAll('dt').map(x => x.text())).toEqual(['autore', 'giudice', 'testimone'])
    expect(w.findAll('dd')[2].findAll('a').map(a => a.text())).toEqual(['Tommaso', 'Maraldo'])
    expect(w.findAll('dd')[2].text().match(/della cerchia/g)).toHaveLength(1)        // dove non si sa non si dice niente
    expect(w.find('.questa').text()).toContain('Leone')
    expect(w.text()).toContain('Dato a')
    expect(w.find('summary').text()).toBe('Nominati senza un ruolo riconosciuto: 1')
    expect(w.text()).toContain('non ancora controllati')
    expect(w.find('select').exists()).toBe(false)
  })

  it('REQ-ARR-12 un ruolo convalidato non è più segnato come inferito', async () => {
    const { wrapper: w } = await monta(AttoPartecipanti, { atto: { ...ATTO, nominati: [], luogo: null, partecipanti: [parte(1, 'Roberto', 'autore', { stato: 'convalidato' })] } })
    expect(w.find('.inferita').exists() || w.find('details').exists() || w.text().includes('Dato a')).toBe(false)
  })

  it('REQ-ARR-12 un amministratore scrive la cerchia di un testimone; se il server rifiuta torna quella di prima', async () => {
    amministra()
    const { wrapper: w } = await monta(AttoPartecipanti, { atto: ATTO })
    const campo = w.findAll('select')[1]
    post.mockResolvedValueOnce({ ...ATTO, partecipanti: ATTO.partecipanti.map(p => p.id === 4 ? { ...p, cerchia: 'beneficiario', stato: 'convalidato' } : p) })
    await campo.setValue('beneficiario'); await flushPromises()
    expect(post).toHaveBeenCalledWith('atti/partecipazioni/4/cerchia/', { cerchia: 'beneficiario' })
    expect((w.findAll('select')[1].element as HTMLSelectElement).value).toBe('beneficiario')
    post.mockRejectedValueOnce(new Error('la partecipazione è rifiutata'))
    await w.findAll('select')[0].setValue(''); await flushPromises()
    expect(w.find('[role=alert]').text()).toContain('rifiutata')
    expect((w.findAll('select')[0].element as HTMLSelectElement).value).toBe('autore')
  })
})

describe('Atti nella scheda e nel Lettore', () => {
  it('REQ-ARR-14 a richiesta mostra gli altri partecipanti, con il filtro del ruolo e le pagine', async () => {
    const voci: api.AttoScheda[] = [{ id: 4, ruolo: 'testimone', etichetta: 'testimone', atto: 'Atto di prova', documento: 7, versione: 3,
      fonte: 'Edizione di prova', da: 1190, a: 1190, provenienza: 'prov-inference', stato: 'non verificato' }]
    const elenco: api.ElencoAtti = { atti: [ATTO], totale: 21, pagina: 1, pagine: 2,
      per_ruolo: [{ ruolo: 'autore', etichetta: 'autore', atti: 1 }, { ruolo: 'testimone', etichetta: 'testimone', atti: 20 }] }
    const { wrapper: w } = await monta(AttiScheda, { scheda: 104, voci, totale: 21 })
    expect(w.text()).toContain('Si mostrano i primi 1 atti di 21.')
    expect(get).not.toHaveBeenCalled()
    get.mockResolvedValue(elenco)
    await w.find('button').trigger('click'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('atti/', { scheda: 104, ruolo: '', pagina: 1 })
    expect(w.find('.questa').text()).toContain('Maraldo')
    await w.find('select').setValue('testimone'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('atti/', { scheda: 104, ruolo: 'testimone', pagina: 1 })
    await w.findAll('.row button')[1].trigger('click'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('atti/', { scheda: 104, ruolo: 'testimone', pagina: 2 })
    get.mockRejectedValueOnce(new Error('server spento'))
    await w.findAll('.row button')[1].trigger('click'); await flushPromises()
    expect(w.find('[role=alert]').text()).toBe('server spento')
    await w.setProps({ scheda: 105 })                       // un'altra scheda riparte dall'elenco breve
    expect(w.find('.relazioni').exists()).toBe(true)
  })

  it('REQ-ARR-14 il Lettore mostra l\'atto sotto il titolo del suo documento', async () => {
    simulaApi({ get }, {
      'versioni/3/testo/': { version: 3, totale_documenti: 1, pagina: 1, pagine: 1, documents: [
        { id: 7, xml_id: 'a1', title: 'Atto di prova', atto: ATTO, segments: [{ id: 1, index: 0, paragraph: 0, text: 'Ego Robertus', mentions: [] }] }] },
      'versioni/3/indice/': { documents: [] } })
    const { wrapper: w } = await monta(LettoreView, { version: '3' }, '/lettore/3')
    await flushPromises()
    expect(w.find('article .atto dt').text()).toBe('autore')
  })
})
