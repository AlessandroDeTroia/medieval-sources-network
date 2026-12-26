// Testata della pagina mentre si naviga nell'interfaccia (REQ-NF-13): titolo, descrizione, indirizzo canonico e
// Open Graph seguono la pagina aperta. Alla prima apertura la testata la scrive già il server (nginx + Django,
// backend/config/seo.py); qui la si tiene coerente quando si passa da una pagina all'altra senza ricaricare.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { STATIC } from './api'
import { LINGUA, LINGUE, conLingua, tr } from './lingua'

export const PORTALE = 'Medieval Sources Network'
export const DESCRIZIONE_PORTALE = tr('Reti sociali nelle fonti medievali del Mezzogiorno: persone, luoghi e gruppi citati nelle edizioni digitali, con il testo, le schede e le reti esplorabili.')
const DESCRIZIONE_MAX = 160

export interface Testata {
  titolo: string
  descrizione?: string
  /** percorso canonico (es. /schede/12); assente = la pagina non va indicizzata */
  canonico?: string | null
  /** la pagina ha un indirizzo in ogni lingua (REQ-NF-22); le altre esistono solo in italiano */
  tradotta?: boolean
}

export function accorcia(testo: string, limite = DESCRIZIONE_MAX): string {
  const t = testo.replace(/\s+/g, ' ').trim()
  if (t.length <= limite) return t
  return t.slice(0, limite - 1).replace(/\s+\S*$/, '').replace(/[ ,;:.]+$/, '') + '…'
}

/** Titolo completo nello stile di Textor e CESURA: il portale, poi la pagina («Medieval Sources Network · Esplora le
 *  reti»), come lo scrive il server (backend/config/seo.py). La pagina iniziale ha già il nome del portale. */
export function titoloCompleto(titolo: string): string {
  return titolo.includes(PORTALE) ? titolo : `${PORTALE} · ${titolo}`
}

function meta(attributo: 'name' | 'property', chiave: string, valore: string | null) {
  let el = document.head.querySelector<HTMLMetaElement>(`meta[${attributo}="${chiave}"]`)
  if (valore === null) { el?.remove(); return }
  if (!el) { el = document.createElement('meta'); el.setAttribute(attributo, chiave); document.head.appendChild(el) }
  el.setAttribute('content', valore)
}

function canonico(href: string | null) {
  let el = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')
  if (href === null) { el?.remove(); return }
  if (!el) { el = document.createElement('link'); el.rel = 'canonical'; document.head.appendChild(el) }
  el.href = href
}

/** Le versioni della pagina nelle altre lingue, come le scrive il server (backend/config/seo.py). */
function alternative(percorso: string | null) {
  document.head.querySelectorAll('link[rel="alternate"][hreflang]').forEach(e => e.remove())
  if (percorso === null) return
  for (const [lingua, p] of [...LINGUE.map(l => [l.id, conLingua(percorso, l.id)]), ['x-default', percorso]]) {
    const el = document.createElement('link')
    el.rel = 'alternate'; el.hreflang = lingua; el.href = new URL(p, indirizzoPubblico()).href
    document.head.appendChild(el)
  }
}

/** L'indirizzo pubblico del portale, che il server scrive nella testata quando i domini sono più d'uno (MSN_URL_PUBBLICO):
 *  il canonico è quello da qualunque dominio si entri. Altrimenti è il dominio della pagina. */
function indirizzoPubblico(): string {
  return document.head.querySelector<HTMLMetaElement>('meta[name="msn-indirizzo-pubblico"]')?.content || window.location.origin
}

export function impostaTesta(t: Testata) {
  const titolo = titoloCompleto(t.titolo)
  const descrizione = accorcia(t.descrizione ?? DESCRIZIONE_PORTALE)
  document.title = titolo
  meta('name', 'description', descrizione)
  meta('property', 'og:title', titolo)
  meta('property', 'og:description', descrizione)
  // la versione dimostrativa non ha indirizzi propri: niente canonico, e non si indicizza
  const indicizza = !STATIC && t.canonico != null
  const url = indicizza ? new URL(t.tradotta ? conLingua(t.canonico!, LINGUA) : t.canonico!, indirizzoPubblico()).href : null
  canonico(url)
  alternative(indicizza && t.tradotta ? t.canonico! : null)
  meta('property', 'og:url', url)
  meta('name', 'robots', indicizza ? null : 'noindex, follow')
}
