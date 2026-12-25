// Proposte da decidere (REQ-UI-32): il numero sulla voce Amministrazione e sulla scheda Proposte, come il contatore
// delle notifiche. Si aggiorna ogni minuto con la pagina in primo piano e dopo ogni decisione; solo per gli
// amministratori, che le decidono. Nessun avviso che si apre da solo.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import { ref } from 'vue'
import { RELAZIONI_CONCORDANZA, STATIC, TIPI_DECISIONE, get, type DaDecidere, type EsitoVoce, type TipoVoce, type VoceCoda } from './api'
import { SCHEMA_ID } from './etichette'

export const INTERVALLO_MS = 60_000
const ZERO: DaDecidere = { conflitti: 0, schede: 0, citazioni: 0, date: 0, wikidata: 0, concordanze: 0, relazioni: 0, partecipazioni: 0, titoli: 0, totale: 0 }
export const daDecidere = ref<DaDecidere>({ ...ZERO })

let timer: ReturnType<typeof setInterval> | null = null

export async function aggiornaDaDecidere() {
  if (STATIC || !timer) return
  try { daDecidere.value = await get<DaDecidere>('proposte/da-decidere/') } catch { /* rete o permessi: si riprova */ }
}

export function avviaDaDecidere() {
  if (STATIC || timer) return
  timer = setInterval(() => { if (document.visibilityState !== 'hidden') void aggiornaDaDecidere() }, INTERVALLO_MS)
  void aggiornaDaDecidere()
}

export function fermaDaDecidere() {
  if (timer) clearInterval(timer)
  timer = null
  daDecidere.value = { ...ZERO }
}

/** «99+» oltre 99, come la campanella. */
export const cifra = (n: number) => (n > 99 ? '99+' : String(n))

/** Il nome accessibile del contatore, con il dettaglio per tipo. */
export function descrivi(d: DaDecidere): string {
  if (!d.totale) return 'nessuna proposta da decidere'
  const parti = [[d.conflitti ?? 0, 'di decisioni in conflitto con la fonte'], [d.schede, 'sulle schede'], [d.citazioni, 'sulle citazioni'], [d.date, 'di date nel testo'],
    [d.wikidata ?? 0, 'da archivi esterni'], [d.concordanze ?? 0, 'di concordanze tra documenti'],
    [d.relazioni ?? 0, 'di relazioni da rivedere'], [d.partecipazioni ?? 0, 'di partecipazioni ad atti'], [d.titoli ?? 0, 'di titoli']]
    .filter(([n]) => n).map(([n, t]) => `${n} ${t}`)
  return `${d.totale} ${d.totale === 1 ? 'proposta' : 'proposte'} da decidere: ${parti.join(', ')}`
}

// ------------------------------------------------------------------ coda unica (REQ-UI-36)
/** I tipi della coda, nell'ordine in cui il server li mette: prima i conflitti e quelli che vengono da una persona. */
export const TIPI_VOCE: { tipo: TipoVoce; nome: string; uno: string }[] = [
  { tipo: 'conflitto', nome: 'Conflitti', uno: 'conflitto con la fonte' },
  { tipo: 'scheda', nome: 'Schede', uno: 'scheda' },
  { tipo: 'citazione', nome: 'Citazioni', uno: 'citazione' },
  { tipo: 'data', nome: 'Date', uno: 'data nel testo' },
  { tipo: 'wikidata', nome: 'Archivi esterni', uno: 'dato da un archivio esterno' },
  { tipo: 'concordanza', nome: 'Concordanze', uno: 'concordanza' },
  { tipo: 'relazione', nome: 'Relazioni', uno: 'relazione' },
  { tipo: 'partecipazione', nome: 'Partecipazioni', uno: 'partecipazione' },
  { tipo: 'titolo', nome: 'Titoli', uno: 'titolo' },
]
export const NOME_TIPO = Object.fromEntries(TIPI_VOCE.map(t => [t.tipo, t.uno])) as Record<TipoVoce, string>

const anno = (s: string) => s.slice(0, 4)
/** Una riga che dice di che cosa si tratta, uguale nell'elenco e nel titolo del dettaglio. */
export function titoloVoce(v: VoceCoda): string {
  switch (v.tipo) {
    case 'conflitto': return v.dettaglio.descrizione
    case 'scheda': {
      const d = v.dettaglio
      return `${d.entita_scheda.label} ${TIPI_DECISIONE[d.tipo]}${d.bersaglio_scheda ? ` ${d.bersaglio_scheda.label}` : ''}`
    }
    case 'citazione': {
      const d = v.dettaglio
      return `«${d.testo}» → ${d.entita_scheda?.label ?? `${d.nuova_label} (scheda nuova)`}`
    }
    case 'data': {
      const d = v.dettaglio
      const [a, b] = [anno(d.not_before), anno(d.not_after)]
      return `«${d.testo}» → ${a === b ? a : `${a}–${b}`}`
    }
    case 'wikidata': {
      const d = v.dettaglio
      const rapporto = d.tipo === 'identificativo' ? SCHEMA_ID[d.rapporto] ?? d.rapporto : d.rapporto || d.tipo
      return `${d.entita_scheda.label}: ${rapporto} ${d.oggetto_scheda?.label ?? (d.etichetta || d.oggetto_qid)}`
    }
    case 'concordanza': {
      const d = v.dettaglio
      const nome = (x: typeof d.documento_a) => x.titolo || x.xml_id
      return `${nome(d.documento_a)} ↔ ${nome(d.documento_b)}: ${RELAZIONI_CONCORDANZA[d.relazione] ?? d.relazione}`
    }
    case 'relazione': {
      const d = v.dettaglio
      return `${d.soggetto.label} ${d.tipo_etichetta} ${d.oggetto.label}`
    }
    case 'partecipazione': return `${v.dettaglio.soggetto.label}, ${v.dettaglio.valore_etichetta} in «${v.dettaglio.documento}»`
    case 'titolo': return `${v.dettaglio.soggetto.label}: ${v.dettaglio.valore_etichetta}`
  }
}

/** Che cosa propone un archivio esterno: il filtro della casella (REQ-ARR-21). */
export const DATI_ESTERNI: [string, string][] = [['parentela', 'parentele'], ['carica', 'cariche'], ['evento', 'eventi'],
  ['identificativo', 'identificativi'], ['luogo', 'luoghi']]
/** I tipi per cui la motivazione serve sempre, anche accettando: conflitti, date, dati da archivi esterni, concordanze. */
export const MOTIVO_SEMPRE: ReadonlySet<TipoVoce> = new Set(['conflitto', 'data', 'wikidata', 'concordanza'])
/** Serve la motivazione? Per quei tipi sempre; per gli altri per rifiutare e correggere. */
export const motivazioneNecessaria = (tipo: TipoVoce, esito: EsitoVoce) => MOTIVO_SEMPRE.has(tipo) || esito !== 'accetta'

/** I tipi letti da un passo da un modulo: si convalidano, e se la lettura è sbagliata si correggono. */
export const DAL_PASSO: ReadonlySet<TipoVoce> = new Set(['relazione', 'partecipazione', 'titolo'])
/** Come si chiamano le due scelte: di un conflitto (REQ-AGG-05) si tiene la decisione o si segue la fonte. */
export function verbi(tipo: TipoVoce): { accetta: string; rifiuta: string; accettando: string; rifiutando: string } {
  if (tipo === 'conflitto') return { accetta: 'Tieni la decisione', rifiuta: 'Segui la fonte', accettando: 'Tenendo la decisione', rifiutando: 'Seguendo la fonte' }
  const rifiuto = { rifiuta: 'Rifiuta', rifiutando: 'Rifiutando' }
  return DAL_PASSO.has(tipo) ? { accetta: 'Convalida', accettando: 'Convalidando', ...rifiuto } : { accetta: 'Accetta', accettando: 'Accettando', ...rifiuto }
}
/** Che cosa è stato fatto, detto dopo la decisione. */
export function fatto(tipo: TipoVoce, esito: EsitoVoce): string {
  if (tipo === 'conflitto') return esito === 'accetta' ? 'Tenuta la decisione' : 'Seguita la fonte'
  if (tipo === 'titolo') return { accetta: 'Convalidato', rifiuta: 'Rifiutato', correggi: 'Corretto' }[esito]
  if (esito === 'accetta') return DAL_PASSO.has(tipo) ? 'Convalidata' : 'Accettata'
  return esito === 'rifiuta' ? 'Rifiutata' : 'Corretta'
}

/** Che cosa cambia, detto prima di decidere (REQ-VAL-G9): per tipo e per esito. */
export const EFFETTI: Record<TipoVoce, Partial<Record<EsitoVoce, string>>> = {
  conflitto: { accetta: 'la decisione già presa vale anche sul testo aggiornato, e la fonte cede in questo punto',
    rifiuta: 'vale ciò che la fonte dice adesso; la decisione resta solo nella versione di prima' },
  scheda: { accetta: 'la decisione entra nella base comune per tutti e la scheda ne conserva la storia',
    rifiuta: 'la base comune non cambia; chi ha proposto legge la motivazione' },
  citazione: { accetta: 'la marcatura del passo cambia e diventa interpretazione dello studioso',
    rifiuta: 'la marcatura resta com\'è; chi ha proposto legge la motivazione' },
  data: { accetta: 'la data diventa la data propria del passo, in Esplora e nei profili; se il passo ne ha già una, resta registrata come letta bene', rifiuta: 'il passo resta senza questa data',
    correggi: 'la data corretta diventa la data propria del passo, se non ne ha già una; la lettura del modulo resta registrata' },
  wikidata: { accetta: 'il dato entra nella base, con la provenienza dall\'archivio esterno dichiarata: una parentela nelle relazioni a più livelli, una carica o un evento nella panoramica della scheda, un identificativo VIAF o GND tra gli identificatori; un luogo di GeoNames dà alla scheda identificativo e coordinate', rifiuta: 'il dato resta fuori dalla base e non si ripropone' },
  concordanza: { accetta: 'i due documenti si legano nel Lettore e, se sono lo stesso atto, una copia o un regesto, nelle reti la loro co-presenza conta una volta sola',
    rifiuta: 'i due documenti restano separati e la coppia non si ripropone' },
  relazione: { accetta: 'la relazione è convalidata ed entra nelle reti a più livelli',
    rifiuta: 'la relazione esce dalle reti, dalle schede e da Esplora', correggi: 'la relazione prende il tipo scelto ed entra nelle reti' },
  partecipazione: { accetta: 'la partecipazione è convalidata e resta tra gli atti della scheda; non crea legami nelle reti',
    rifiuta: 'l\'atto esce dalla scheda e la partecipazione non si ripropone', correggi: 'la partecipazione prende il ruolo scelto; il modulo non ripropone quello di prima' },
  titolo: { accetta: 'il titolo è convalidato e resta nella panoramica della scheda; non crea legami nelle reti',
    rifiuta: 'il titolo di questo passo esce dalla scheda e non si ripropone', correggi: 'la scheda mostra il titolo scelto; il modulo non ripropone quello di prima' },
}
