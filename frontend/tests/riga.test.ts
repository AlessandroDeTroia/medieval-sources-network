// Dalle notifiche e dalle attività alla riga di cui parlano (REQ-UI-44).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import * as att from '../src/attivita'
import ArricchimentiPannello from '../src/components/ArricchimentiPannello.vue'
import AttivitaInCorso from '../src/components/AttivitaInCorso.vue'
import CampanellaNotifiche from '../src/components/CampanellaNotifiche.vue'
import CatalogoEdizioni from '../src/components/CatalogoEdizioni.vue'
import * as notifiche from '../src/notifiche'
import { createMemoryHistory, createRouter } from 'vue-router'
import { routes } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const adesso = new Date().toISOString()
const ARR = '/amministrazione?scheda=arricchimenti'
const lavoro = (id: number, over: Partial<api.Arricchimento> = {}) => ({ id, modulo: 'm', parametri: {}, nome_file: '', stato: 'finito',
  esito: {}, errore: '', avviato_da: 'admin', creato_il: adesso, iniziato_il: adesso, finito_il: adesso, ...over }) as api.Arricchimento
const edizione = (id: number) => ({ id, portale: 'textor', codice: `e${id}`, titolo: `Edizione ${String(id).padStart(2, '0')}`, url: 'https://x',
  gruppo: '', curatori: '', periodo: '', consistenza: '', doi: '', dimensione: '', note: '', tipo: 'documentaria', presente: true,
  fonte: null, fonte_slug: null, versioni: 0, segui: false, controllata_il: null, esito: '' })
let registro: api.Arricchimento[]
const smonta: (() => void)[] = []
const inVista = vi.fn()

async function apri(componente: object, path = '/') {
  const router = createRouter({ history: createMemoryHistory(), routes })
  await router.push(path)
  const w = mount(componente, { global: { plugins: [router] }, attachTo: document.body })
  smonta.push(() => w.unmount())
  await flushPromises()
  return { w, router }
}
const evidenziate = () => [...document.querySelectorAll('.riga-cercata')].map(x => x.id)

beforeEach(() => {
  registro = [lavoro(8, { stato: 'in corso', finito_il: null }), lavoro(7)]
  Element.prototype.scrollIntoView = function (this: Element) { inVista(this.id) }
  inVista.mockReset(); get.mockReset()
  get.mockImplementation(async (path: string) => {
    if (path === 'arricchimenti/moduli/' || path === 'fonti/versioni-in-uso/') return []
    if (path === 'arricchimenti/') return { results: structuredClone(registro) }
    if (path === 'arricchimenti/2/') return lavoro(2)
    if (path === 'catalogo/') return Array.from({ length: 60 }, (_, i) => edizione(i + 1))
    if (path === 'attivita/') return { in_corso: 1, attivita: [{ id: 1, tipo: 'arricchimento', titolo: 'Arricchimento: m', oggetto: 'arricchimento:8',
      collegamento: `${ARR}&lavoro=8`, stato: 'in corso', esito: '', avviata_da: 'admin', task_id: 't', creata_il: adesso, iniziata_il: adesso,
      finita_il: null, senza_notizie: false }] }
    if (path === 'notifiche/') return { non_lette: 0, notifiche: [{ id: 1, tipo: 'arricchimento', esito: 'ok', titolo: 'M: finito', testo: '',
      collegamento: `${ARR}&lavoro=7`, creata_il: adesso, letta: true }] }
    throw new Error(`404 – ${path}`)
  })
})
afterEach(() => {
  for (const f of smonta.splice(0)) f()
  att.fermaAttivita(); notifiche.fermaControllo()
  delete (Element.prototype as Partial<Element>).scrollIntoView
})

describe('Dalla voce alla riga', () => {
  it('REQ-UI-44 il registro degli arricchimenti mostra ed evidenzia il lavoro nominato dall\'indirizzo', async () => {
    const { router } = await apri(ArricchimentiPannello, `${ARR}&lavoro=7`)
    expect(evidenziate()).toEqual(['lavoro-7'])
    expect(inVista).toHaveBeenLastCalledWith('lavoro-7')
    expect(document.activeElement?.id).toBe('lavoro-7')
    registro.unshift(lavoro(9))                                          // avviato dopo aver aperto il pannello
    await router.push(`${ARR}&lavoro=9`); await flushPromises()
    expect(evidenziate()).toEqual(['lavoro-9'])
    expect(inVista).toHaveBeenLastCalledWith('lavoro-9')
    await router.push(ARR); await flushPromises()
    expect(evidenziate()).toEqual([])
  })

  it('REQ-UI-44 un lavoro più vecchio della prima pagina si chiede da solo; se non c\'è, lo si dice', async () => {
    const { w, router } = await apri(ArricchimentiPannello, `${ARR}&lavoro=2`)
    expect(evidenziate()).toEqual(['lavoro-2'])
    expect(w.findAll('.registro tbody tr')).toHaveLength(3)
    await router.push(`${ARR}&lavoro=99`); await flushPromises()
    expect(w.text()).toContain('Il lavoro cercato non è nel registro')
    expect(w.findAll('.registro tbody tr')).toHaveLength(2)
    await router.push(ARR); await flushPromises()
    expect(w.text()).not.toContain('Il lavoro cercato non è nel registro')
  })

  it.each([['attività in corso', AttivitaInCorso, 8], ['campanella', CampanellaNotifiche, 7]])(
    'REQ-UI-44 dal pannello: %s, anche con un secondo clic sulla stessa voce', async (_nome, pannello, id) => {
      const { w, router } = await apri({ components: { pannello, ArricchimentiPannello },
        template: '<pannello /><ArricchimentiPannello v-if="$route.path === \'/amministrazione\'" />' })
      const clic = async () => {
        await w.find('button.icona').trigger('click'); await flushPromises()
        await w.find('button.voce').trigger('click'); await flushPromises()
      }
      await clic()
      expect(router.currentRoute.value.fullPath).toBe(`${ARR}&lavoro=${id}`)
      expect(evidenziate()).toEqual([`lavoro-${id}`])
      expect(inVista).toHaveBeenLastCalledWith(`lavoro-${id}`)
      const prima = inVista.mock.calls.length
      await clic()
      expect(inVista.mock.calls.length).toBeGreaterThan(prima)
    })

  it('REQ-UI-44 un\'importazione apre il catalogo alla pagina della sua edizione, senza filtri', async () => {
    const { w, router } = await apri(CatalogoEdizioni, '/amministrazione?scheda=edizioni&q=e1&edizione=30')
    expect(evidenziate()).toEqual(['edizione-30'])
    expect(inVista).toHaveBeenLastCalledWith('edizione-30')
    expect(w.find('.pagine').text()).toContain('Pagina 2 di 3')
    await router.push('/amministrazione?scheda=edizioni&edizione=60'); await flushPromises()
    expect(evidenziate()).toEqual(['edizione-60'])
    await router.push('/amministrazione?scheda=edizioni&edizione=999'); await flushPromises()
    expect(evidenziate()).toEqual([])
  })
})
