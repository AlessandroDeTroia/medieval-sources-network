// Misura quanto passa tra un clic su una vista e il disegno aggiornato di tutt'e due, grafo e mappa (REQ-ANA-22), nel
// browser e con la rete vera di un portale. L'obiettivo è circa un decimo di secondo (Wang Baldonado et al. 2000).
//   npm install -g playwright && npx playwright install chromium
//   NODE_PATH=$(npm root -g) node scripts/misura-collegamento.mjs [--portale https://…] [--query 'inferenze=1'] [--giri 12] [--solo telefono] [--profilo]
// Costruisce il portale in una cartella temporanea, con due agganci che servono solo qui (il grafo e la mappa, per sapere
// dove toccare), lo serve in locale e chiede i dati al portale scelto, in sola lettura; le risposte restano in
// --dati (di norma nella cartella temporanea), così due versioni si confrontano sugli stessi dati.
// Il tempo va dal rilascio del tasto, o del dito, alla fine del fotogramma che segue: comprende calcoli e disegno, non i
// millisecondi dello schermo. La seconda riga toglie l'attesa che le tele finiscano sullo schermo («Commit» nella traccia di
// Chromium): senza scheda grafica le disegna il processore, e pesa molto più che su un apparecchio vero. Il telefono è il profilo di Playwright con il processore rallentato di --freno volte (4).
// Playwright non è tra le dipendenze del portale; con un Chromium già installato: CHROMIUM=/percorso/chrome.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { createServer } from 'node:http'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { extname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'
import vue from '@vitejs/plugin-vue'
import { build } from 'vite'

const { chromium, devices } = createRequire(import.meta.url)('playwright')
const { values: o } = parseArgs({ options: {
  portale: { type: 'string', default: 'https://network.cesura.info' }, query: { type: 'string', default: '' },
  solo: { type: 'string', default: '' },                              // «computer» o «telefono»
  giri: { type: 'string', default: '12' }, freno: { type: 'string', default: '4' }, profilo: { type: 'boolean', default: false },
  radice: { type: 'string', default: fileURLToPath(new URL('..', import.meta.url)) },   // un'altra copia di frontend/, per il confronto
  dati: { type: 'string', default: join(tmpdir(), 'msn-misura-dati') }, foto: { type: 'string', default: '' },
} })
const radice = o.radice, sito = join(tmpdir(), `msn-misura-sito-${process.pid}`)
const giri = Number(o.giri)
mkdirSync(o.dati, { recursive: true })

// ------------------------------------------------------------------ il portale, con gli agganci per la prova
const AGGANCI = { 'GraphCanvas.vue': ['  collegaEventi(renderer)\n', '  ;(window as any).__grafo = renderer\n'], 'PlacesMap.vue': ["  map.on('zoomend', ridimensionaCerchi)\n", '  ;(window as any).__mappa = { map, luoghi: () => props.places }\n'] }
const agganci = { name: 'agganci-misura', enforce: 'pre', transform(codice, id) {
  const a = AGGANCI[id.split('/').pop()]
  if (!a) return
  if (!codice.includes(a[0])) throw new Error(`${id}: non trovo «${a[0].trim()}», l'aggancio va aggiornato`)
  return codice.replace(a[0], a[0] + a[1])
} }
await build({ root: radice, configFile: false, plugins: [agganci, vue()], logLevel: 'error', build: { outDir: sito, emptyOutDir: true, minify: !o.profilo } })

const TIPI = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.png': 'image/png', '.json': 'application/json' }
async function dati(indirizzo) {
  const file = join(o.dati, createHash('sha256').update(o.portale + indirizzo).digest('hex').slice(0, 24) + '.json')
  if (existsSync(file)) return JSON.parse(readFileSync(file, 'utf8'))
  for (let prova = 0; ; prova++) {
    try {
      const r = await fetch(o.portale + indirizzo, { headers: { Accept: 'application/json' } })
      if (r.status >= 500) throw new Error(`${r.status} da ${indirizzo}`)
      const risposta = { stato: r.status, corpo: await r.text() }
      writeFileSync(file, JSON.stringify(risposta))
      return risposta
    } catch (e) { if (prova >= 4) throw e }
  }
}
const server = createServer(async (req, res) => {
  try {
    if (req.url.startsWith('/api/')) {
      const r = await dati(req.url)
      return res.writeHead(r.stato, { 'Content-Type': 'application/json' }).end(r.corpo)
    }
    const percorso = join(sito, decodeURIComponent(new URL(req.url, 'http://x').pathname))
    const file = percorso.startsWith(sito) && extname(percorso) && existsSync(percorso) ? percorso : join(sito, 'index.html')
    res.writeHead(200, { 'Content-Type': TIPI[extname(file)] ?? 'application/octet-stream' }).end(readFileSync(file))
  } catch (e) { console.error(String(e)); res.writeHead(502).end('{}') }
})
await new Promise(ok => server.listen(0, '127.0.0.1', ok))
const base = `http://127.0.0.1:${server.address().port}/esplora${o.query ? `?${o.query}` : ''}`

// ------------------------------------------------------------------ la prova
const mediana = v => [...v].sort((a, b) => a - b)[Math.floor((v.length - 1) / 2)]
const alto = v => [...v].sort((a, b) => a - b)[Math.ceil(v.length * .95) - 1]

async function prova(browser, nome, opzioni, freno) {
  const contesto = await browser.newContext({ ...opzioni, locale: 'it-IT' }), pagina = await contesto.newPage()
  pagina.on('pageerror', e => console.error('errore nella pagina:', e.message))
  // le tessere non servono alla misura, e il server di OpenStreetMap non è fatto per le prove automatiche
  await pagina.route(/tile\.openstreetmap/, r => r.abort())
  await pagina.addInitScript(() => {
    window.__tempi = []
    let da = 0, ultimo = 0
    addEventListener('pointerup', e => { da = e.timeStamp; performance.mark('misura-da') }, true)
    // Sigma risponde a «touchend», Leaflet al «click» che segue: vale l'ultimo dei due. Nel fotogramma dopo si disegna tutto
    for (const tipo of ['touchend', 'click']) addEventListener(tipo, () => {
      const io = ++ultimo
      requestAnimationFrame(() => setTimeout(() => { if (io === ultimo) { performance.mark('misura-a'); window.__tempi.push(performance.now() - da) } }, 0))
    }, true)
  })
  await pagina.goto(base)
  await pagina.waitForFunction(() => window.__grafo && window.__mappa?.luoghi().length, null, { timeout: 120000 })
  await pagina.waitForTimeout(1000)
  await pagina.waitForFunction(() => !document.querySelector('.barra .ferma'), null, { timeout: 30000 })     // la disposizione a forze è finita
  await pagina.waitForTimeout(500)
  const cdp = await contesto.newCDPSession(pagina)
  if (freno > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate: freno })
  const tocca = (x, y) => opzioni.hasTouch ? pagina.touchscreen.tap(x, y) : pagina.mouse.click(x, y)
  /** I punti da toccare: chi e che cosa ha più legami, e poi via via gli altri, se stanno in vista e nessuno li copre. */
  const punti = vista => pagina.evaluate(([vista, quanti]) => {
    const libero = (tela, x, y) => { const e = document.elementFromPoint(x, y); return !!e && tela.contains(e) }
    const out = [], preso = (x, y) => out.some(p => Math.hypot(p.x - x, p.y - y) < 14)
    if (vista === 'grafo') {
      const r = window.__grafo, g = r.getGraph(), tela = r.getContainer(), b = tela.getBoundingClientRect()
      for (const n of g.nodes().sort((a, c) => g.degree(c) - g.degree(a))) {
        const a = g.getNodeAttributes(n), p = r.graphToViewport(a), x = p.x + b.x, y = p.y + b.y
        if (!preso(x, y) && libero(tela, x, y)) out.push({ x, y })
        if (out.length >= quanti) break
      }
    } else {
      const { map, luoghi } = window.__mappa, tela = map.getContainer(), b = tela.getBoundingClientRect()
      for (const l of [...luoghi()].sort((a, c) => (c.weight ?? 0) - (a.weight ?? 0))) {
        const p = map.latLngToContainerPoint([l.lat, l.lon]), x = p.x + b.x, y = p.y + b.y
        if (!preso(x, y) && libero(tela, x, y)) out.push({ x, y })
        if (out.length >= quanti) break
      }
    }
    return out
  }, [vista, giri])
  const stato = () => pagina.evaluate(() => document.querySelector('.guida-mappa, .mappa-guida')?.textContent ?? document.querySelector('.riquadro-mappa')?.textContent ?? '')
  const inVista = s => pagina.evaluate(s => document.querySelector(s)?.scrollIntoView({ block: 'center', behavior: 'instant' }), s)
  const esci = async () => { await pagina.evaluate(() => window.__grafo.getContainer().dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))); await pagina.waitForTimeout(200) }
  async function serie(vista) {
    const scelta = [], via = [], tela = vista === 'grafo' ? '.grafo-canvas' : '.mappa-luoghi'
    let vuoti = 0
    for (let i = 0; i < giri; i++) {
      await inVista(tela)
      await pagina.evaluate(() => window.__grafo.getCamera().setState({ x: .5, y: .5, ratio: 1, angle: 0 }))
      await pagina.waitForTimeout(300)
      const p = (await punti(vista))[i]
      if (!p) break
      const prima = await stato()
      await pagina.evaluate(() => { window.__tempi.length = 0 })
      await tocca(p.x, p.y)
      await pagina.waitForFunction(() => window.__tempi.length)
      const t = await pagina.evaluate(() => window.__tempi.at(-1))
      if (await stato() === prima) { vuoti++; continue }                // toccato lo sfondo, o niente: non è una misura
      scelta.push(t)
      await pagina.waitForTimeout(700)
      if (o.foto && i === 0) await pagina.screenshot({ path: join(o.foto, `${nome}-${vista}.png`) })
      via.push(await pagina.evaluate(() => new Promise(ok => {
        const da = performance.now()
        window.__grafo.getContainer().dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
        requestAnimationFrame(() => setTimeout(() => ok(performance.now() - da), 0))
      })))
      await esci()
    }
    return { scelta, via, vuoti }
  }
  if (o.profilo) { await cdp.send('Profiler.enable'); await cdp.send('Profiler.setSamplingInterval', { interval: 200 }) }
  const riga = (cosa, v) => console.log(v.length ? `${nome.padEnd(10)} ${cosa.padEnd(28)} mediana ${mediana(v).toFixed(0).padStart(4)} ms   95% ${alto(v).toFixed(0).padStart(4)} ms   (${v.length} prove)` : `${nome} ${cosa}: nessuna prova riuscita`)
  for (const [vista, frase] of [['grafo', 'persona scelta nel grafo'], ['mappa', 'luogo scelto sulla mappa']]) {
    if (o.profilo) await cdp.send('Profiler.start')
    else await browser.startTracing(pagina, { categories: ['devtools.timeline', 'blink.user_timing'] })
    const s = await serie(vista)
    const senzaAttesa = o.profilo ? [] : senzaCommit(JSON.parse((await browser.stopTracing()).toString()).traceEvents)
    if (o.profilo) riassumi((await cdp.send('Profiler.stop')).profile)
    riga(frase, s.scelta)
    if (senzaAttesa.length) riga('  senza attesa del disegno', senzaAttesa)
    riga('  scelta tolta', s.via)
    if (s.vuoti) console.log(`${nome.padEnd(10)}   ${s.vuoti} tocchi senza effetto, non contati`)
  }
  // lo stesso tocco dove non succede nulla: è il tempo che il browser e questo computer mettono comunque
  await inVista('.testata h1')
  const b = await pagina.locator('.testata h1').boundingBox(), vuoto = []
  for (let i = 0; i < giri; i++) {
    await pagina.evaluate(() => { window.__tempi.length = 0 })
    await tocca(b.x + b.width / 2, b.y + b.height / 2)
    await pagina.waitForFunction(() => window.__tempi.length)
    await pagina.waitForTimeout(150)
    vuoto.push(await pagina.evaluate(() => window.__tempi.at(-1)))
  }
  riga('tocco a vuoto, per confronto', vuoto)
  await contesto.close()
}
/** Dalla traccia: ogni misura meno il tempo in cui la pagina aspetta che le tele siano disegnate. */
function senzaCommit(eventi) {
  const quando = nome => eventi.filter(e => e.name === nome).sort((a, b) => a.ts - b.ts)
  const da = quando('misura-da'), a = quando('misura-a'), attese = eventi.filter(e => e.name === 'Commit' && e.ph === 'X' && e.pid === da[0]?.pid && e.tid === da[0]?.tid)
  return da.flatMap((d, i) => {
    const fine = a.filter(x => x.ts > d.ts && x.ts < (da[i + 1]?.ts ?? Infinity)).at(-1)?.ts
    if (!fine) return []
    return [(fine - d.ts - attese.reduce((s, c) => s + Math.max(0, Math.min(fine, c.ts + c.dur) - Math.max(d.ts, c.ts)), 0)) / 1000]
  })
}
/** Con --profilo: le funzioni che occupano di più il processore, da sole. */
function riassumi(p) {
  const nodi = new Map(p.nodes.map(n => [n.id, n])), tempo = new Map()
  p.samples.forEach((id, i) => {
    const f = nodi.get(id).callFrame, k = `${f.functionName || '(anonima)'} ${f.url.split('/').pop()}:${f.lineNumber + 1}`
    tempo.set(k, (tempo.get(k) ?? 0) + p.timeDeltas[i] / 1000)
  })
  for (const [k, ms] of [...tempo].filter(([k]) => !/^\((idle|program)\)/.test(k)).sort((a, b) => b[1] - a[1]).slice(0, 25)) console.log(`  ${ms.toFixed(0).padStart(6)} ms  ${k}`)
}

const browser = await chromium.launch({ executablePath: process.env.CHROMIUM })
if (o.solo !== 'telefono') await prova(browser, 'computer', { viewport: { width: 1440, height: 900 } }, 1)
if (o.solo !== 'computer') await prova(browser, 'telefono', devices['Pixel 7'], Number(o.freno))
await browser.close()
server.close()
rmSync(sito, { recursive: true, force: true })
