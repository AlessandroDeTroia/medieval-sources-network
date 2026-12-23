// Disegna public/anteprima.png, l'immagine che social e chat mostrano accanto a un collegamento al portale (REQ-NF-13):
// 1200×630 punti, con l'icona, i colori e i caratteri del portale. Va rifatta solo se cambiano nome, motto o icona:
//   npm install -g playwright && npx playwright install chromium
//   NODE_PATH=$(npm root -g) node scripts/anteprima.mjs
// (Playwright non è tra le dipendenze del portale; con un Chromium già installato: CHROMIUM=/percorso/chrome.)
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'

const { chromium } = createRequire(import.meta.url)('playwright')
const qui = p => fileURLToPath(new URL(p, import.meta.url))
const carattere = (nome, peso) => {
  const file = readFileSync(qui(`../node_modules/@fontsource/${nome}/files/${nome}-latin-${peso}-normal.woff2`))
  return `@font-face { font-family: "${nome}"; font-weight: ${peso}; src: url(data:font/woff2;base64,${file.toString('base64')}) }`
}
const icona = readFileSync(qui('../public/favicon.svg'), 'utf8')

const html = `<!doctype html><html lang="it"><style>
${carattere('alegreya-sans-sc', 700)}${carattere('alegreya-sans', 400)}${carattere('alegreya-sans', 500)}
* { box-sizing: border-box; margin: 0 }
body { width: 1200px; height: 630px; background: #f1f2f0; color: #1c2127; font-family: alegreya-sans; display: flex; flex-direction: column }
main { flex: 1; display: grid; grid-template-columns: 320px 1fr; gap: 64px; align-items: center; padding: 0 80px }
svg { width: 320px; height: 320px; display: block }
h1 { font: 700 84px/1 alegreya-sans-sc; letter-spacing: .01em }
p { font-size: 42px; line-height: 1.2; margin-top: 28px; color: #b0391d; font-weight: 500 }
footer { background: #1c2127; color: #eef0f2; font-size: 30px; padding: 22px 80px; display: flex; justify-content: space-between }
</style><main>${icona}<div><h1>Medieval Sources Network</h1><p>Reti sociali nelle fonti medievali</p></div></main>
<footer><span>network.cesura.info</span><span>CESURA</span></footer></html>`

const browser = await chromium.launch({ executablePath: process.env.CHROMIUM })
const pagina = await browser.newPage({ viewport: { width: 1200, height: 630 } })
await pagina.setContent(html)
await pagina.evaluate(() => document.fonts.ready)
await pagina.screenshot({ path: qui('../public/anteprima.png') })
await browser.close()
