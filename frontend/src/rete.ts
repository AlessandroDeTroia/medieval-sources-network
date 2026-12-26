// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Calcoli sul grafo fatti nel browser, sulla rete già arrivata dal server: filtri di visualizzazione per le reti
// grandi e il riquadro «In evidenza». Non chiedono nulla al server; le misure per nodo (grado, forza,
// betweenness, closeness, eigenvector, comunità) sono quelle calcolate dal server e qui si ordinano soltanto.
import { formatoNumeri, LOCALE, percento, tr } from './lingua'
import type { GraphData } from './api'
import { analisiPonti, centriVicini, elenca, Z_CENTRO, type AnalisiPonti } from './ponti'
import { LEGAMI_PER_FRASE, legamiDi, legamiForti, menzioniInferite, type Base, type Coppia } from './prove'

export type Nodo = GraphData['nodes'][number]          // [id, etichetta, menzioni, tipo, inferite]
export type Arco = GraphData['edges'][number]          // [a, b, peso]

export interface FiltriVista {
  pesoMinimo: number             // legami più deboli di così non si disegnano
  soloComponentePrincipale: boolean
  massimoNodi: number            // 0 = tutti; altrimenti i primi per forza
}
export const FILTRI_PREDEFINITI: FiltriVista = { pesoMinimo: 0, soloComponentePrincipale: false, massimoNodi: 0 }
/** Oltre questa soglia la vista parte dai nodi più forti: disegnare tutto rallenta senza aggiungere leggibilità. */
export const NODI_MOLTI = 1500

/** Componenti connesse (visita in ampiezza): elenco di insiemi di id, dalla più grande. */
export function componenti(nodi: Nodo[], archi: Arco[]): Set<number>[] {
  const vicini = new Map<number, number[]>(nodi.map(([id]) => [id, []]))
  for (const [a, b] of archi) { vicini.get(a)?.push(b); vicini.get(b)?.push(a) }
  const visti = new Set<number>()
  const out: Set<number>[] = []
  for (const [id] of nodi) {
    if (visti.has(id)) continue
    const comp = new Set<number>([id])
    const coda = [id]
    visti.add(id)
    while (coda.length) {
      for (const v of vicini.get(coda.pop()!) ?? []) {
        if (!visti.has(v)) { visti.add(v); comp.add(v); coda.push(v) }
      }
    }
    out.push(comp)
  }
  return out.sort((x, y) => y.size - x.size)
}

/** La rete da disegnare: filtri della vista applicati alla rete calcolata (misure invariate). */
export function filtra(rete: GraphData, f: FiltriVista): GraphData & { nascosti: number } {
  let archi = rete.edges.filter(([, , w]) => w >= f.pesoMinimo)
  let nodi = rete.nodes
  if (f.pesoMinimo > 0) {                     // un nodo rimasto senza legami non dice più nulla
    const usati = new Set(archi.flatMap(([a, b]) => [a, b]))
    nodi = nodi.filter(([id]) => usati.has(id))
  }
  if (f.massimoNodi > 0 && nodi.length > f.massimoNodi) {
    const forza = (id: number) => rete.measures[String(id)]?.forza ?? 0
    const tenuti = new Set([...nodi].sort((x, y) => forza(y[0]) - forza(x[0])).slice(0, f.massimoNodi).map(([id]) => id))
    nodi = nodi.filter(([id]) => tenuti.has(id))
  }
  let ids = new Set(nodi.map(([id]) => id))
  archi = archi.filter(([a, b]) => ids.has(a) && ids.has(b))
  if (f.soloComponentePrincipale && nodi.length) {
    const principale = componenti(nodi, archi)[0]
    nodi = nodi.filter(([id]) => principale.has(id))
    ids = principale
    archi = archi.filter(([a, b]) => ids.has(a) && ids.has(b))
  }
  return { ...rete, nodes: nodi, edges: archi, nascosti: rete.nodes.length - nodi.length }
}

// ------------------------------------------------------------------ grandezza di nodi e legami nel disegno (REQ-ANA-32)
/** Quanto i valori si distinguono: 0 se quasi tutti sono vicini al massimo, verso 1 se pochi spiccano sugli altri. */
export function contrasto(valori: number[]): number {
  if (!valori.length) return 0
  const v = [...valori].sort((a, b) => a - b)
  const max = v[v.length - 1]
  return max > 0 ? 1 - Math.max(0, v[Math.floor((v.length - 1) / 2)]) / max : 0
}
/** Raggio dei nodi in pixel. L'area segue il valore, ma il massimo dipende da due cose: lo spazio che ogni nodo ha nel
 *  riquadro, e quanto i valori si distinguono. Se il grado è lo stesso per tutti la grandezza non dice nulla: i nodi
 *  restano piccoli e si vedono i legami. */
export function raggioNodi(valori: number[], larghezza: number, altezza: number): (valore: number) => number {
  const max = valori.reduce((m, v) => Math.max(m, v), 0)
  const spazio = Math.sqrt((larghezza * altezza) / Math.max(1, valori.length))
  const ampio = Math.max(8, Math.min(16, 0.3 * spazio))
  const minimo = Math.max(1.7, Math.min(3.5, 0.08 * spazio))
  const tetto = minimo + (ampio - minimo) * (0.3 + 0.7 * contrasto(valori))
  return v => minimo + (tetto - minimo) * (max > 0 ? Math.sqrt(Math.max(0, v) / max) : 0)
}
/** Spessore dei legami in pixel, con lo stesso criterio: pesi tutti uguali, linee sottili tutte uguali. */
export function spessoreLegami(pesi: number[]): (peso: number) => number {
  const max = pesi.reduce((m, w) => Math.max(m, w), 0)
  const c = contrasto(pesi)
  return w => 0.9 + 3.6 * c * (max > 0 ? Math.sqrt(Math.max(0, w) / max) : 0)
}

/** Il gruppo principale si allarga verso l'anello di chi ne è staccato (REQ-UI-62), e il centro, più fitto, più dei margini.
 *  Ognuno si allontana lungo il suo raggio: direzioni e ordine delle distanze dal centro non cambiano, gli altri nodi restano
 *  dove sono. Le costanti sono scelte di disegno, guardate sulle reti del portale. */
export function allargaCentro(punti: Record<string, { x: number; y: number }>, principale: string[]): Record<string, { x: number; y: number }> {
  if (principale.length < 3) return punti
  const dentro = new Set(principale)
  let x = 0, y = 0
  for (const n of principale) { x += punti[n].x / principale.length; y += punti[n].y / principale.length }
  const distanza = (n: string) => Math.hypot(punti[n].x - x, punti[n].y - y)
  const crescenti = (nodi: string[]) => nodi.map(distanza).sort((a, b) => a - b)
  // i pochi nodi più lontani, da una parte e dall'altra, non decidono la misura
  const vicini = crescenti(principale), lontani = crescenti(Object.keys(punti).filter(n => !dentro.has(n)))
  const ora = vicini[Math.floor((vicini.length - 1) * .98)] || 1
  const poi = lontani.length ? Math.max(ora, .92 * lontani[Math.floor(lontani.length * .05)]) : ora
  const nuovi = { ...punti }
  for (const n of principale) {
    const r = distanza(n)
    if (!r || r >= poi) continue
    const k = Math.max(1, poi * Math.min(1, r / ora) ** .8 / r)
    nuovi[n] = { x: x + (punti[n].x - x) * k, y: y + (punti[n].y - y) * k }
  }
  return nuovi
}
/** Opacità dei legami (REQ-UI-61): piena finché sono pochi, poi cala con la radice di quanti ne cadono nel riquadro. Dove le
 *  linee si sovrappongono il grigio si somma: si vede dove la rete è fitta senza che diventi una macchia sola.
 *  Le costanti sono scelte di disegno, guardate sulle reti del portale. */
export function opacitaLegami(quanti: number, larghezza: number, altezza: number): number {
  const pieni = 90 * Math.min(2.5, Math.max(.5, (larghezza * altezza) / (800 * 500)))
  return Math.max(.08, Math.min(1, Math.sqrt(pieni / Math.max(1, quanti))))
}
/** Due colori esadecimali mescolati; se uno non è esadecimale resta il primo. */
export function mescola(a: string, b: string, quanto: number) {
  const leggi = (x: string) => /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(x.trim())?.slice(1).map(h => parseInt(h, 16))
  const x = leggi(a), y = leggi(b)
  return x && y ? `#${x.map((v, i) => Math.round(v + (y[i] - v) * quanto).toString(16).padStart(2, '0')).join('')}` : a
}
/** Un colore per livello, sempre lo stesso: il primo della tavolozza (il rosso delle evidenze) resta ai nodi. I livelli oltre la fine
 *  della tavolozza riprendono i colori mescolati con l'inchiostro del tema, così due livelli non hanno mai lo stesso. */
export function coloriDeiLivelli(codici: string[], tavolozza: string[], inchiostro: string): Record<string, string> {
  return Object.fromEntries(codici.map((k, i) => {
    const colore = tavolozza[(i + 1) % tavolozza.length]
    return [k, i + 1 > tavolozza.length ? mescola(colore, inchiostro, .5) : colore]
  }))
}
/** Un colore esadecimale reso trasparente per Sigma, che somma i colori già moltiplicati per la loro opacità. */
export function velato(colore: string, opacita: number): string {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(colore.trim())
  if (!m || opacita >= 1) return colore
  const due = (x: number) => Math.round(x).toString(16).padStart(2, '0')
  return `#${m.slice(1).map(h => due(parseInt(h, 16) * opacita)).join('')}${due(255 * opacita)}`
}

export interface VoceEvidenza { id: number; label: string; valore: number }
export interface Evidenze {
  nodi: number; archi: number; densita: number; gradoMedio: number
  componenti: number; principale: number; quotaPrincipale: number; isolati: number
  centralizzazione: number                        // del grado, Freeman (1978): 1 = stella, 0 = tutti uguali
  transitivita: number | null                     // triangoli chiusi sulle triadi (Wasserman e Faust 1994); null se troppo costosa
  conInferenze: number                            // nodi con almeno una menzione inferita
  primi: Record<string, VoceEvidenza[]>          // i primi 3 per misura
  ponti: AnalisiPonti                             // ponti tra gruppi e porte verso il centro, senza i nodi centrali (REQ-ANA-36)
  legami: { a: VoceEvidenza; b: VoceEvidenza; peso: number }[]
  comunita: { numero: number; grandi: { comunita: number; nodi: number; guida: VoceEvidenza }[] }
  /** i legami da cui vengono le quattro spiegazioni, e le menzioni inferite dei nodi che nominano (REQ-CMP-10) */
  prove: Record<TemaSpiegato, Pick<Base, 'coppie' | 'incerto'>>
}
export type TemaSpiegato = 'coesione' | 'centro' | 'ponti' | 'gruppi'
export const MISURE_EVIDENZA = ['grado', 'forza', 'betweenness', 'closeness', 'eigenvector'] as const

/** Oltre questo lavoro (somma, sui legami, del grado minore dei due estremi) la transitività non si calcola nel browser. */
export const LAVORO_MASSIMO_TRIANGOLI = 5_000_000

/** Grado (sulla rete data) e transitività globale: 3 × triangoli / triadi connesse. */
export function gradiETransitivita(nodi: Nodo[], archi: Arco[]): { gradi: Map<number, number>; transitivita: number | null } {
  const vicini = new Map<number, Set<number>>(nodi.map(([id]) => [id, new Set()]))
  for (const [a, b] of archi) { if (a !== b) { vicini.get(a)?.add(b); vicini.get(b)?.add(a) } }
  const gradi = new Map([...vicini].map(([id, v]) => [id, v.size]))
  let lavoro = 0
  for (const [a, b] of archi) lavoro += Math.min(gradi.get(a) ?? 0, gradi.get(b) ?? 0)
  if (lavoro > LAVORO_MASSIMO_TRIANGOLI) return { gradi, transitivita: null }
  let triangoli = 0
  for (const [a, b] of archi) {
    if (a === b) continue
    const [piccolo, grande] = (gradi.get(a) ?? 0) <= (gradi.get(b) ?? 0) ? [vicini.get(a)!, vicini.get(b)!] : [vicini.get(b)!, vicini.get(a)!]
    for (const v of piccolo) if (grande.has(v)) triangoli++
  }
  triangoli /= 3                                    // ogni triangolo contato una volta per lato
  let triadi = 0
  for (const d of gradi.values()) triadi += (d * (d - 1)) / 2
  return { gradi, transitivita: triadi ? (3 * triangoli) / triadi : 0 }
}

/** Il riquadro «In evidenza»: numeri della rete visibile e i nodi che emergono per ciascuna misura. */
export function evidenze(rete: GraphData, quanti = 3, ponti: AnalisiPonti = analisiPonti(rete)): Evidenze {
  const n = rete.nodes.length
  const m = rete.edges.length
  const label = new Map(rete.nodes.map(([id, l]) => [id, l]))
  const misura = (id: number, k: string) => rete.measures[String(id)]?.[k] ?? 0
  const voce = (id: number, valore: number): VoceEvidenza => ({ id, label: label.get(id) ?? String(id), valore })
  const comps = componenti(rete.nodes, rete.edges)
  const primi: Record<string, VoceEvidenza[]> = {}
  for (const k of MISURE_EVIDENZA) {
    primi[k] = rete.nodes.map(([id]) => voce(id, misura(id, k)))
      .filter(v => v.valore > 0).sort((x, y) => y.valore - x.valore || x.label.localeCompare(y.label)).slice(0, quanti)
  }
  const legami = [...rete.edges].sort((x, y) => y[2] - x[2]).slice(0, quanti)
    .map(([a, b, w]) => ({ a: voce(a, 0), b: voce(b, 0), peso: w }))
  const perComunita = new Map<number, number[]>()
  for (const [id] of rete.nodes) {
    const c = misura(id, 'comunita')
    perComunita.set(c, [...(perComunita.get(c) ?? []), id])
  }
  const grandi = [...perComunita.entries()].sort((x, y) => y[1].length - x[1].length).slice(0, quanti)
    .map(([c, ids]) => {
      const guida = ids.reduce((best, id) => misura(id, 'forza') > misura(best, 'forza') ? id : best, ids[0])
      return { comunita: c, nodi: ids.length, guida: voce(guida, misura(guida, 'forza')) }
    })
  const conLegami = new Set(rete.edges.flatMap(([a, b]) => [a, b]))
  const { gradi, transitivita } = gradiETransitivita(rete.nodes, rete.edges)
  let gmax = 0
  for (const d of gradi.values()) gmax = Math.max(gmax, d)
  let scarto = 0
  for (const d of gradi.values()) scarto += gmax - d
  return {
    nodi: n, archi: m, densita: n > 1 ? (2 * m) / (n * (n - 1)) : 0, gradoMedio: n ? (2 * m) / n : 0,
    componenti: comps.length, principale: comps[0]?.size ?? 0, quotaPrincipale: n ? (comps[0]?.size ?? 0) / n : 0,
    isolati: rete.nodes.filter(([id]) => !conLegami.has(id)).length,
    centralizzazione: n > 2 ? scarto / ((n - 1) * (n - 2)) : 0, transitivita,
    conInferenze: rete.nodes.filter(n => n[4] > 0).length,
    primi, ponti, legami, comunita: { numero: perComunita.size, grandi }, prove: proveDi(rete, primi, ponti, comps, grandi),
  }
}

function proveDi(rete: GraphData, primi: Evidenze['primi'], ponti: AnalisiPonti, comps: Set<number>[], grandi: Evidenze['comunita']['grandi']): Evidenze['prove'] {
  const nominati = (...voci: ({ id: number } | undefined)[]) => [...new Set(voci.flatMap(v => (v ? [v.id] : [])))]
  const di = (ids: number[], tieni?: (altro: number, id: number) => boolean): Pick<Base, 'coppie' | 'incerto'> => {
    const viste = new Set<string>(), coppie: Coppia[] = []
    // a turno il primo legame di ognuno, poi il secondo: nessuno dei nodi nominati resta senza passi
    const elenchi = ids.map(id => legamiDi(rete, id, tieni && (x => tieni(x, id))))
    for (let i = 0; i < LEGAMI_PER_FRASE; i++) for (const e of elenchi) {
      const c = e[i], k = c && [...c].sort((x, y) => x - y).join('-')
      if (c && !viste.has(k) && coppie.length < LEGAMI_PER_FRASE) { viste.add(k); coppie.push(c) }
    }
    return { coppie, incerto: menzioniInferite(rete, ids) }
  }
  const comunita = (id: number) => rete.measures[String(id)]?.comunita ?? 0
  return {
    // con più parti separate, il legame più forte di ognuna delle maggiori
    coesione: { coppie: comps.length > 1 ? comps.slice(0, LEGAMI_PER_FRASE).flatMap(p => legamiForti(rete, a => p.has(a), 1)) : legamiForti(rete) },
    centro: di(nominati(primi.grado[0], primi.forza[0], primi.eigenvector[0])),
    ponti: di(nominati(primi.betweenness[0], ponti.ponti[0], ponti.porte[0])),
    gruppi: di(nominati(grandi[0]?.guida), (x, id) => comunita(x) === comunita(id)),
  }
}

// ------------------------------------------------------------------ spiegazioni in parole (REQ-ANA-14, REQ-CMP-02, REQ-CMP-10)
// Frasi fisse con i valori della rete inseriti: le soglie scelgono la formulazione, non c'è testo generato.
// Ogni termine tecnico porta con sé il valore e la definizione, che l'interfaccia mostra al passaggio o al tocco.
// Le soglie sono in SOGLIE e si leggono accanto alla frase (REQ-CMP-10): le sceglie il portale, non sono test statistici.
// Le misure sono di Wasserman e Faust (1994), Freeman (1978) e Newman (2006, modularità). Le frasi si fermano a ciò che i
// numeri dicono: che cosa voglia dire nella storia spetta allo studioso (Lundgard e Satyanarayan 2022). Per dire se una struttura è più marcata del caso serve il modello nullo (manage.py verifica_rete).

/** Un termine con il suo valore e una definizione breve, mostrati insieme. */
export interface Termine { t: string; valore: string; spiega: string }
export type Pezzo = string | Termine
export interface Spiegazione extends Base { tema: string; pezzi: Pezzo[] }
export interface Contesto { unita?: string; modularita?: number; persone?: boolean }

const n0 = formatoNumeri({ maximumFractionDigits: 0 })
const n1 = formatoNumeri({ maximumFractionDigits: 1 })
const n2 = formatoNumeri({ minimumFractionDigits: 2, maximumFractionDigits: 2 })
const pc = percento
const DOVE: Record<string, string> = { sentence: tr('nella stessa frase'), paragraph: tr('nello stesso paragrafo'), document: tr('nello stesso documento') }

/** Definizioni brevi delle misure, usate anche come suggerimenti nelle tabelle. */
export const DEFINIZIONI: Record<string, string> = {
  densita: tr('quota dei legami possibili che ci sono davvero: 1 vuol dire tutti legati a tutti, 0 nessun legame'),
  gradoMedio: tr('con quanti altri nodi è legato, in media, ciascun nodo'),
  centralizzazione: tr('quanto i legami si concentrano su pochi nodi (Freeman 1978): 1 è una stella attorno a un solo nodo, 0 tutti con lo stesso numero di legami'),
  transitivita: tr('quota delle terne collegate che si chiudono in triangolo: se A è legato a B e a C, quanto spesso anche B e C sono legati'),
  componenti: tr('gruppi di nodi collegati tra loro, anche indirettamente, ma senza alcun legame con il resto'),
  inferite: tr('nodi con almeno una menzione che non è nel testo ma è dedotta, dalla fonte o dal portale'),
  grado: tr('numero di nodi diversi con cui il nodo è legato'),
  forza: tr('somma dei pesi dei legami: conta anche quante volte i nodi compaiono insieme'),
  betweenness: tr('quota dei percorsi più brevi tra due altri nodi che passano da questo: misura l\'intermediazione'),
  ponte: tr('coppie di nodi di gruppi diversi, non legati tra loro, che il nodo mette in contatto: ognuna vale 1 se c\'è solo lui, meno se ci sono altri tramiti (Gould e Fernandez 1989)'),
  porta: tr('nodi a due passi dal centro che ci arrivano passando da qui: ognuno vale 1 se è l\'unico tramite, meno se ce ne sono altri'),
  centrali: tr('nodi con molti più legami degli altri, nel loro gruppo o nell\'intera rete (z del grado almeno 2,5: Guimerà e Amaral 2005)'),
  closeness: tr('quanto il nodo è vicino, in media, a tutti gli altri della sua componente'),
  eigenvector: tr('centralità di chi è legato a nodi a loro volta centrali: una misura di prestigio (Bonacich 1987)'),
  modularita: tr('quanto la rete si divide in comunità con molti legami dentro e pochi fuori (Newman 2006): sopra 0,3 la divisione è netta'),
  comunita: tr('gruppi di nodi più legati tra loro che con il resto, trovati con il metodo di Louvain'),
}

/** I valori da cui una parola vale, dal più alto; sotto l'ultimo vale la parola più bassa. */
export const SOGLIE = {
  densita: [0.3, 0.1, 0.03], centralizzazione: [0.5, 0.2], modularita: [0.4, 0.3], transitivita: [0.5, 0.2],
} as const
/** Quota di nodi con menzioni inferite oltre la quale «Gruppi e cerchie» lo dice in testo. */
export const QUOTA_INFERITE = 0.5
/** La parola che tocca a un valore, e la scala intera da cui viene: «densità 0,05: «rada» da 0,03, «abbastanza densa» da 0,10». */
function scala(misura: string, valore: number, soglie: readonly number[], parole: string[]): { parola: string; soglia: string } {
  const i = soglie.findIndex(s => valore >= s), k = i < 0 ? soglie.length : i
  const vicine = [
    k < soglie.length ? tr('«{0}» da {1}', { 0: parole[k], 1: n2(soglie[k]) }) : tr('«{0}» sotto {1}', { 0: parole[k], 1: n2(soglie[k - 1]) }),
    k > 0 && k < soglie.length ? tr('«{0}» da {1}', { 0: parole[k - 1], 1: n2(soglie[k - 1]) }) : '',
  ].filter(Boolean).join(', ')
  return { parola: parole[k], soglia: tr('{0} {1}: {2}', { 0: misura, 1: n2(valore), 2: vicine }) }
}
const scalaModularita = (m: number) => scala(tr('modularità'), m, SOGLIE.modularita, [tr('ben separate'), tr('riconoscibili'), tr('poco separate')])
/** Quanto sono separate le comunità, con la soglia. */
export const sogliaModularita = (m: number) => scalaModularita(m).soglia

function coesione(e: Evidenze, c: Contesto): Spiegazione {
  const dens: Termine = { t: '', valore: tr('densità {0}', { 0: n2(e.densita) }), spiega: DEFINIZIONI.densita }
  const fitta = e.densita >= SOGLIE.densita[0]
  const s = scala(tr('densità'), e.densita, SOGLIE.densita, [tr('molto densa'), tr('abbastanza densa'), tr('rada'), tr('molto rada')])
  dens.t = s.parola
  const gm: Termine = { t: tr('{0} altri', { 0: n1(e.gradoMedio) }), valore: tr('grado medio {0}', { 0: n1(e.gradoMedio) }), spiega: DEFINIZIONI.gradoMedio }
  const pezzi: Pezzo[] = [`${tr('La rete è')} `, dens, `${tr(': ogni nodo è legato in media a')} `, gm, '. ']
  const comp: Termine = { t: '', valore: tr('{0} componenti', { 0: e.componenti }), spiega: DEFINIZIONI.componenti }
  if (e.componenti === 1) {
    comp.t = tr('tutta collegata')
    pezzi.push(`${tr('È')} `, comp, `${tr(': da ogni nodo si arriva a ogni altro.')} `)
  } else {
    comp.t = tr('{0} parti separate', { 0: e.componenti })
    pezzi.push(`${tr('È divisa in')} `, comp, `${tr('; la maggiore raccoglie il {0} dei nodi.', { 0: pc(e.quotaPrincipale) })} `)
  }
  const dove = DOVE[c.unita ?? ''] ?? tr('nella stessa unità')
  if (fitta) pezzi.push(tr('Vuol dire che molti compaiono {dove} con molti altri.', { dove }))
  else if (e.componenti > 1 && e.quotaPrincipale < 0.5) pezzi.push(tr('Vuol dire che le parti non compaiono mai {dove}: conviene guardarle una per una.', { dove }))
  else if (e.componenti > 1) pezzi.push(tr('Le parti staccate sono figure che le fonti non mettono mai {dove} con il gruppo principale.', { dove }))
  else pezzi.push(tr('Ognuno compare {dove} con pochi altri.', { dove }))
  return { tema: tr('Coesione'), pezzi, soglia: s.soglia, ...e.prove.coesione }
}

function centro(e: Evidenze): Spiegazione {
  const cz: Termine = { t: '', valore: tr('centralizzazione {0}', { 0: n2(e.centralizzazione) }), spiega: DEFINIZIONI.centralizzazione }
  const s = scala(tr('centralizzazione'), e.centralizzazione, SOGLIE.centralizzazione, [tr('accentrata'), tr('raccolta attorno ad alcuni centri'), tr('diffusa, senza un centro netto')])
  cz.t = s.parola
  const pezzi: Pezzo[] = [`${tr('La rete è')} `, cz, '. ']
  const g = e.primi.grado[0], f = e.primi.forza[0], ei = e.primi.eigenvector[0]
  if (g) {
    pezzi.push(`${tr('Il nodo con più legami è {0}:', { 0: g.label })} `,
      { t: tr('{0} legami', { 0: n0(g.valore) }), valore: tr('grado {0}', { 0: n0(g.valore) }), spiega: DEFINIZIONI.grado },
      e.nodi > 1 ? `${tr(', il {0} degli altri nodi.', { 0: pc(g.valore / (e.nodi - 1)) })} ` : '. ')
  }
  if (f && f.id !== g?.id) {
    pezzi.push(tr('Per intensità dei legami, cioè per quante volte compare insieme agli altri, emerge invece {0} (', { 0: f.label }),
      { t: tr('forza'), valore: tr('forza {0}', { 0: n1(f.valore) }), spiega: DEFINIZIONI.forza }, '). ')
  }
  if (ei && ei.id !== g?.id) {
    pezzi.push(`${tr('{0} ha meno legami ma con nodi a loro volta centrali: è il primo per', { 0: ei.label })} `,
      { t: tr('eigenvector'), valore: tr('eigenvector {0}', { 0: n2(ei.valore) }), spiega: DEFINIZIONI.eigenvector }, '. ')
  } else if (ei) {
    pezzi.push(`${tr('Lo stesso nodo è anche il primo per')} `, { t: tr('eigenvector'), valore: tr('eigenvector {0}', { 0: n2(ei.valore) }), spiega: DEFINIZIONI.eigenvector },
      `${tr(', cioè legato a nodi a loro volta centrali.')} `)
  }
  if (e.centralizzazione >= SOGLIE.centralizzazione[0]) pezzi.push(tr('I legami si concentrano su pochi nodi.'))
  else if (e.centralizzazione < SOGLIE.centralizzazione[1]) pezzi.push(tr('Nessun nodo raccoglie molti più legami degli altri.'))
  return { tema: tr('Chi sta al centro'), pezzi, soglia: s.soglia, ...e.prove.centro }
}

function ponti(e: Evidenze): Spiegazione {
  const b = e.primi.betweenness[0]
  if (!b) return { tema: tr('Chi fa da ponte'), pezzi: [tr('Nessun nodo fa da intermediario: ogni gruppo è chiuso in sé, o tutti sono legati direttamente.')] }
  const pezzi: Pezzo[] = [`${tr('L\'intermediario principale è {0}: da lì passa il', { 0: b.label })} `,
    { t: tr('{0} dei percorsi più brevi', { 0: pc(b.valore) }), valore: tr('betweenness {0}', { 0: n2(b.valore) }), spiega: DEFINIZIONI.betweenness }, ` ${tr('tra gli altri nodi.')} `]
  const g = e.primi.grado[0]
  if (g && g.id === b.id) pezzi.push(`${tr('È lo stesso nodo con più legami: centro e intermediazione coincidono.')} `)
  const p = e.ponti.ponti[0], porta = e.ponti.porte[0]
  if (p) {
    const vicino = centriVicini(e.ponti, p)
    pezzi.push(`${tr('Tolti i')} `, { t: tr('nodi centrali'), valore: elenca(e.ponti.centri.map(x => x.label), 4), spiega: DEFINIZIONI.centrali },
      `${tr(', il primo ponte tra gruppi è {0}: con {1} legami', { 0: p.label, 1: n0(p.grado) })} `,
      { t: tr('mette in contatto {0} gruppi', { 0: n0(p.gruppi) }), valore: e.ponti.metodo === 'coppie' ? tr('ponte {0}', { 0: n1(p.valore) }) : tr('betweenness per legame {0}', { 0: n2(p.valore) }),
        spiega: e.ponti.metodo === 'coppie' ? DEFINIZIONI.ponte : tr('molta intermediazione per pochi legami (Everett e Valente 2016)') },
      vicino.length ? ` ${tr('e sta a un passo da {0}.', { 0: elenca(vicino) })} ` : '. ')
  }
  if (porta) {
    pezzi.push(porta.id === p?.id ? `${tr('È anche la prima')} ` : `${tr('{0} è la prima', { 0: porta.label })} `,
      { t: tr('porta verso il centro'), valore: tr('porta {0}', { 0: n1(porta.porta) }), spiega: DEFINIZIONI.porta },
      porta.soli ? `${tr(': {0}, in due passi, solo da lì.', { 0: porta.soli === 1 ? tr('un nodo ci arriva') : tr('{0} nodi ci arrivano', { 0: n0(porta.soli) }) })} ` : '. ')
  }
  if (p || porta) pezzi.push(tr('Che cosa voglia dire questa posizione lo dicono le fonti, non la rete.'))
  return { tema: tr('Chi fa da ponte'), pezzi, ...e.prove.ponti, soglia: !p ? undefined : e.ponti.oltreSoglia
    ? tr('«centrale» da z del grado {0} (Guimerà e Amaral 2005)', { 0: n1(Z_CENTRO) })
    : tr('«centrale» da z del grado {0} (Guimerà e Amaral 2005): qui nessuno la supera e vale il nodo con più legami', { 0: n1(Z_CENTRO) }) }
}

function gruppi(e: Evidenze, c: Contesto): Spiegazione {
  const pezzi: Pezzo[] = [], soglie: string[] = []
  const com: Termine = { t: tr('{0} comunità', { 0: e.comunita.numero }), valore: tr('{0} comunità', { 0: e.comunita.numero }), spiega: DEFINIZIONI.comunita }
  const g = e.comunita.grandi[0]
  if (e.comunita.numero === 1) pezzi.push(`${tr('Tutti i nodi stanno in una sola')} `, { ...com, t: tr('comunità') })
  else pezzi.push(`${tr('Si distinguono')} `, com)
  if (c.modularita !== undefined && e.comunita.numero > 1) {
    const m = c.modularita, s = scalaModularita(m)
    soglie.push(s.soglia)
    pezzi.push(', ', { t: s.parola, valore: tr('modularità {0}', { 0: n2(m) }), spiega: DEFINIZIONI.modularita })
  }
  pezzi.push(g && e.comunita.numero > 1 ? `${tr('; la maggiore, con {0} nodi, ruota attorno a {1}.', { 0: n0(g.nodi), 1: g.guida.label })} ` : '. ')
  if (e.transitivita !== null) {
    const tri: Termine = { t: '', valore: tr('transitività {0}', { 0: n2(e.transitivita) }), spiega: DEFINIZIONI.transitivita }
    const s = scala(tr('transitività'), e.transitivita, SOGLIE.transitivita, [tr('molti triangoli chiusi'), tr('una parte dei triangoli chiusi'), tr('pochi triangoli chiusi')])
    tri.t = s.parola
    soglie.push(s.soglia)
    pezzi.push(`${tr('Ci sono')} `, tri, e.transitivita >= SOGLIE.transitivita[0]
      ? `${tr(': chi è legato allo stesso nodo spesso è legato anche tra sé. Con la co-presenza è in parte atteso, perché chi compare nella stessa unità è legato a tutti gli altri.')} `
      : e.transitivita >= SOGLIE.transitivita[1] ? '. '
      : `${tr(': i legami non formano cerchie chiuse, ma catene che si possono seguire.')} `)
  }
  if (e.nodi && e.conInferenze / e.nodi >= QUOTA_INFERITE) {
    pezzi.push(`${tr('Attenzione:')} `, { t: tr('il {0} dei nodi', { 0: pc(e.conInferenze / e.nodi) }), valore: tr('{0} nodi con menzioni inferite', { 0: n0(e.conInferenze) }), spiega: DEFINIZIONI.inferite },
      ` ${tr('ha menzioni inferite, quindi la rete dipende dalle identificazioni fatte dalla fonte o dal portale.')}`)
  }
  return { tema: tr('Gruppi e cerchie'), pezzi, soglia: soglie.join('; ') || undefined, ...e.prove.gruppi }
}

/** Le spiegazioni della rete mostrata: coesione, centro, ponti, gruppi. Sempre le stesse frasi, con i valori dentro. */
export function spiegazioni(e: Evidenze, c: Contesto = {}): Spiegazione[] {
  if (e.nodi < 2) return [{ tema: tr('Coesione'), pezzi: [tr('Con un solo nodo non c\'è una rete da descrivere.')] }]
  return [coesione(e, c), centro(e), ponti(e), gruppi(e, c)]
}

/** La stessa spiegazione come testo semplice (esportazione, lettori di schermo, test). */
export const comeTesto = (s: Spiegazione) => s.pezzi.map(p => typeof p === 'string' ? p : p.t).join('').trim()
