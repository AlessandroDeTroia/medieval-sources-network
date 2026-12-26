// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Dove scrivere i nomi sul grafo (REQ-UI-66): nessun nome sopra un altro, e nemmeno sopra i nodi, tranne i pochi che si
// devono leggere sempre. I più importanti scelgono per primi; chi non trova posto compare avvicinandosi. Tutto è in pixel.

export interface NomeDaPorre {
  id: string; x: number; y: number
  /** raggio del nodo, con ciò che gli sta attorno */
  r: number
  /** misure del riquadro del nome, margini compresi */
  larghezza: number; altezza: number
  /** si deve leggere anche dove la rete è fitta: può coprire nodi, scegliendo il lato che ne copre meno */
  sempre?: boolean
}
export interface Cerchio { id: string; x: number; y: number; r: number; /** in secondo piano: un nome può coprirlo */ spento?: boolean; /** in risalto: nessun nome altrui deve coprirlo */ risalto?: boolean }
export interface Riquadro { x: number; y: number; larghezza: number; altezza: number }
export interface NomePosto extends Riquadro { id: string; lato: number }

/** Corpo dei nomi, in pixel: piccolo con la rete intera in vista, cresce avvicinandosi fino a un massimo. `corpo` è quello
 *  del testo della pagina: chi lo ingrandisce ha nomi più grandi anche qui. In un riquadro stretto, come sul telefono, il
 *  massimo è più basso: nomi troppo larghi si toglierebbero il posto a vicenda. */
export function corpoNomi(ratio: number, corpo = 16, larghezza = 800): number {
  const passi = Math.log2(1 / Math.max(ratio, 1e-6))
  return Math.round(Math.max(11.5, Math.min(larghezza < 500 ? 14 : 17, 12.5 + 1.5 * passi)) * (corpo / 16) * 2) / 2
}

/** I lati del nodo, dal preferito: destra, sinistra, sotto, sopra, gli angoli, poi sotto e sopra ma scostati di lato. */
const LATI: [number, number][] = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1], [.5, 1], [-.5, 1], [.5, -1], [-.5, -1]]
/** Distanza tra nodo e nome; la seconda solo per i nomi da leggere sempre. */
const DISTANZE = [2, 12]
/** Quanto del raggio di un nodo un nome può sfiorare senza che si confondano. */
const SFIORA = .25
/** Spazio lasciato attorno ai nodi in risalto o con un nome da leggere sempre: un nome altrui lì accanto sembrerebbe il loro. */
const LARGO = 6
/** Scrivere accanto a uno di quei nodi costa più che coprirne molti altri: è l'ultima scelta. Coprirli non si può. */
const ACCANTO = 1000
/** Coprire un nodo più grande del proprio costa di più. */
const PESO_GRANDI = 8
const CELLA = 48

function accanto(n: NomeDaPorre, lato: number): Riquadro {
  const [dx, dy] = LATI[lato % LATI.length], d = DISTANZE[Math.floor(lato / LATI.length)]
  const { larghezza, altezza } = n
  if (dx % 1) return { x: n.x + (dx * .6 - .5) * larghezza, y: n.y + (dy > 0 ? n.r + d : -n.r - d - altezza), larghezza, altezza }
  // negli angoli il nome parte dalla diagonale del nodo
  const s = (n.r + d) * (dx && dy ? Math.SQRT1_2 : 1)
  return { x: n.x + dx * s - (dx > 0 ? 0 : dx < 0 ? larghezza : larghezza / 2), y: n.y + dy * s - (dy > 0 ? 0 : dy < 0 ? altezza : altezza / 2), larghezza, altezza }
}
const siToccano = (a: Riquadro, b: Riquadro) =>
  a.x < b.x + b.larghezza && b.x < a.x + a.larghezza && a.y < b.y + b.altezza && b.y < a.y + a.altezza
/** Di quanto il cerchio entra nel riquadro: zero se non lo tocca. */
function invade(q: Riquadro, c: Cerchio, r: number): number {
  const dx = c.x - Math.max(q.x, Math.min(c.x, q.x + q.larghezza)), dy = c.y - Math.max(q.y, Math.min(c.y, q.y + q.altezza))
  return Math.max(0, r - Math.hypot(dx, dy))
}

/** Un piano diviso in celle: si confronta solo ciò che è vicino, anche con migliaia di nodi. */
class Celle<T> {
  private celle = new Map<string, T[]>()
  private *chiavi(q: Riquadro) {
    for (let i = Math.floor(q.x / CELLA); i <= Math.floor((q.x + q.larghezza) / CELLA); i++)
      for (let j = Math.floor(q.y / CELLA); j <= Math.floor((q.y + q.altezza) / CELLA); j++) yield `${i},${j}`
  }
  metti(q: Riquadro, cosa: T) {
    for (const k of this.chiavi(q)) { const c = this.celle.get(k); if (c) c.push(cosa); else this.celle.set(k, [cosa]) }
  }
  vicini(q: Riquadro): Set<T> {
    const out = new Set<T>()
    for (const k of this.chiavi(q)) for (const c of this.celle.get(k) ?? []) out.add(c)
    return out
  }
}

/** Il posto di ogni nome che ci sta. `nomi` è in ordine d'importanza; `occupati` sono i comandi sopra il disegno; `prima`
 *  ricorda il lato di ciascuno, così i nomi non saltano da una parte all'altra mentre la rete si muove. Se quelli senza nodi
 *  sotto sono meno di `almeno`, i più importanti tra i rimasti possono coprire in parte qualche nodo più piccolo del loro. */
export function disponiNomi(nomi: NomeDaPorre[], nodi: Cerchio[], tela: { larghezza: number; altezza: number },
                            { occupati = [], prima, almeno = 0 }: { occupati?: Riquadro[]; prima?: Map<string, number>; almeno?: number } = {}): NomePosto[] {
  const cerchi = new Celle<Cerchio>(), posti = new Celle<Riquadro>(), out: NomePosto[] = []
  const importanti = new Set([...nomi.filter(n => n.sempre).map(n => n.id), ...nodi.filter(c => c.risalto).map(c => c.id)])
  const intorno = (c: Cerchio) => c.r + (importanti.has(c.id) ? LARGO : 0)
  for (const c of nodi) {
    const r = intorno(c)
    if (c.spento || c.x + r < 0 || c.y + r < 0 || c.x - r > tela.larghezza || c.y - r > tela.altezza) continue
    cerchi.metti({ x: c.x - r, y: c.y - r, larghezza: 2 * r, altezza: 2 * r }, c)
  }
  for (const q of occupati) posti.metti(q, q)
  /** Il lato migliore per un nome che può costare al massimo `tetto`, se c'è. */
  const poni = (n: NomeDaPorre, tetto: number): boolean => {
    const lati = Array.from({ length: n.sempre ? 2 * LATI.length : LATI.length }, (_, i) => i)
    const diPrima = prima?.get(n.id)
    if (diPrima !== undefined && diPrima < lati.length) lati.unshift(diPrima)
    let scelto: NomePosto | null = null, minimo = Infinity
    for (const lato of lati) {
      const q = accanto(n, lato)
      if (q.x < 0 || q.y < 0 || q.x + q.larghezza > tela.larghezza || q.y + q.altezza > tela.altezza) continue
      if ([...posti.vicini(q)].some(p => siToccano(p, q))) continue
      let costo = 0
      for (const c of cerchi.vicini(q)) {
        if (c.id === n.id) continue
        const importante = importanti.has(c.id)
        if (importante && invade(q, c, c.r) > SFIORA * c.r) { costo = Infinity; break }
        const quanto = invade(q, c, intorno(c))
        if (quanto > (importante ? 0 : SFIORA * c.r)) costo += importante ? ACCANTO : quanto * (!n.sempre && c.r >= n.r ? PESO_GRANDI : 1)
      }
      // il lato di prima resta finché un altro non è nettamente migliore
      if (lato === diPrima) costo *= .6
      if (costo <= tetto && costo < minimo) { minimo = costo; scelto = { id: n.id, lato, ...q } }
      if (!costo) break
    }
    if (!scelto) return false
    out.push(scelto)
    posti.metti(scelto, scelto)
    return true
  }
  const senzaPosto: NomeDaPorre[] = []
  for (const n of nomi) {
    if (n.x < 0 || n.y < 0 || n.x > tela.larghezza || n.y > tela.altezza) continue
    if (!poni(n, n.sempre ? Infinity : 0) && !n.sempre) senzaPosto.push(n)
  }
  for (const n of senzaPosto) {
    if (out.length >= almeno) break
    poni(n, 3 * n.r)
  }
  return out
}
