// Presenze d'ufficio (REQ-RET-13): perché una persona è riconosciuta tale, in parole, con i numeri che lo dicono.
// Le regole stanno nel server (backend/rfm/ufficio.py) e in docs/presenze-ufficio.md.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import type { PresenzaUfficio } from './api'
import { formatoNumeri, percento, tr } from './lingua'

const n = formatoNumeri({ maximumFractionDigits: 0 })
const RUOLI: Record<string, string> = { giudice: tr('giudice'), scrittore: tr('notaio o scrittore'), datario: tr('cancelliere o datario') }

function frequenza(x: PresenzaUfficio): string {
  return x.su ? tr('nominata in {0} documenti su {1} di «{2}» ({3})', { 0: n(x.documenti), 1: n(x.su), 2: x.edizione, 3: percento(x.quota) }) : ''
}
export function perche(x: PresenzaUfficio): string {
  if (x.segno === 'mano') return tr('tolta a mano')
  if (x.segno === 'frequenza') return frequenza(x)
  const dove = { 1: n(x.atti), 2: n(x.con_ruolo) }
  const ruolo = x.segno === 'ruolo' ? tr('{0} in {1} atti sui {2} in cui ha un ruolo noto', { 0: RUOLI[x.ruolo] ?? tr(x.ruolo), ...dove })
    : x.segno === 'autore' ? tr('emana {1} atti sui {2} in cui ha un ruolo noto', dove)
      : tr('ha il titolo di {0} in {1} documenti sui {2} che la nominano', { 0: tr(x.ruolo), ...dove })
  return [ruolo, frequenza(x)].filter(Boolean).join(', ')
}
