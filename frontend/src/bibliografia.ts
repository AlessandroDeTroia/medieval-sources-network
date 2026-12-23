// Bibliografia del portale (REQ-UI-40): gli studi usati nelle note di metodo e nel codice, ordinati per temi.
// I dati stanno in bibliografia.json; un test controlla che ogni DOI citato in docs/ vi compaia, con la nota che lo cita.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import dati from './bibliografia.json'

export interface TemaBibliografia { id: string; nome: string; descrizione: string }
export interface VoceBibliografia {
  id: string
  autori: string
  /** anno, intervallo di anni («1912-1931») o «s.d.» */
  anno: string
  titolo: string
  sede: string
  doi?: string
  url?: string
  tema: string
  /** la nota che lo cita dichiara che non è stato letto per intero */
  nonIntero?: boolean
  /** opera citata da uno studio della bibliografia e aggiunta su richiesta, che nessuno ha letto per il portale */
  soloCitata?: boolean
  /** file del repository che lo citano: le note di metodo o, se nessuna nota lo cita, il codice */
  note: string[]
}

export const TEMI: TemaBibliografia[] = dati.temi
export const VOCI: VoceBibliografia[] = dati.voci

const REPO = 'https://github.com/AlessandroDeTroia/medieval-sources-network/blob/main/'

export const indirizzo = (v: VoceBibliografia): string | null => (v.doi ? `https://doi.org/${v.doi}` : v.url ?? null)
export const indirizzoNota = (nota: string): string => REPO + nota
/** «docs/date-ereditate.md» → «date ereditate»; per il codice resta il nome del file. */
export const nomeNota = (nota: string): string => {
  const file = nota.split('/').pop() ?? nota
  return nota.startsWith('docs/') ? file.replace(/\.md$/, '').replace(/-/g, ' ') : file
}

/** Minuscole e senza segni diacritici: «Rose» trova «Rosé», «Dusseldorf» trova «Düsseldorf». */
const semplice = (t: string) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

/** Le voci che contengono tutte le parole cercate, in autori, anno, titolo, sede o DOI. */
export function cerca(voci: VoceBibliografia[], testo: string): VoceBibliografia[] {
  const parole = semplice(testo).split(/\s+/).filter(Boolean)
  if (!parole.length) return voci
  return voci.filter(v => {
    const t = semplice(`${v.autori} ${v.anno} ${v.titolo} ${v.sede} ${v.doi ?? ''}`)
    return parole.every(p => t.includes(p))
  })
}
