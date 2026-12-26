// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Finestra di anni in vista sulla linea del tempo di Esplora (REQ-ANA-31), senza disegno. La finestra dice che cosa si
// guarda, non che cosa si calcola: il periodo della rete resta una scelta a parte. Anni interi, estremi compresi.
export interface Finestra { da: number; a: number }

/** Sotto questi anni non si ingrandisce più: ogni anno ha già spazio per il suo nome. */
export const ANNI_MINIMI = 5

export const ampiezza = (f: Finestra) => f.a - f.da + 1
export const uguali = (x: Finestra, y: Finestra) => x.da === y.da && x.a === y.a

/** La finestra dentro i limiti, con la stessa ampiezza se ci sta. */
export function dentro(f: Finestra, limiti: Finestra): Finestra {
  const n = Math.min(Math.max(ampiezza(f), Math.min(ANNI_MINIMI, ampiezza(limiti))), ampiezza(limiti))
  const da = Math.max(limiti.da, Math.min(f.da, limiti.a - n + 1))
  return { da, a: da + n - 1 }
}

/** Ingrandisce (fattore < 1) o riduce (> 1) tenendo fermo sotto il puntatore l'anno del perno. */
export function ingrandisci(f: Finestra, limiti: Finestra, fattore: number, perno = (f.da + f.a) / 2): Finestra {
  const n = ampiezza(f)
  let m = Math.round(n * fattore)
  if (m === n) m += Math.sign(fattore - 1)              // un passo si vede sempre, anche su pochi anni
  m = Math.max(Math.min(ANNI_MINIMI, ampiezza(limiti)), Math.min(m, ampiezza(limiti)))
  const quota = (perno + 0.5 - f.da) / n
  const da = Math.round(perno + 0.5 - quota * m)
  return dentro({ da, a: da + m - 1 }, limiti)
}

export function sposta(f: Finestra, limiti: Finestra, anni: number): Finestra {
  return dentro({ da: f.da + anni, a: f.a + anni }, limiti)
}

/** La finestra che mostra il periodo scelto con un po' di contesto ai lati. */
export function intorno(periodo: Finestra, limiti: Finestra): Finestra {
  const margine = Math.max(2, Math.round(ampiezza(periodo) * 0.15))
  const da = Math.max(limiti.da, periodo.da - margine), a = Math.min(limiti.a, periodo.a + margine)
  return dentro(a < da ? limiti : { da, a }, limiti)
}

/** Un periodo scelto: un estremo vuoto (null) non mette limiti da quel lato; vuoti tutti e due, nessun periodo. */
export interface Periodo { dal: number | null; al: number | null }

/** Un anno scritto in una casella del periodo. Se scavalca l'altro estremo, l'altro lo segue: mai un periodo al contrario. */
export function conEstremo(p: Periodo, quale: 'dal' | 'al', anno: number | null): Periodo {
  const n = { ...p, [quale]: anno }
  if (n.dal === null || n.al === null || n.dal <= n.al) return n
  return { dal: anno, al: anno }
}

/** Il periodo tra due anni dell'arco dei dati: un estremo al bordo dell'arco non è un limite, e la sua casella resta vuota. */
export function aperto(f: Finestra, limiti: Finestra): Periodo {
  return { dal: f.da <= limiti.da ? null : f.da, al: f.a >= limiti.a ? null : f.a }
}

/** Ogni quanti anni scrivere una data perché le scritte non si tocchino. */
export function passoTacche(pixelPerAnno: number, spazio = 42): number {
  return [1, 2, 5, 10, 20, 50, 100, 200].find(p => p * pixelPerAnno >= spazio) ?? 500
}
