// Elenco di «Fonti e corpus» (REQ-UI-27): filtri, stato della revisione, gruppi e ordine dei volumi.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { LOCALE, tr } from './lingua'
import type { FonteInElenco, GruppoFonti } from './api'
import { CERTEZZA } from './etichette'

export type StatoRevisione = 'non importata' | 'da rivedere' | 'rivista' | 'senza anomalie'
export type FiltroStato = '' | StatoRevisione | 'disattivate'

/** Lo stato della revisione della versione in uso, in una parola. */
export function statoRevisione(f: FonteInElenco): StatoRevisione {
  if (!f.in_uso) return 'non importata'
  if ((f.revisione?.da_rivedere ?? 0) > 0) return 'da rivedere'
  return (f.revisione?.totale ?? 0) > 0 ? 'rivista' : 'senza anomalie'
}

/** Quota di anomalie riviste (0–1); senza anomalie è 1. */
export const quotaRivista = (r: { totale: number; riviste: number }) => (r.totale ? r.riviste / r.totale : 1)

/** Una licenza Creative Commons in forma breve («CC BY-NC-SA 4.0») con il suo indirizzo; le altre come sono scritte. */
export function licenza(testo: string): { nome: string; url: string } {
  const url = /^https?:\/\//.test(testo) ? testo : ''
  const cc = /creativecommons\.org\/licenses\/([a-z-]+)\/(\d\.\d)/i.exec(testo)
  if (cc) return { nome: `CC ${cc[1].toUpperCase()} ${cc[2]}`, url }
  if (/creativecommons\.org\/publicdomain\/zero/i.test(testo)) return { nome: 'CC0 1.0', url }
  if (/creativecommons\.org\/publicdomain\//i.test(testo)) return { nome: tr('pubblico dominio'), url }
  return { nome: testo, url }
}

const testoDi = (f: FonteInElenco) => `${f.nome} ${f.titolo_portale} ${f.portale} ${f.tipo} ${tr(f.tipo)} ${f.curatori}`.toLowerCase()

export function filtraFonti(fonti: FonteInElenco[], testo: string, stato: FiltroStato, gruppi: GruppoFonti[] = []): FonteInElenco[] {
  const t = testo.trim().toLowerCase()
  const nomeGruppo = new Map(gruppi.map(g => [g.id, g.nome.toLowerCase()]))
  return fonti.filter(f => (!t || testoDi(f).includes(t) || (f.gruppo !== null && (nomeGruppo.get(f.gruppo) ?? '').includes(t)))
    && (stato === '' || (stato === 'disattivate' ? !f.attiva : statoRevisione(f) === stato)))
}

export function contaStati(fonti: FonteInElenco[]): Record<FiltroStato, number> {
  const c: Record<FiltroStato, number> = { '': fonti.length, 'da rivedere': 0, rivista: 0, 'senza anomalie': 0, 'non importata': 0, disattivate: 0 }
  for (const f of fonti) { c[statoRevisione(f)] += 1; if (!f.attiva) c.disattivate += 1 }
  return c
}

const ROMANI: Record<string, number> = { I: 1, V: 5, X: 10, L: 50, C: 100 }
function daRomano(s: string): number | null {
  if (!/^[IVXLC]+$/.test(s)) return null
  let n = 0
  for (let i = 0; i < s.length; i++) {
    const v = ROMANI[s[i]], dopo = ROMANI[s[i + 1]] ?? 0
    n += v < dopo ? -v : v
  }
  return n
}

/** Il numero del volume nel titolo, romano o arabo: l'ultimo che compare, fuori dalle parentesi
 *  («I Registri della cancelleria angioina, IV (1266-1270)» → 4). Gli anni e le iniziali puntate non contano. */
export function numeroVolume(titolo: string): number | null {
  let n: number | null = null
  const parole = titolo.replace(/\([^)]*\)/g, ' ').split(/[\s,;:]+/)
  for (const [i, parola] of parole.entries()) {
    if (parola.endsWith('.') || /^[CL]$/.test(parola)) continue          // «C. Minieri Riccio»: un'iniziale
    if (i === 0 && parola === 'I') continue                               // «I Registri…»: l'articolo
    const r = daRomano(parola)
    if (r !== null) n = r
    else if (/^\d{1,3}$/.test(parola)) n = Number(parola)
  }
  return n
}

/** Ordina per numero di volume, poi per nome: è l'ordine proposto quando si crea un gruppo. */
export function ordinaVolumi<T extends { nome: string }>(fonti: T[]): T[] {
  return [...fonti].sort((a, b) => {
    const x = numeroVolume(a.nome), y = numeroVolume(b.nome)
    if (x !== null && y !== null && x !== y) return x - y
    if ((x === null) !== (y === null)) return x === null ? 1 : -1
    return a.nome.localeCompare(b.nome, 'it', { numeric: true })
  })
}

/** Le fonti di un gruppo nell'ordine dato dall'amministratore. */
export const ordineNelGruppo = (fonti: FonteInElenco[]) =>
  [...fonti].sort((a, b) => (a.ordine ?? 1e9) - (b.ordine ?? 1e9) || a.nome.localeCompare(b.nome, 'it', { numeric: true }))

/** Somma della revisione di più fonti: per la testata del gruppo. */
export function riassunto(fonti: FonteInElenco[]) {
  const r = { fonti: fonti.length, totale: 0, riviste: 0, da_rivedere: 0, segnalate: 0, menzioni: 0 }
  for (const f of fonti) {
    r.menzioni += f.contenuto.menzioni
    if (!f.revisione) continue
    r.totale += f.revisione.totale; r.riviste += f.revisione.riviste; r.da_rivedere += f.revisione.da_rivedere
    r.segnalate += f.revisione.segnalate
  }
  return r
}

/** Anni di un intervallo di date ISO, per la riga delle informazioni: «1266–1270». */
export function anni([da, a]: [string | null, string | null]): string {
  const x = da?.slice(0, 4), y = a?.slice(0, 4)
  if (!x && !y) return ''
  return x === y || !y ? String(Number(x)) : !x ? `–${Number(y)}` : `${Number(x)}–${Number(y)}`
}

/** Da dove vengono le date della fonte (REQ-ARR-30), in parole brevi. */
export const ORIGINI_DATA: Record<string, string> = {
  manuale: tr('scritto a mano'), tei: tr('dall\'intestazione TEI'), catalogo: tr('dal catalogo del portale'),
  documenti: tr('dalle date dei documenti'), testo: tr('dalle date nel testo'),
}

/** «1258–1266 (dall'intestazione TEI)» e, se c'è, «redatta 1285»: periodo coperto e redazione con l'origine. */
export function datazione(f: Pick<FonteInElenco, 'copertura' | 'redazione' | 'datazione'>): { testo: string; nota: string } {
  const c = anni(f.copertura), r = anni(f.redazione)
  const oc = ORIGINI_DATA[f.datazione?.copertura ?? ''], or = ORIGINI_DATA[f.datazione?.redazione ?? '']
  const cert = f.datazione?.redazione_certezza
  const dettagli = [or !== oc && or, cert && tr('certezza {0}', { 0: CERTEZZA[cert] ?? cert })].filter(Boolean).join(', ')
  const parti = [c && (oc ? `${c} (${oc})` : c), r && `${tr('redatta {0}', { 0: r })}${dettagli && ` (${dettagli})`}`].filter(Boolean)
  return { testo: parti.join(', '), nota: f.datazione?.nota ?? '' }
}

/** Numero con le migliaia separate come si scrive nella lingua della pagina (non in quella del browser): «1.234». */
export const numero = (n: number) => n.toLocaleString(LOCALE, { useGrouping: true })
