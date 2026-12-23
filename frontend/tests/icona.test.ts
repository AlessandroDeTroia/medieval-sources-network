// Icona del portale in stile 8 bit (REQ-UI-53): la stessa nella scheda del browser e accanto al nome.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { readFileSync } from 'node:fs'
import { mount } from '@vue/test-utils'
import { expect, it } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '../src/App.vue'

it('REQ-UI-53 la testata mostra accanto al nome la stessa icona della scheda del browser, decorativa', async () => {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:resto(.*)*', component: { template: '<i/>' } }] })
  await router.push('/')
  const app = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
  const icona = app.find('header .brand img')
  expect(icona.attributes('src')).toBe('/favicon.svg')
  expect(icona.attributes('alt')).toBe('')          // il nome è già scritto accanto
  expect(readFileSync('index.html', 'utf8')).toContain('href="./favicon.svg"')
  app.unmount()
})

it('REQ-UI-53 il disegno sta tutto sulla griglia di 16×16 punti', () => {
  const svg = readFileSync('public/favicon.svg', 'utf8')
  expect(svg).toContain('viewBox="0 0 16 16"')
  for (const [, x, y, n] of svg.matchAll(/M(\d+) (\d+)h(\d+)v1h-\3z/g)) {
    expect(Number(x) + Number(n)).toBeLessThanOrEqual(16)
    expect(Number(y)).toBeLessThan(16)
  }
  expect(svg.replace(/M\d+ \d+h(\d+)v1h-\1z/g, '')).not.toMatch(/ d="[^"]/)   // nessun altro tracciato
})
