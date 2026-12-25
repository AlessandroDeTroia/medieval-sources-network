// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Cambia la rete o cambia la documentazione (REQ-CMP-13) e dipendenza da un solo fondo (REQ-QUA-10): le frasi.
// I numeri e gli esiti vengono dal server (backend/rfm/documentazione.py); qui si dicono in parole, senza
// interpretazione storica (REQ-CMP-10). Metodo e soglie: docs/rete-o-documentazione.md
import { LOCALE, percento, tr } from './lingua'
import type { ConfrontoPeriodi, Documentazione, FondoAtti, PeriodoDocumentato } from './api'

const pct = percento
export const VOCI: Record<string, string> = {
  atti: tr('il numero dei documenti'), persone_per_atto: tr('le persone nominate in ogni documento'),
  tipi: tr('i tipi di documento'), fondi: tr('gli archivi di provenienza'),
  nodi: tr('il numero di chi ha legami'), legami: tr('il numero dei legami'), primi: tr('chi ha più legami'),
}
/** La voce che cambia di più. */
const principale = (voci: Record<string, number>) => VOCI[Object.entries(voci).sort((a, b) => b[1] - a[1])[0][0]]
/** La durata non decide l'esito, ma se è molto diversa va detta: più anni, più ricambio di persone. */
const durate = (a: PeriodoDocumentato, b: PeriodoDocumentato, c: ConfrontoPeriodi) =>
  c.documentazione.durata >= 0.5 ? ` ${tr('I due periodi durano {0} e {1} anni: nel più lungo cambiano più persone.', { 0: a.anni, 1: b.anni })}` : ''

export const nomePeriodo = (p: { dal: number; al: number }) => p.dal === p.al ? String(p.dal) : `${p.dal}–${p.al}`
/** I parametri che contano qui: i livelli accesi e il numero di nodi riguardano il disegno, e si misura la sola co-presenza. */
export function ambitoDocumentato(parametri: Record<string, string>): Record<string, string> {
  const { limite: _l, livelli: _v, copresenza: _c, pesi: _p, relazioni: _r, ...resto } = parametri
  return resto
}

/** Quanti si nominano al centro di ogni periodo. */
export const CENTRI_PER_PERIODO = 3
/** Chi sta al centro in ogni periodo; «entra» se non era tra i primi (dieci, dal server) del periodo precedente (REQ-UI-63). */
export function centriPerPeriodo(periodi: PeriodoDocumentato[]) {
  return periodi.map((p, i) => ({
    dal: p.dal, al: p.al, nome: nomePeriodo(p),
    centri: p.primi.slice(0, CENTRI_PER_PERIODO).map(x => ({ ...x, entra: i > 0 && !!periodi[i - 1].primi.length && !periodi[i - 1].primi.some(y => y.id === x.id) })),
  }))
}
/** Quando l'archivio non è indicato al suo posto sta l'edizione, e lo si dice. */
export const nomeFondo = (f: Pick<FondoAtti, 'nome' | 'origine'>) =>
  f.origine === 'edizione' ? tr('«{0}» (archivio non indicato)', { 0: f.nome }) : f.origine === 'registro' ? tr(f.nome.toLowerCase()) : f.nome

/** Quale avviso merita un confronto: l'avviso forte sta prima della lettura. */
export const daAvvisare = (c: ConfrontoPeriodi) => c.esito === 'documentazione' || c.esito === 'pochi_atti'

export function letturaConfronto(prima: PeriodoDocumentato, dopo: PeriodoDocumentato, c: ConfrontoPeriodi, minimo: number): string {
  const tra = tr('Tra {0} e {1}', { 0: nomePeriodo(prima), 1: nomePeriodo(dopo) })
  const { durata: _d, ...voci } = c.documentazione
  const doc = principale(voci), rete = principale(c.rete)
  switch (c.esito) {
    case 'pochi_atti': return tr('{tra} non si può confrontare: almeno un periodo ha meno di {minimo} documenti.', { tra, minimo })
    case 'documentazione': return tr('{tra} la documentazione cambia almeno quanto la rete, soprattutto per {doc}: il cambiamento della rete può venire da lì.{2}', { tra, doc, 2: durate(prima, dopo, c) })
    case 'entrambe': return tr('{tra} cambia di più la rete ({rete}), ma cambia anche la documentazione ({doc}): va tenuta in conto.{3}', { tra, rete, doc, 3: durate(prima, dopo, c) })
    case 'rete': return tr('{tra} la documentazione resta simile e la rete cambia, soprattutto per {rete}: numero, tipo e provenienza dei documenti non bastano a spiegarlo.{2}', { tra, rete, 2: durate(prima, dopo, c) })
    default: return tr('{tra} né la rete né la documentazione cambiano in modo netto.', { tra })
  }
}

/** Quanto la rete e chi sta al centro dipendono dal fondo principale. */
export function letturaFondo(d: Documentazione): { avviso: boolean; testo: string } | null {
  const c = d.concentrazione
  if (!c) return null
  const nome = nomeFondo(c.fondo)
  if (c.fondi === 1) return { avviso: true, testo: tr('Tutti i documenti vengono da {0}: non si può sapere che cosa mostrerebbero altre fonti.', { 0: c.fondo.origine === 'edizione' ? tr('una sola edizione, «{0}»', { 0: c.fondo.nome }) : nome }) }
  const parti: string[] = []
  if (c.nido) parti.push(tr('Il {0} dei documenti e il {1} dei legami vengono da {nome}: chi vi compare può sembrare importante perché quel fondo è ricco.', { 0: pct(c.fondo.quota), 1: pct(c.quota_legami), nome }))
  const dipendono = c.persone.filter(x => x.dipende)
  if (dipendono.length) {
    const fondi = new Map<string, number>()
    for (const x of dipendono) fondi.set(nomeFondo(x.fondo), (fondi.get(nomeFondo(x.fondo)) ?? 0) + 1)
    parti.push(tr('Di chi ha più legami, {0} su {1} li {2} per almeno l\'{3} a un solo fondo ({4}).', { 0: dipendono.length, 1: c.persone.length, 2: dipendono.length === 1 ? tr('deve') : tr('devono'), 3: pct(d.soglie.nido), 4: [...fondi].map(([n, k]) => `${n}: ${k}`).join('; ') }))
    // chi scende senza il fondo principale, dal primo posto
    const caduti = c.persone.filter(x => x.posto_senza === null || x.posto_senza > x.posto).slice(0, 3)
    const isolati = caduti.filter(x => x.posto_senza === null).map(x => x.label)
    const frasi = caduti.filter(x => x.posto_senza !== null).map(x => tr('{0} passa dal {1}° al {2}° posto', { 0: x.label, 1: x.posto, 2: x.posto_senza }))
    if (isolati.length) frasi.push(tr('{0} non {1} più legami', { 0: new Intl.ListFormat(LOCALE).format(isolati), 1: isolati.length === 1 ? tr('ha') : tr('hanno') }))
    if (frasi.length) parti.push(tr('Senza il fondo principale ({nome}) {1}.', { nome, 1: frasi.join('; ') }))
  }
  if (parti.length) return { avviso: true, testo: parti.join(' ') }
  return { avviso: false, testo: tr('Nessun fondo domina: il maggiore è {nome}, con il {1} dei documenti e il {2} dei legami.', { nome, 1: pct(c.fondo.quota), 2: pct(c.quota_legami) }) }
}

/** Dopo aver spostato i confini: il risultato resta o cambia? */
export function dopoLoSpostamento(prima: Documentazione | null, ora: Documentazione): string {
  if (!prima || !prima.confronti.length || !ora.confronti.length) return ''
  const periodi = (d: Documentazione) => d.periodi.map(nomePeriodo).join(', ')
  if (periodi(prima) === periodi(ora) || prima.confronti.length !== ora.confronti.length) return ''
  const uguale = prima.confronti.every((c, i) => c.esito === ora.confronti[i].esito)
  return uguale ? tr('Con i confini di prima ({0}) il risultato era lo stesso.', { 0: periodi(prima) })
    : tr('Con i confini di prima ({0}) il risultato era diverso: dipende da dove si taglia.', { 0: periodi(prima) })
}
