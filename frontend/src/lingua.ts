// Lingue del portale (REQ-UI-57, REQ-NF-22, docs/lingue.md). La lingua sta nell'indirizzo: /en/esplora, /de/esplora,
// /fr/esplora; senza prefisso è italiano. Cambiare lingua ricarica la pagina, quindi per tutta la vita della pagina la
// lingua è una sola e i testi si possono tradurre anche nelle costanti dei moduli: main.ts carica il vocabolario prima
// di ogni altro modulo.
//
//   tr('Nessun legame')                       testo fisso: la chiave è il testo italiano
//   tr('{n} persone', { n })                  con valori; l'ordine nella traduzione può cambiare
//
// Una chiave senza traduzione resta in italiano. Un test controlla che i vocabolari in src/lingue siano completi.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
export type Lingua = 'it' | 'en' | 'de' | 'fr'
export type Vocabolario = Record<string, string>

/** `invito`: la frase, nella lingua stessa, con cui si propone la traduzione a chi ha il browser in quella lingua. */
export const LINGUE: { id: Lingua; nome: string; locale: string; invito: string }[] = [
  { id: 'it', nome: 'Italiano', locale: 'it-IT', invito: 'Questa pagina è disponibile anche in italiano.' },
  { id: 'en', nome: 'English', locale: 'en-GB', invito: 'This page is also available in English.' },
  { id: 'de', nome: 'Deutsch', locale: 'de-DE', invito: 'Diese Seite ist auch auf Deutsch verfügbar.' },
  { id: 'fr', nome: 'Français', locale: 'fr-FR', invito: 'Cette page est aussi disponible en français.' },
]
const STATIC = import.meta.env.VITE_STATIC === '1'
const CHIAVE = 'msn-lingua'
/** Le pagine tradotte, con i nomi che hanno nel router; le altre restano in italiano. */
export const TRADOTTE = ['progetto', 'esplora', 'schede', 'scheda', 'fonti', 'lettore', 'qualita', 'come-citare', 'note-legali', 'privacy', 'suggerimenti', 'accedi']
/** Tradotta è solo la cornice: nomi e passi sono gli stessi in ogni lingua, e per i motori vale l'indirizzo italiano. */
export const SOLO_CANONICO_ITALIANO = ['scheda', 'lettore']

const nota = (v: unknown): v is Lingua => LINGUE.some(l => l.id === v)
/** La lingua di un indirizzo: il primo pezzo del percorso, se è una lingua diversa dall'italiano. */
export function linguaDa(percorso: string): Lingua {
  const p = percorso.split('/')[1]
  return nota(p) ? p : 'it'
}
/** Lo stesso indirizzo in un'altra lingua. */
export function conLingua(percorso: string, lingua: Lingua): string {
  const senza = linguaDa(percorso) === 'it' ? percorso : percorso.slice(3) || '/'
  return lingua === 'it' ? senza : `/${lingua}${senza}`
}

/** La lingua di questa pagina. La versione dimostrativa non ha indirizzi propri: resta in italiano. */
export const LINGUA: Lingua = STATIC ? 'it' : linguaDa(window.location.pathname)
export const LOCALE = LINGUE.find(l => l.id === LINGUA)!.locale
/** Il prefisso di tutti gli indirizzi dell'interfaccia: '/' oppure '/en/'. */
export const BASE = LINGUA === 'it' ? '/' : `/${LINGUA}/`

let parole: Vocabolario = {}
let francese = false
/** Usa un vocabolario: caricaLingua all'avvio, i test per provarne uno. */
export function usaVocabolario(v: Vocabolario, lingua: Lingua = LINGUA) {
  parole = v
  francese = lingua === 'fr'
}
const VOCABOLARI: Record<Exclude<Lingua, 'it'>, () => Promise<{ default: Vocabolario }>> = {
  en: () => import('./lingue/en.json'), de: () => import('./lingue/de.json'), fr: () => import('./lingue/fr.json'),
}
export async function caricaLingua() {
  document.documentElement.lang = LINGUA
  // se il vocabolario non arriva la pagina si apre lo stesso, in italiano
  if (LINGUA !== 'it') try { usaVocabolario((await VOCABOLARI[LINGUA]()).default) } catch { document.documentElement.lang = 'it' }
}

type Valore = string | number | null | undefined
/** In francese «de» e «que» si elidono davanti a un valore che comincia per vocale: «autour d’Alexandre». */
const ELISIONE = /(^|[\s(«])(d|qu)e \{(\w+)\}/gi
export function tr(testo: string, valori?: Record<string, Valore>): string {
  const t = parole[testo] ?? testo
  if (!valori) return t
  const pronto = francese
    ? t.replace(ELISIONE, (tutto, prima: string, c: string, k: string) => /^[aeiouàâéèêëîïôûy]/i.test(String(valori[k] ?? '')) ? `${prima}${c}’{${k}}` : tutto)
    : t
  return pronto.replace(/\{(\w+)\}/g, (tutto, k: string) => (k in valori ? String(valori[k] ?? '') : tutto))
}

/** Numeri nella lingua della pagina. Il formato si prepara una volta sola: toLocaleString lo rifà a ogni numero, e in Esplora
 *  un clic ne scrive centinaia (REQ-ANA-22). */
export function formatoNumeri(opzioni?: Intl.NumberFormatOptions): (x: number) => string {
  const f = new Intl.NumberFormat(LOCALE, opzioni)
  return x => f.format(x)
}
/** Una quota da 0 a 1 in percentuale: «67%», in tedesco e in francese «67 %». */
export const percento = formatoNumeri({ style: 'percent', maximumFractionDigits: 0 })
/** Una misura con decimali fissi. In italiano resta il punto, come nelle esportazioni e nelle altre tabelle del portale. */
export const decimali = (x: number, quanti: number) => LINGUA === 'it' ? x.toFixed(quanti)
  : x.toLocaleString(LOCALE, { minimumFractionDigits: quanti, maximumFractionDigits: quanti })

// ------------------------------------------------------------------ la scelta di chi legge
/** La lingua scelta dal menu, ricordata nel browser; null se non si è mai scelto. */
export function ricordata(): Lingua | null {
  try { const v = localStorage.getItem(CHIAVE); return nota(v) ? v : null } catch { return null }
}
export function ricorda(lingua: Lingua) {
  try { localStorage.setItem(CHIAVE, lingua) } catch { /* vale per questa visita */ }
}
/** La lingua da proporre: quella ricordata o, alla prima visita, la prima del browser che il portale conosce.
 *  Si propone e non si cambia da sé, così un indirizzo condiviso apre sempre la lingua che dice. */
export function daProporre(preferite: readonly string[] = navigator.languages ?? []): Lingua | null {
  if (STATIC) return null
  const l = ricordata() ?? preferite.map(x => x.slice(0, 2).toLowerCase()).find(nota) ?? null
  return l === LINGUA ? null : l
}
/** Chi ha già scelto una lingua e apre l'indirizzo nudo del portale la ritrova. */
export function versoLaRicordata(l: Pick<Location, 'pathname' | 'search' | 'hash'> = window.location): string | null {
  const r = ricordata()
  return !STATIC && l.pathname === '/' && !l.search && !l.hash && r && r !== 'it' ? conLingua('/', r) : null
}
/** Cambia lingua restando sulla stessa pagina, con gli stessi filtri. */
export function cambiaLingua(lingua: Lingua, l: Location = window.location) {
  ricorda(lingua)
  l.assign(conLingua(l.pathname, lingua) + l.search + l.hash)
}
