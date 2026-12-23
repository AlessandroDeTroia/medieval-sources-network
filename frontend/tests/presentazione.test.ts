// La presentazione che il server scrive per chi non esegue JavaScript (REQ-NF-13, REQ-NF-22) è una copia della pagina
// «Il progetto» in ogni lingua. Se il test si ferma, la pagina è cambiata: npx vitest run tests/presentazione.test.ts -u
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { mount } from '@vue/test-utils'
import { expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import de from '../src/lingue/de.json'
import en from '../src/lingue/en.json'
import fr from '../src/lingue/fr.json'

const VOCABOLARI = { it: {}, en, de, fr } as const
const pulito = (s: string | null | undefined) => (s ?? '').replace(/[ \n\t]+/g, ' ').trim()

async function presentazione(lingua: keyof typeof VOCABOLARI) {
  // titoli e progetti collegati si traducono quando il modulo si carica: ogni lingua ha i suoi moduli
  vi.resetModules()
  const { usaVocabolario } = await import('../src/lingua')
  usaVocabolario(VOCABOLARI[lingua], lingua)
  const { sessione } = await import('../src/sessione')
  sessione.value = { autenticato: false, utente: null, amministratore: false, accesso_riservato: true, sezioni_pubbliche: [] }
  const { default: Pagina } = await import('../src/views/ProgettoView.vue')
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: Pagina }] })
  const pagina = mount(Pagina, { global: { plugins: [router], stubs: { RouterLink: true } } }).element as HTMLElement
  const sezione = (id: string) => {
    const s = pagina.querySelector(`section[aria-labelledby="${id}"]`)!
    return {
      titolo: pulito(s.querySelector('h2')!.textContent),
      paragrafi: [...s.querySelectorAll('p')].map(p => {
        // degli autori bastano nome e ruolo: contatti e ORCID sono già nei dati strutturati
        if (id === 'autori') p.querySelectorAll('a').forEach(a => { if (a.previousSibling) a.previousSibling.textContent = a.previousSibling.textContent!.replace(/, ORCID\s*$/, ''); a.remove() })
        return pulito(p.textContent)
      }),
    }
  }
  return {
    titolo: pulito(pagina.querySelector('h1')!.textContent),
    apertura: pulito(pagina.querySelector('.apertura-testo')!.textContent),
    sezioni: ['motivi', 'fonti', 'leggere', 'autori'].map(sezione),
    collegati: sezione('collegati').titolo,
    progetti: [...pagina.querySelectorAll('.collegati > div')].map(d => {
      const [descrizione, legame] = [...d.querySelectorAll('dd')].map(x => pulito(x.textContent))
      return { nome: d.querySelector('a')!.textContent, url: d.querySelector('a')!.getAttribute('href'), descrizione, legame }
    }),
  }
}

it('REQ-NF-13 REQ-NF-22 la copia per chi legge senza JavaScript è uguale alla pagina, in ogni lingua', async () => {
  const testi: Record<string, unknown> = {}
  for (const lingua of Object.keys(VOCABOLARI) as (keyof typeof VOCABOLARI)[]) testi[lingua] = await presentazione(lingua)
  await expect(`${JSON.stringify(testi, null, 1)}\n`).toMatchFileSnapshot('../../backend/config/presentazione.json')
})
