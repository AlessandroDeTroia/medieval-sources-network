// Citazione della vista di Esplora in testo, BibTeX, RIS e CSL-JSON (REQ-ESP-09, docs/esporta.md). Si calcola nel
// browser: funziona senza account e nella versione dimostrativa.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { LINGUA, LOCALE, tr } from './lingua'
import { AUTORI, CITAZIONE, CREDITI, DOI, RILASCIO, VERSIONE_CITATA } from './crediti'

export interface VistaCitata {
  /** titolo della domanda, per esempio «Chi sta al centro» */
  titolo: string
  /** ambito, periodo, filtri e modalità, come nelle etichette di Esplora */
  scelte: string
  /** le edizioni usate, ciascuna con portale e versione importata */
  fonti: string[]
  impronta: string
  indirizzo: string
  consultata: Date
}
export type FormatoCitazione = 'testo' | 'bibtex' | 'ris' | 'csl'
export const FORMATI: { id: FormatoCitazione; nome: string; estensione: string; tipo: string }[] = [
  { id: 'testo', nome: tr('Testo'), estensione: 'txt', tipo: 'text/plain' },
  { id: 'bibtex', nome: 'BibTeX', estensione: 'bib', tipo: 'application/x-bibtex' },
  { id: 'ris', nome: 'RIS', estensione: 'ris', tipo: 'application/x-research-info-systems' },
  { id: 'csl', nome: 'CSL-JSON', estensione: 'json', tipo: 'application/vnd.citationstyles.csl+json' },
]
/** Nel testo si nominano le prime fonti e si contano le altre; gli altri formati le elencano tutte nella nota. */
const FONTI_NEL_TESTO = 3

const PORTALE = tr('{0}, versione {1}', { 0: CREDITI.portale, 1: RILASCIO.versione })
const riga = (s: string) => s.replace(/\s+/g, ' ').trim()
const due = (n: number) => String(n).padStart(2, '0')
/** Il giorno di chi consulta, non quello UTC. */
const giorno = (d: Date) => [d.getFullYear(), d.getMonth() + 1, d.getDate()]
const chiave = (v: VistaCitata) => `detroia-msn-${v.impronta.slice(0, 12) || 'vista'}`
const titolo = (v: VistaCitata) => riga(`${v.titolo}: ${v.scelte}`)
const nota = (v: VistaCitata) => riga(tr('{0}Impronta della rete: {1}{2}', { 0: v.fonti.length ? `${tr('Fonti: {0}.', { 0: v.fonti.join('; ') })} ` : '', 1: v.impronta || tr('non disponibile'), 2: DOI && `. ${tr('DOI del portale, versione {0}: {1}', { 0: RILASCIO.versione, 1: DOI })}` }))

function inTesto(v: VistaCitata): string {
  const altre = v.fonti.length - FONTI_NEL_TESTO
  const fonti = v.fonti.slice(0, FONTI_NEL_TESTO).join('; ') + (altre > 0 ? ` ${tr('e')} ${altre === 1 ? tr('un\'altra fonte') : tr('altre {altre} fonti', { altre })}` : '')
  return riga(tr('{0}, {1} ({VERSIONE_CITATA}), rete «{3}», {4}, {5}impronta {6}, {7}, consultata il {8}.', { 0: CITAZIONE.autori, 1: CREDITI.portale, VERSIONE_CITATA, 3: v.titolo, 4: v.scelte, 5: fonti ? `${tr('fonti: {fonti},', { fonti })} ` : '', 6: v.impronta.slice(0, 16) || '–', 7: v.indirizzo, 8: v.consultata.toLocaleDateString(LOCALE, { dateStyle: 'long' }) }))
}

const LATEX: Record<string, string> = {
  '\\': '\\textbackslash{}', '{': '\\{', '}': '\\}', '~': '\\textasciitilde{}', '^': '\\textasciicircum{}',
  '&': '\\&', '%': '\\%', '$': '\\$', '#': '\\#', '_': '\\_',
}
const latex = (s: string) => s.replace(/[\\{}~^&%$#_]/g, c => LATEX[c])
/** `url` è letterale: niente comandi LaTeX, ma le graffe e la barra rovescia romperebbero la voce. */
const urlBibtex = (u: string) => u.replace(/[{}\\]/g, encodeURIComponent)

function inBibtex(v: VistaCitata): string {
  const [a, m, g] = giorno(v.consultata)
  const campi = [
    ['author', AUTORI.map(a => `${a.cognome}, ${a.nome}`).join(' and ')],
    ['title', `{${latex(titolo(v))}}`],             // graffe doppie: gli stili non cambiano le maiuscole
    ['howpublished', latex(PORTALE)],
    ['year', RILASCIO.data.slice(0, 4)],
    ['url', urlBibtex(v.indirizzo)],
    ['urldate', `${a}-${due(m)}-${due(g)}`],
    ['note', latex(nota(v))],
  ]
  return `@misc{${chiave(v)},\n${campi.map(([k, x]) => `  ${k} = {${x}}`).join(',\n')}\n}\n`
}

function inRis(v: VistaCitata): string {
  const [a, m, g] = giorno(v.consultata)
  return [
    ['TY', 'ELEC'], ['ID', chiave(v)], ...AUTORI.map(a => ['AU', `${a.cognome}, ${a.nome}`]), ['TI', titolo(v)], ['T2', PORTALE],
    ['PY', RILASCIO.data.slice(0, 4)], ['DA', RILASCIO.data.replace(/-/g, '/')],
    ['UR', v.indirizzo], ['Y2', `${a}/${due(m)}/${due(g)}`], ['LA', LINGUA], ['N1', nota(v)], ['ER', ''],
  ].map(([k, x]) => `${k}  - ${x}\r\n`).join('')
}

function inCsl(v: VistaCitata): string {
  return JSON.stringify([{
    id: chiave(v), type: 'webpage', title: titolo(v), 'container-title': CREDITI.portale, version: RILASCIO.versione,
    author: AUTORI.map(a => ({ family: a.cognome, given: a.nome })),
    issued: { 'date-parts': [RILASCIO.data.split('-').map(Number)] },
    accessed: { 'date-parts': [giorno(v.consultata)] },
    URL: v.indirizzo, language: LINGUA, note: nota(v),
  }], null, 2) + '\n'
}

const SCRITTORI: Record<FormatoCitazione, (v: VistaCitata) => string> = { testo: inTesto, bibtex: inBibtex, ris: inRis, csl: inCsl }
export const cita = (v: VistaCitata, formato: FormatoCitazione) => SCRITTORI[formato](v)
