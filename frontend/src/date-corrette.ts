// Leggere le date scritte a mano e spostare il tratto di testo di una data (REQ-UI-41).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.

const due = (n: number) => String(n).padStart(2, '0')
/** I giorni di un mese come li conta il server (gregoriano prolettico: serve solo a ordinare le date). */
const giorniDelMese = (anno: number, mese: number) => {
  const d = new Date(0)
  d.setUTCFullYear(anno, mese, 0)
  return d.getUTCDate()
}

/** «1258», «8/1258», «10/8/1258» o come le scrive il portale («1258», «1258-08», «1258-08-10»): l'intervallo che coprono. */
export function leggiData(s: string): { dal: string; al: string } | null {
  const t = s.trim()
  let anno: number, mese = 0, giorno = 0
  let m = /^(\d{3,4})(?:-(\d{1,2})(?:-(\d{1,2}))?)?$/.exec(t)
  if (m) [anno, mese, giorno] = [Number(m[1]), Number(m[2] ?? 0), Number(m[3] ?? 0)]
  else {
    m = /^(?:(\d{1,2})[/.])?(\d{1,2})[/.](\d{3,4})$/.exec(t)
    if (!m) return null
    ;[giorno, mese, anno] = [Number(m[1] ?? 0), Number(m[2]), Number(m[3])]
    if (!mese || (m[1] !== undefined && !giorno)) return null
  }
  if (!anno || mese > 12 || (t.includes('-') && (!mese || (t.split('-').length === 3 && !giorno)))) return null
  const a = String(anno).padStart(4, '0')
  if (!mese) return { dal: `${a}-01-01`, al: `${a}-12-31` }
  const ultimo = giorniDelMese(anno, mese)
  if (giorno > ultimo) return null
  return giorno ? { dal: `${a}-${due(mese)}-${due(giorno)}`, al: `${a}-${due(mese)}-${due(giorno)}` }
    : { dal: `${a}-${due(mese)}-01`, al: `${a}-${due(mese)}-${due(ultimo)}` }
}

/** Il confine di un tratto spostato di una parola; resta dov'è se da quella parte non ce ne sono. */
export function spostaConfine(testo: string, pos: number, quale: 'inizio' | 'fine', verso: -1 | 1): number {
  const confini = [...testo.matchAll(/\S+/g)].map(m => (quale === 'inizio' ? m.index : m.index + m[0].length))
  return (verso < 0 ? confini.filter(c => c < pos).pop() : confini.find(c => c > pos)) ?? pos
}

/** Una selezione senza spazi ai lati e con le parole intere; null se è vuota. */
export function allargaAParole(testo: string, inizio: number, fine: number): [number, number] | null {
  while (inizio < fine && /\s/.test(testo[inizio])) inizio++
  while (fine > inizio && /\s/.test(testo[fine - 1])) fine--
  if (inizio >= fine) return null
  const lettera = (c: string | undefined) => !!c && /[\p{L}\p{N}'’°-]/u.test(c)
  while (inizio > 0 && lettera(testo[inizio - 1]) && lettera(testo[inizio])) inizio--
  while (fine < testo.length && lettera(testo[fine]) && lettera(testo[fine - 1])) fine++
  return [inizio, fine]
}
