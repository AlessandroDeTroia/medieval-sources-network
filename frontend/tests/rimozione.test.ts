// Scollegare o eliminare una fonte o un gruppo da «Fonti e corpus»; decidere una volta sola su tutto il gruppo
// (REQ-AGG-10). Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), modifica: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import * as att from '../src/attivita'
import RimuoviFonti from '../src/components/RimuoviFonti.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import FontiView from '../src/views/FontiView.vue'
import RevisioneView from '../src/views/RevisioneView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const admin = () => { sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false } }
const RIEPILOGO: api.RiepilogoRimozione = {
  fonti: [{ id: 3, nome: 'Reg. Ang. IV', attiva: true }], attive: 1, versioni: 2, documenti: 1261, frasi: 4000, menzioni: 9800,
  anomalie: 172, schede: { coinvolte: 2440, anche_altrove: 300, da_eliminare: 2100, conservate: 40 }, reti_salvate: 1,
  edizioni_nel_catalogo: 1,
}
beforeEach(() => { get.mockReset(); post.mockReset(); azzeraSessione(); att.fermaAttivita() })
afterEach(() => att.fermaAttivita())

describe('Scollegare o eliminare', () => {
  it('REQ-AGG-10 i numeri prima, poi scollegare con il motivo o ricollegare', async () => {
    let riepilogo = structuredClone(RIEPILOGO)
    get.mockImplementation(async () => structuredClone(riepilogo))
    const { wrapper } = await monta(RimuoviFonti, { tipo: 'fonte', id: 3, nome: 'Reg. Ang. IV' })
    await flushPromises()
    expect(wrapper.find('.numeri').text()).toContain('2 versioni · 1.261 documenti · 9.800 menzioni · 2.440 schede, di cui 300 anche in altre fonti')
    const pericolosa = wrapper.find('.pericolosa').text()
    expect(pericolosa).toContain('2.100 schede che resterebbero senza menzioni si eliminano')
    expect(pericolosa).toContain('40 restano, perché qualcuno ci ha lavorato')
    expect(pericolosa).toContain('1 reti salvate restano')
    expect(pericolosa).toContain("l'edizione resta nel catalogo, non più seguita")
    expect(pericolosa).not.toContain('anche il gruppo')
    await wrapper.find('.strada button').trigger('click')                     // senza motivo
    expect(wrapper.find('.error').text()).toContain('Scrivi il motivo')
    await wrapper.find('.strada input').setValue('in revisione')
    riepilogo = { ...riepilogo, attive: 0, fonti: [{ ...riepilogo.fonti[0], attiva: false }] }
    post.mockResolvedValueOnce({})
    await wrapper.find('.strada button').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('fonti/3/attiva/', { attiva: false, motivo: 'in revisione' })
    expect(wrapper.find('.ok').text()).toContain('Scollegata')
    expect(wrapper.emitted('cambiata')).toHaveLength(1)
    const ricollega = wrapper.findAll('.strada button').find(b => b.text().includes('Ricollega'))!
    post.mockRejectedValueOnce(new Error('403'))
    await ricollega.trigger('click'); await flushPromises()
    expect(wrapper.find('.error').text()).toBe('403')
    post.mockResolvedValueOnce({})
    await ricollega.trigger('click'); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('fonti/3/attiva/', { attiva: true })
    await wrapper.find('button.chiudi').trigger('click')
    expect(wrapper.emitted('chiudi')).toHaveLength(1)
  })

  it('REQ-AGG-10 eliminare chiede il nome esatto; il lavoro in coda si segue fino alla fine', async () => {
    let attivita: api.Attivita[] = []
    get.mockImplementation(async (path: string) => {
      if (path === 'attivita/') return { in_corso: 0, attivita }
      return structuredClone({ ...RIEPILOGO, gruppo: { id: 5, nome: 'Registri' }, fonti: [RIEPILOGO.fonti[0], { id: 4, nome: 'II', attiva: false }] })
    })
    const { wrapper } = await monta(RimuoviFonti, { tipo: 'gruppo', id: 5, nome: 'Registri', versione: 9 })
    await flushPromises()
    expect(wrapper.find('.numeri').text()).toContain('2 fonti (1 collegate)')
    expect(wrapper.find('.pericolosa').text()).toContain('anche il gruppo si elimina')
    expect(wrapper.find('.blocco a').attributes('href')).toBe('/revisione?versione=9&vista=decidi&blocco=gruppo')
    expect(wrapper.findAll('.strada button').map(b => b.text())).toContain('Ricollega le 1 scollegate')
    const elimina = wrapper.find('.pericolosa button.pericolo')
    expect(elimina.attributes('disabled')).toBeDefined()
    await wrapper.find('.pericolosa input').setValue('registri')
    expect(elimina.attributes('disabled')).toBeDefined()
    await wrapper.find('.pericolosa form').trigger('submit')                   // il nome non è quello: nulla parte
    expect(post).not.toHaveBeenCalled()
    await wrapper.find('.pericolosa input').setValue('Registri')
    post.mockResolvedValueOnce({ task: 't-el' })
    await wrapper.find('.pericolosa form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('gruppi/5/elimina/', { conferma: 'Registri' })
    expect(wrapper.find('[role=status]').text()).toContain('Eliminazione in corso')
    attivita = [{ id: 1, tipo: 'eliminazione', titolo: 'Eliminazione di 2 fonti', oggetto: 'gruppo:5', collegamento: '/fonti',
      stato: 'finita', esito: '2 fonti, 2 versioni', avviata_da: 'admin', task_id: 't-el', creata_il: '', iniziata_il: '',
      finita_il: '', senza_notizie: false }]
    await att.aggiornaAttivita(); await flushPromises()
    expect(wrapper.find('.ok').text()).toBe('Eliminazione fatta: 2 fonti, 2 versioni.')
    expect(wrapper.emitted('cambiata')).toHaveLength(1)
    // esecuzione immediata, errore del lavoro, errore della richiesta
    await wrapper.find('.pericolosa input').setValue('Registri')
    post.mockResolvedValueOnce({ task: 't2', esito: { versioni: 2, documenti: 10, schede_eliminate: 5, schede_conservate: 1 } })
    await wrapper.find('.pericolosa form').trigger('submit'); await flushPromises()
    expect(wrapper.find('.ok').text()).toBe('Eliminazione fatta: 2 versioni, 10 documenti; 5 schede eliminate, 1 conservate.')
    await wrapper.find('.pericolosa input').setValue('Registri')
    post.mockResolvedValueOnce({ task: 't3' })
    await wrapper.find('.pericolosa form').trigger('submit'); await flushPromises()
    attivita = [{ ...attivita[0], task_id: 't3', stato: 'errore', esito: 'IntegrityError' }]
    await att.aggiornaAttivita(); await flushPromises()
    expect(wrapper.find('.error').text()).toBe('Eliminazione non riuscita: IntegrityError')
    await wrapper.find('.pericolosa input').setValue('Registri')
    post.mockRejectedValueOnce(new Error('per confermare scrivi esattamente «Registri»'))
    await wrapper.find('.pericolosa form').trigger('submit'); await flushPromises()
    expect(wrapper.find('.error').text()).toContain('per confermare')
  })

  it('REQ-AGG-10 il riepilogo che non arriva lo dice', async () => {
    get.mockRejectedValue(new Error('403'))
    const { wrapper } = await monta(RimuoviFonti, { tipo: 'fonte', id: 3, nome: 'X' })
    await flushPromises()
    expect(wrapper.find('.error').text()).toBe('403')
    expect(wrapper.find('.strade').exists()).toBe(false)
  })

  it('REQ-AGG-10 in «Fonti e corpus» un solo punto per la fonte e per il gruppo, solo per gli amministratori', async () => {
    simulaApi(api as never, { 'fonti/panoramica/': d.panoramica, 'gruppi/proposte/': [], 'fonti/1/rimozione/': RIEPILOGO,
      'gruppi/5/rimozione/': { ...RIEPILOGO, gruppo: { id: 5, nome: d.panoramica.gruppi[0].nome } } })
    const ospite = await monta(FontiView)
    expect(ospite.wrapper.find('button[aria-label^="Scollega o elimina"]').exists()).toBe(false)
    ospite.wrapper.unmount()
    admin()
    const { wrapper } = await monta(FontiView)
    await wrapper.find('button[aria-label^="Scollega o elimina tutte le fonti del gruppo"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('.rimuovi').attributes('aria-label')).toBe('Scollegare o eliminare «Registri della cancelleria angioina»')
    await wrapper.find('.rimuovi button.chiudi').trigger('click')
    expect(wrapper.find('.rimuovi').exists()).toBe(false)
    await wrapper.find('button[aria-label="Scollega o elimina: Pseudo-Iamsilla, Historia"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('.rimuovi').attributes('aria-label')).toBe('Scollegare o eliminare «Pseudo-Iamsilla, Historia»')
    await wrapper.find('.rimuovi button.chiudi').trigger('click')
    expect(wrapper.find('.rimuovi').exists()).toBe(false)
  })
})

describe('Decidere su tutto il gruppo', () => {
  it('REQ-AGG-10 in Revisione, una volta sola per tutte le edizioni del gruppo', async () => {
    admin()
    const e = { id: 3, fonte: 'Registri angioini IV', slug: 'mm-ra04', portale: 'Mezzogiorno medievale', versione: 'c', importata: '',
      esito: 'in quarantena', esito_proposto: 'in quarantena', motivazione: '', esito_deciso_da: null, esito_deciso_il: null,
      anomalie: { aperte: 2, alta: 0, media: 0, bassa: 2, da_rivedere: 2, alta_da_rivedere: 0, media_da_rivedere: 0, riviste: 0, non_piu_rilevate: 0 },
      documenti: 1, ultimo_controllo: null, rielaborata_il: null, gruppo: { id: 5, nome: 'Registri', edizioni: 48 } }
    simulaApi(api as never, { 'versioni/revisione/': [e], 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli),
      'versioni/3/statistiche/': d.statistiche })
    const { wrapper } = await monta(RevisioneView, {}, '/revisione?versione=3&vista=decidi&blocco=gruppo')
    await flushPromises()
    const scelta = wrapper.find('.gruppo-blocco input[type=checkbox]')
    expect((scelta.element as HTMLInputElement).checked).toBe(true)
    expect(wrapper.find('.gruppo-blocco').text()).toContain('tutte le 48 edizioni del gruppo «Registri»')
    const [blocco, esito] = wrapper.findAll('.azioni form')
    expect(blocco.text()).toContain('di tutte le edizioni del gruppo')
    expect(esito.text()).toContain('Esito delle edizioni del gruppo')
    await blocco.find('input[required]').setValue('Serie rivista')
    post.mockResolvedValueOnce({ decise: 300, edizioni: 48 })
    await blocco.trigger('submit'); await flushPromises()
    expect(post.mock.calls.at(-1)![1]).toMatchObject({ version: 3, gruppo: true, reason: 'Serie rivista' })
    expect(wrapper.find('[role=status]').text()).toContain('300 anomalie segnate come riviste in 48 edizioni del gruppo')
    await esito.find('input[required]').setValue('Serie accettata')
    post.mockResolvedValueOnce({ ...e, esito: 'accettato', edizioni_decise: 48 })
    await esito.trigger('submit'); await flushPromises()
    expect(post.mock.calls.at(-1)![1]).toMatchObject({ gruppo: true, motivazione: 'Serie accettata' })
    expect(wrapper.find('[role=status]').text()).toContain('Esito di 48 edizioni del gruppo: accettato')
    await scelta.setValue(false)
    expect(wrapper.findAll('.azioni form')[0].text()).toContain('di questa edizione')
    await wrapper.findAll('.azioni form')[0].find('input[required]').setValue('una')
    post.mockResolvedValueOnce({ decise: 2 })
    await wrapper.findAll('.azioni form')[0].trigger('submit'); await flushPromises()
    expect(post.mock.calls.at(-1)![1]).not.toHaveProperty('gruppo')
    expect(wrapper.find('[role=status]').text()).toBe('2 anomalie segnate come riviste.')
  })
})
