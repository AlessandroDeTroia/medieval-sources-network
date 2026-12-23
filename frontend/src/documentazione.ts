// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Cambia la rete o cambia la documentazione (REQ-CMP-13) e dipendenza da un solo fondo (REQ-QUA-10): le frasi.
// I numeri e gli esiti vengono dal server (backend/rfm/documentazione.py); qui si dicono in parole, senza
// interpretazione storica (REQ-CMP-10). Metodo e soglie: docs/rete-o-documentazione.md
import type { ConfrontoPeriodi, Documentazione, FondoAtti, PeriodoDocumentato } from './api'

const pct = (x: number) => `${Math.round(x * 100)}%`
export const VOCI: Record<string, string> = {
  atti: 'il numero dei documenti', persone_per_atto: 'le persone nominate in ogni documento',
  tipi: 'i tipi di documento', fondi: 'gli archivi di provenienza',
  nodi: 'il numero di chi ha legami', legami: 'il numero dei legami', primi: 'chi ha più legami',
}
/** La voce che cambia di più. */
const principale = (voci: Record<string, number>) => VOCI[Object.entries(voci).sort((a, b) => b[1] - a[1])[0][0]]
/** La durata non decide l'esito, ma se è molto diversa va detta: più anni, più ricambio di persone. */
const durate = (a: PeriodoDocumentato, b: PeriodoDocumentato, c: ConfrontoPeriodi) =>
  c.documentazione.durata >= 0.5 ? ` I due periodi durano ${a.anni} e ${b.anni} anni: nel più lungo cambiano più persone.` : ''

export const nomePeriodo = (p: { dal: number; al: number }) => p.dal === p.al ? String(p.dal) : `${p.dal}–${p.al}`
/** Quando l'archivio non è indicato al suo posto sta l'edizione, e lo si dice. */
export const nomeFondo = (f: Pick<FondoAtti, 'nome' | 'origine'>) =>
  f.origine === 'edizione' ? `«${f.nome}» (archivio non indicato)` : f.origine === 'registro' ? f.nome.toLowerCase() : f.nome

/** Quale avviso merita un confronto: l'avviso forte sta prima della lettura. */
export const daAvvisare = (c: ConfrontoPeriodi) => c.esito === 'documentazione' || c.esito === 'pochi_atti'

export function letturaConfronto(prima: PeriodoDocumentato, dopo: PeriodoDocumentato, c: ConfrontoPeriodi, minimo: number): string {
  const tra = `Tra ${nomePeriodo(prima)} e ${nomePeriodo(dopo)}`
  const { durata: _d, ...voci } = c.documentazione
  const doc = principale(voci), rete = principale(c.rete)
  switch (c.esito) {
    case 'pochi_atti': return `${tra} non si può confrontare: almeno un periodo ha meno di ${minimo} documenti.`
    case 'documentazione': return `${tra} la documentazione cambia almeno quanto la rete, soprattutto per ${doc}: il cambiamento della rete può venire da lì.${durate(prima, dopo, c)}`
    case 'entrambe': return `${tra} cambia di più la rete (${rete}), ma cambia anche la documentazione (${doc}): va tenuta in conto.${durate(prima, dopo, c)}`
    case 'rete': return `${tra} la documentazione resta simile e la rete cambia, soprattutto per ${rete}: numero, tipo e provenienza dei documenti non bastano a spiegarlo.${durate(prima, dopo, c)}`
    default: return `${tra} né la rete né la documentazione cambiano in modo netto.`
  }
}

/** Quanto la rete e chi sta al centro dipendono dal fondo principale. */
export function letturaFondo(d: Documentazione): { avviso: boolean; testo: string } | null {
  const c = d.concentrazione
  if (!c) return null
  const nome = nomeFondo(c.fondo)
  if (c.fondi === 1) return { avviso: true, testo: `Tutti i documenti vengono da ${c.fondo.origine === 'edizione' ? `una sola edizione, «${c.fondo.nome}»` : nome}: non si può sapere che cosa mostrerebbero altre fonti.` }
  const parti: string[] = []
  if (c.nido) parti.push(`Il ${pct(c.fondo.quota)} dei documenti e il ${pct(c.quota_legami)} dei legami vengono da ${nome}: chi vi compare può sembrare importante perché quel fondo è ricco.`)
  const dipendono = c.persone.filter(x => x.dipende)
  if (dipendono.length) {
    const fondi = new Map<string, number>()
    for (const x of dipendono) fondi.set(nomeFondo(x.fondo), (fondi.get(nomeFondo(x.fondo)) ?? 0) + 1)
    parti.push(`Di chi ha più legami, ${dipendono.length} su ${c.persone.length} li ${dipendono.length === 1 ? 'deve' : 'devono'} per almeno l'${pct(d.soglie.nido)} a un solo fondo `
      + `(${[...fondi].map(([n, k]) => `${n}: ${k}`).join('; ')}).`)
    // chi scende senza il fondo principale, dal primo posto
    const caduti = c.persone.filter(x => x.posto_senza === null || x.posto_senza > x.posto).slice(0, 3)
    const isolati = caduti.filter(x => x.posto_senza === null).map(x => x.label)
    const frasi = caduti.filter(x => x.posto_senza !== null).map(x => `${x.label} passa dal ${x.posto}° al ${x.posto_senza}° posto`)
    if (isolati.length) frasi.push(`${new Intl.ListFormat('it').format(isolati)} non ${isolati.length === 1 ? 'ha' : 'hanno'} più legami`)
    if (frasi.length) parti.push(`Senza il fondo principale (${nome}) ${frasi.join('; ')}.`)
  }
  if (parti.length) return { avviso: true, testo: parti.join(' ') }
  return { avviso: false, testo: `Nessun fondo domina: il maggiore è ${nome}, con il ${pct(c.fondo.quota)} dei documenti e il ${pct(c.quota_legami)} dei legami.` }
}

/** Dopo aver spostato i confini: il risultato resta o cambia? */
export function dopoLoSpostamento(prima: Documentazione | null, ora: Documentazione): string {
  if (!prima || !prima.confronti.length || !ora.confronti.length) return ''
  const periodi = (d: Documentazione) => d.periodi.map(nomePeriodo).join(', ')
  if (periodi(prima) === periodi(ora) || prima.confronti.length !== ora.confronti.length) return ''
  const uguale = prima.confronti.every((c, i) => c.esito === ora.confronti[i].esito)
  return uguale ? `Con i confini di prima (${periodi(prima)}) il risultato era lo stesso.`
    : `Con i confini di prima (${periodi(prima)}) il risultato era diverso: dipende da dove si taglia.`
}
