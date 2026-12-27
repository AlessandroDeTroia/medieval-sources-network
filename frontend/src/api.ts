// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Accesso all'API REST del backend Django.
import { LINGUA, tr } from './lingua'
import { traduciRisposta, traduciTesto } from './lingue/server'
import { faccetteSchede, filtraSchede, ordinaSchede, paginaSchede, type FiltriSchede } from './schede'
import type { DataConCertezza, TreDate } from './tre-date'

export interface Page<T> { count: number; next: string | null; previous: string | null; results: T[] }

/** Un lavoro in coda o in corso (REQ-UI-29). */
/** Dove è arrivato un lavoro lungo (REQ-ARR-29): quota da 0 a 1, fase, passi per livello, secondi trascorsi e
 *  stima di quelli che restano (null finché non c'è abbastanza strada fatta per stimarli). */
export interface Avanzamento {
  quota: number; fase: string; passi: [number, number][]; trascorsi_s: number; restano_s: number | null
  interruzione_chiesta?: boolean
}
/** Il registro delle attività (REQ-UI-31): conteggi per stato e per tipo, una pagina di voci. */
export interface RegistroAttivita {
  conti: Record<string, number>; tipi: Record<string, number>; totale: number; pagina: number; per_pagina: number
  attivita: Attivita[]
}
export interface EsitoFermaTutto {
  annullate_in_coda: number; interrotte_in_corso: number; chiuse_senza_notizie: number; arricchimenti_chiusi: number
  messaggi_tolti_dalla_coda: number | null
}
export interface Attivita {
  id: number; tipo: string; titolo: string; oggetto: string; collegamento: string
  stato: 'in coda' | 'in corso' | 'finita' | 'errore' | 'interrotta'; esito: string; avviata_da: string | null; task_id: string
  creata_il: string; iniziata_il: string | null; finita_il: string | null; senza_notizie: boolean
  avanzamento?: Avanzamento | null; interrompibile?: boolean
}
export interface Corpus { id: number; slug: string; name: string; area: string; description: string }
export interface Source {
  id: number; slug: string; title: string; portal: string; portal_url: string; connector: string
  kind: string; editor: string; licence: string; corpora: number[]
  attiva?: boolean; disattivata_motivo?: string; disattivata_il?: string | null
  gruppo?: number | null; ordine_nel_gruppo?: number | null; titolo_portale?: string; nome_scelto?: boolean
}
/** Una fonte nell'elenco di «Fonti e corpus» (REQ-UI-27): informazioni generali e stato della revisione. */
export interface FonteInElenco {
  id: number; slug: string; nome: string; titolo_portale: string; nome_scelto: boolean; portale: string; indirizzo: string
  tipo: string; curatori: string; licenza: string; corpus: string[]
  /** la licenza dell'edizione permette di mostrare il testo a tutti (REQ-NF-23) */
  testo_aperto?: boolean
  copertura: [string | null, string | null]; redazione: [string | null, string | null]
  /** da dove vengono le date (REQ-UI-45): '' | manuale | tei | catalogo | documenti | testo; nota con chi lo dice */
  datazione?: { copertura: string; redazione: string; redazione_certezza?: string; nota: string }
  gruppo: number | null; ordine: number | null; attiva: boolean; disattivata_motivo?: string; versioni?: number
  in_uso: { id: number; etichetta: string; importata: string; esito?: string; fissata?: boolean } | null
  contenuto: { documenti: number; menzioni: number; persone: number; luoghi: number }
  /** manca a chi non ha un account: lo stato della revisione non è pubblico (REQ-NF-23) */
  revisione?: { totale: number; riviste: number; da_rivedere: number; alta: number; media: number; bassa: number; segnalate: number }
}
export interface GruppoFonti { id: number; slug: string; nome: string; descrizione: string }
export interface Panoramica { fonti: FonteInElenco[]; gruppi: GruppoFonti[] }
export interface PropostaGruppo { portale: string; gruppo_catalogo: string; fonti: number[] }
/** Un indicatore di qualità su più edizioni (REQ-QUA-08): media pesata ed edizione peggiore. I livelli rispetto alle soglie
 *  mancano a chi non ha un account. */
export interface IndicatoreAggregato {
  code: string; label: string; unita: string; informativo: boolean; popolazione: string; media: number | null; livello?: string
  peggiore: { id: number; titolo: string; valore: number; livello?: string } | null
  misurate: number; non_misurate: number; livelli?: Record<string, number>
}
/** Schede distinte di un tipo in un insieme di edizioni. */
export interface SchedeInsieme {
  schede: number; identificate: number; in_piu_edizioni: number; citate_una_volta: number; provvisorie?: number; con_coordinate?: number
}
export interface MisureInsieme {
  documenti: number; datati: number; segmenti: number; dal: number | null; al: number | null
  menzioni: number; provenienza: Record<string, number>; inferite: number; certezza: Record<string, number>; riviste?: number
  quota_edizione_maggiore: number | null; persone: SchedeInsieme; luoghi: SchedeInsieme; gruppi: SchedeInsieme; archivi: Record<string, number>
}
export interface AnomalieInsieme { da_rivedere: Record<string, number>; riviste: number; totale: number }
export interface InsiemeQualita {
  tipo: 'portale' | 'raccolta' | 'gruppo'; id: number | null; slug: string; nome: string; edizioni: number
  indicatori: IndicatoreAggregato[]; insieme: MisureInsieme; esiti: Record<string, number>; trattenute: number; anomalie: AnomalieInsieme
}
/** La scheda di qualità di un corpus o di una rete (REQ-QUA-09). «revisione» manca a chi non ha un account. */
export interface SchedaQualita {
  genere: 'corpus' | 'rete'; creata: string; indirizzo: string; impronta: string
  ambito: { tipo: string; id: number | null; slug: string; nome: string; descrizione: string }
  insieme: MisureInsieme; indicatori: IndicatoreAggregato[]
  edizioni: {
    id: number; fonte: number; titolo: string; portale: string; indirizzo: string; curatori: string; tipo: string; licenza: string
    licenza_aperta: boolean; doi: string; versione: string; data_edizione: string; importata: string; sha256: string
    dal: number | null; al: number | null; documenti: number; menzioni: number; persone: number; luoghi: number; identificate: number
  }[]
  fair: { codice: string; principio: string; totale: number; soddisfatto: number; non_verificabile: number; mancano: { id: number; titolo: string }[] }[]
  revisione?: { esiti: Record<string, number>; trattenute: number; anomalie: AnomalieInsieme }
  // solo di un corpus
  tipi_documento?: { tipo: string; n: number }[]; altri_tipi?: number
  insiemi?: Pick<InsiemeQualita, 'tipo' | 'id' | 'slug' | 'nome' | 'edizioni'>[]
  // solo di una rete
  rete?: number | null; calcolata?: string | null; persone?: string[]
  costruzione?: {
    metodo: string; unita: string; tipi: string[]; inferenze: boolean; vista_personale: boolean; sha256: string
    filtri: { dal?: number; al?: number; livelli?: { accesi?: string[]; copresenza?: boolean; relazioni?: Record<string, { tipo: string }> } }
  }
  struttura?: {
    nodi: number; archi: number; grado: { media: number; min: number; max: number } | null; senza_legami: number; densita: number | null
    componenti: number; componente_maggiore: number; coesione: number | null; diametro: number | null; assortativita: number | null
    non_calcolate: string[]
  }
  nodi?: { per_tipo: Record<string, number>; identificati: number; menzioni: number; inferite: number }
  ridotta?: { nodi_totali: number; archi_totali: number; nodi: number; archi: number } | null
  esclusi?: { documenti_non_datati: number; documenti_fuori_periodo: number } | null
}
export interface Indicator { code: string; label: string; valore: number | null; livello: string; solo_pubblicazione: boolean }
export interface Evaluation { esito: string; pubblicabile: boolean; indicatori: Indicator[] }
export interface SourceVersion {
  id: number; source: number; label: string; doi: string; sha256: string; retrieved_at: string
  meta: Record<string, unknown>; diagnosis: Record<string, unknown>
  indicators: Record<string, number | null>; evaluation: Evaluation
  /** validità rispetto agli schemi dichiarati dalla fonte (REQ-VAL-11) */
  schema?: EsitoSchema
  /** confronto con la versione importata prima (REQ-VAL-16); vuoto per la prima versione */
  confronto?: Confronto | Record<string, never>
  outcome: string; outcome_reason: string
}
export interface SchemaUsato {
  href: string; tipo: string; file: number; non_validi: number; stato?: 'verificato' | 'non verificabile'
  motivo?: string; origine?: string; sostituto?: boolean; nota?: string; sha256?: string
}
export interface EsitoSchema {
  file_controllati?: number; file_validi?: number; file_senza_schema?: number; file_non_leggibili?: number
  schemi?: SchemaUsato[]; errori?: { file: string; schema: string; riga: number | null; messaggio: string }[]
  file_non_validi?: string[]; conformita: number | null; errore?: string
}
export interface VoceConfronto { id: string; etichetta: string; tipo: string }
export interface GruppoCambio { da: VoceConfronto; a: VoceConfronto; n: number; forme: string[] }
export interface Confronto {
  precedente: number; precedente_etichetta: string; errore?: string; stesso_testo: boolean
  documenti: { prima: number; dopo: number; rimossi: string[]; aggiunti: string[] }
  segmenti: { prima: number; dopo: number; uguali: number; testo_cambiato: number; spostati: number
              rimossi: number; aggiunti: number }
  menzioni: { prima: number; dopo: number; uguali: number; cambio_tipo: number; cambio_entita: number
              rimosse: number; aggiunte: number; passaggi_di_tipo: Record<string, number>
              gruppi_cambio_tipo: GruppoCambio[]; gruppi_cambio_entita: GruppoCambio[] }
  entita: { prima: number; dopo: number; identificativi_persi: { entita: VoceConfronto; ora: VoceConfronto; persi: string[] }[] }
  indicatori?: { codice: string; etichetta: string; prima: number; dopo: number; tolleranza: number }[]
}
/** Riassunto del confronto con la versione precedente, per gli elenchi. */
export interface RiassuntoConfronto {
  precedente: string; errore?: string; stesso_testo?: boolean; documenti_rimossi?: number; documenti_aggiunti?: number
  segmenti_cambiati?: number; segmenti_rimossi?: number; segmenti_aggiunti?: number; menzioni_rimosse?: number
  menzioni_aggiunte?: number; cambio_tipo?: number; cambio_voce?: number; identificativi_persi?: number
  indicatori_peggiorati?: number
}
/** Che cosa cambia nella rete di una fonte tra una versione e la precedente (REQ-AGG-07). */
export interface ReteCambiata {
  precedente: number; precedente_etichetta: string; persone: number; legami: number
  persone_nuove: number; persone_perse: number; legami_nuovi: number; legami_persi: number; legami_cambiati: number
  /** quante persone hanno almeno un legame toccato, e le più toccate; ``presente``: è ancora nella rete */
  reti_personali: number
  piu_toccate: { id: number; nome: string; presente: boolean; legami_nuovi: number; legami_persi: number; legami_cambiati: number }[]
}
/** Versione in uso di una fonte: l'ultima, o una precedente fissata con il motivo (REQ-AGG-08). */
export interface StatoVersioni {
  fonte: number; titolo: string; slug: string; portale: string; in_uso: number | null; ultima: number | null
  fissata: boolean; motivo: string; scelta_il: string | null; scelta_da: string | null
  /** fonte disattivata (REQ-AGG-09): non conta da nessuna parte e non si aggiorna */
  attiva?: boolean; disattivata_motivo?: string; disattivata_il?: string | null; disattivata_da?: string | null
  versioni: { id: number; etichetta: string; importata: string; esito: string; conformita_schema: number | null
              confronto: RiassuntoConfronto | null }[]
}
/** Stato della revisione di un'edizione (versione importata). */
/** Che cosa cambierebbe scollegando o eliminando una fonte o un gruppo (REQ-AGG-10). */
export interface RiepilogoRimozione {
  gruppo?: { id: number; nome: string }
  fonti: { id: number; nome: string; attiva: boolean }[]; attive: number
  versioni: number; documenti: number; frasi: number; menzioni: number; anomalie: number
  schede: { coinvolte: number; anche_altrove: number; da_eliminare: number; conservate: number }
  reti_salvate: number; edizioni_nel_catalogo: number
}
export interface EdizioneRevisione {
  id: number; fonte: string; slug: string; portale: string; versione: string; importata: string
  /** il gruppo della fonte, per decidere una volta sola su tutte le sue edizioni (REQ-AGG-10) */
  gruppo?: { id: number; nome: string; edizioni: number } | null
  esito: string; esito_proposto: string | null; motivazione: string
  esito_deciso_da: string | null; esito_deciso_il: string | null
  anomalie: { aperte: number; alta: number; media: number; bassa: number; da_rivedere: number
              alta_da_rivedere: number; media_da_rivedere: number; riviste: number; non_piu_rilevate: number
              /** anomalie non ancora decise con almeno una segnalazione di uno studioso */
              segnalate?: number }
  documenti: number; ultimo_controllo: string | null; rielaborata_il: string | null
  indicatori?: { code: string; label: string; valore: number | null; livello: string; solo_pubblicazione: boolean }[]
  /** rispetto al portale (REQ-VAL-G8, REQ-UI-34): quella in uso, una più recente trattenuta dal cancello dell'esito… */
  stato?: StatoEdizione
  /** la versione che il portale usa al posto di questa, se non è questa */
  in_uso?: { id: number; versione: string; importata: string } | null
  /** fissata a mano da un amministratore (REQ-AGG-08) */
  fissata?: boolean
}
export type StatoEdizione = 'in uso' | 'trattenuta' | 'precedente' | 'rifiutata' | 'scollegata'
/** Elenco delle edizioni in revisione, dieci per pagina, prima quelle con più anomalie da rivedere (REQ-UI-34). */
export interface ElencoRevisione {
  count: number; pagina: number; pagine: number
  riepilogo: { attive: number; trattenute: number; da_rivedere: number; segnalate: number; tutte: number }
  gruppi: { id: number; nome: string; edizioni: number; da_rivedere: number; segnalate: number; trattenute: number }[]
  results: EdizioneRevisione[]
}
export const ESITI = ['accettato', 'accettato con riserva', 'in quarantena', 'rifiutato', 'in attesa'] as const
export interface ExternalId { scheme: string; value: string; cert: string; ignored: boolean }
export interface Entity {
  id: number; kind: string; label: string; attrs: Record<string, unknown>
  latitude: number | null; longitude: number | null; provisional: boolean; merged_into: number | null
  external_ids: ExternalId[]
  mention_count?: number
  /** falso per le schede quasi vuote, che non si propongono ai motori di ricerca (REQ-NF-23) */
  da_indicizzare?: boolean
  /** nell'elenco: fonti in cui compare e anni delle date proprie dei documenti (REQ-UI-24) */
  fonti?: { id: number; titolo: string; n: number }[] | null
  anni?: { da: number; a: number } | null
}
/** Una menzione della scheda, con il passo (REQ-UI-25). */
export interface Menzione {
  surface: string; provenance: string; cert: string; fonte: string; fonte_id?: number; versione: number
  documento: number; titolo?: string; data?: string | null; testo: string
  /** la menzione, il suo passo e dove sta nel passo: servono a proporre una marcatura dalla scheda (REQ-MOD-13) */
  id?: number; segmento?: number; start?: number; end?: number
}
/** Un passo con il testo intero e le sue menzioni, come nel Lettore (`segmenti/<id>/`). */
export interface Passo { id: number; index: number; paragraph: number; text: string; documento: number; versione: number; mentions: Mention[] }
/** Un titolo di una persona: in quanti documenti si legge, tra quali anni, e un passo da aprire. */
export interface TitoloScheda {
  valore: string; etichetta: string; documenti: number; da: number | null; a: number | null
  convalidato: boolean; provenienza: string; documento: number; versione: number; fonte: string
}
export interface AttoScheda {
  id: number; ruolo: string; etichetta: string; atto: string; documento: number; versione: number; fonte: string
  da: number | null; a: number | null; provenienza: string; stato: string
}
/** Chi partecipa a un atto (REQ-ARR-12); ``cerchia`` è di un testimone: autore, beneficiario o vuota se non è nota. */
export interface PartecipanteAtto {
  id: number; scheda: SchedaBreve; ruolo: string; etichetta: string; cerchia: string; provenienza: string; certezza: string
  /** manca a chi non ha un account */
  stato?: string; segmento: number
}
/** Un atto con luogo, partecipanti per ruolo e persone soltanto nominate (REQ-ARR-14). */
export interface Atto {
  id: number; documento: number; versione: number; titolo: string; fonte: string; da: string | null; a: string | null
  luogo: SchedaBreve | null; partecipanti: PartecipanteAtto[]; nominati: SchedaBreve[]
}
export interface ElencoAtti { atti: Atto[]; totale: number; pagina: number; pagine: number; per_ruolo: { ruolo: string; etichetta: string; atti: number }[] }
/** Profilo della scheda (REQ-UI-25): conteggi nelle versioni in uso, vicini negli stessi passi, relazioni. */
export interface ProfiloScheda {
  scheda: number; ricondotte: { id: number; label: string }[]
  menzioni: { totale: number; provenienza: Record<string, number>; inferite: number; per_provenienza: Record<string, number> }
  forme: { forma: string; n: number }[]
  fonti: { id: number; titolo: string; versione: number; n: number }[]
  anni: { serie: { anno: number; menzioni: number }[]; da: number | null; a: number | null; senza_data: number }
  persone: VicinoScheda[]; luoghi: VicinoScheda[]; gruppi: VicinoScheda[]
  relazioni: RelazioneScheda[]; relazioni_totale: number
  /** titoli e uffici letti senza luogo né gruppo, e atti a cui la persona partecipa (REQ-MOD-03) */
  titoli?: TitoloScheda[]; atti?: AttoScheda[]; atti_totale?: number
  /** appartenenze ai gruppi ed eventi che non sono atti, scritti da uno studioso (REQ-MOD-04) */
  appartenenze?: Appartenenza[]; eventi?: EventoScheda[]
  /** cariche ed eventi di un archivio esterno accettati da un amministratore (REQ-ARR-21) */
  accettati?: { id: number; tipo: 'carica' | 'evento'; etichetta: string; tempo: DatoEsterno['tempo']; archivio: string; elemento: string }[]
}
/** Gli anni di una data di vita e l'archivio che la dà; null dove la data è aperta. */
export interface EstremoVita { da: number | null; a: number | null; archivio: string }
/** Una data, una carica o un evento di un archivio esterno sulla linea del tempo; `fuori`: rispetto alla vita. */
export interface FattoLinea {
  id: number; tipo: 'nascita' | 'morte' | 'floruit' | 'carica' | 'evento'; etichetta: string; da: number | null; a: number | null
  tempo: DatoEsterno['tempo']; archivio: string; elemento: string; riferimenti: number; stato: DatoEsterno['stato']
  prevale: boolean | null; fuori: '' | 'prima' | 'dopo'
}
export interface DocumentoLinea { documento: number; versione: number; titolo: string; fonte: string; da: number; a: number }
export type Incoerenza =
  | { codice: 'menzioni_dopo' | 'menzioni_prima'; archivio: string; anno: number; menzioni: number; documenti: number; esempi: DocumentoLinea[] }
  | { codice: 'fatto_dopo' | 'fatto_prima'; archivio: string; anno: number; fatto: number }
  | { codice: 'date_impossibili'; nascita: EstremoVita; morte: EstremoVita }
  | { codice: 'archivi_discordi'; tipo: 'nascita' | 'morte' | 'floruit'; date: EstremoVita[] }
/** Linea del tempo di una persona (REQ-UI-11): archivi esterni accanto alle menzioni datate, con le incoerenze. */
export interface LineaPersona {
  scheda: number; vita: { nascita: EstremoVita | null; morte: EstremoVita | null }; fatti: FattoLinea[]; incoerenze: Incoerenza[]
  /** pesi per anno, dalle date proprie dei documenti; `fuori` è la parte che cade fuori dalla vita */
  menzioni: { serie: { anno: number; marcate: number; inferite: number; fuori: number }[]; senza_data: number; di_un_defunto: number }
}
/** Dove si legge un passo; senza versione, la fonte in uso non lo contiene più. */
export interface PassoCitato { fonte: string; versione: number | null; documento: number | null; titolo: string; passo: string }
export interface PeriodoAttestato { da: string | null; a: string | null; origine: 'studioso' | 'passi'; nota?: string }
export interface IndizioAppartenenza extends PassoCitato {
  id: number; tipo: string; etichetta: string; contrario: boolean; conta: boolean; da: string | null; a: string | null; nota: string
  /** solo per chi ha un account */
  cambiato?: boolean; da_chi?: string | null
}
export interface Appartenenza {
  id: number; persona: SchedaBreve; gruppo: SchedaBreve; ruolo: string; ruolo_etichetta: string; ruolo_nella_fonte: string; certezza: string
  sostegno: 'dichiarata' | 'concordi' | 'debole' | 'senza'; sostegno_etichetta: string; contrari: number; stato: 'attiva' | 'ritirata'
  motivazione: string; periodo: PeriodoAttestato; indizi: IndizioAppartenenza[]
  troppo_certa?: boolean; storia?: { che: string; da: string; motivo: string; il: string }[]; creata_da?: string | null
}
/** Una relazione letta in un passo che potrebbe sostenere un'appartenenza: da leggere, non un'appartenenza. */
export interface PossibileAppartenenza extends PassoCitato { fattoide: number; persona: SchedaBreve; gruppo: SchedaBreve; relazione: string; ruolo: string; stato: string }
export interface PartecipanteEvento extends PassoCitato { id: number; scheda: SchedaBreve; ruolo: string; ruolo_etichetta: string; parte: string; nota: string }
export interface EventoScheda {
  id: number; tipo: string; tipo_etichetta: string; nome: string; luogo: SchedaBreve | null; certezza: string
  periodo: PeriodoAttestato; partecipanti: PartecipanteEvento[]
}
export interface VoceVocabolario { codice: string; etichetta: string; significato?: string; basta?: boolean }
export interface VocabolarioGruppi { ruoli: VoceVocabolario[]; indizi: VoceVocabolario[]; sostegni: VoceVocabolario[]; eventi: VoceVocabolario[]; ruoli_evento: VoceVocabolario[] }
export interface VicinoScheda { id: number; label: string; n: number }
/** Che cosa fa chi agisce, in una cronaca, con il segno: 1 aiuto o accordo, -1 ostilità, 0 né l'uno né l'altro (REQ-ARR-22). */
export interface AzioneNarrata { valore: string; segno: 1 | 0 | -1; tentativo: boolean }
/** «cattura, ostilità»; «ribellione (tentativo), ostilità». */
export function testoAzione(a: AzioneNarrata): string {
  const segno = a.segno > 0 ? tr('aiuto o accordo') : a.segno < 0 ? tr('ostilità') : ''
  const cosa = a.valore && a.tentativo ? tr('{0} (tentativo)', { 0: a.valore }) : a.valore || (a.tentativo ? tr('tentativo') : '')
  return [cosa, segno].filter(Boolean).join(', ')
}
export interface RelazioneScheda {
  azione?: AzioneNarrata | null
  id: number; tipo: string; lettura: string; categoria: string; altro: { id: number; label: string } | null
  fonte: string; versione: number; documento: number; provenienza: string; stato: string
  /** fatto, documento e redazione (REQ-MOD-06) */
  date?: TreDate
}
export interface Anomaly {
  id: number; version: number | null; ambito: 'versione' | 'portale'; code: string; level: string; rule: string
  severity: string; target: string; message: string; evidence: Record<string, unknown>
  decision: string; decision_status: string; decided_by: number | null; decided_at: string | null; reason: string
  attiva: boolean; first_run: number | null; last_run: number | null; resolved_at: string | null
  decisa_da?: string | null
  /** che cosa suggeriscono gli studiosi; decide sempre un amministratore (REQ-VAL-G5) */
  segnalazioni?: { id: number; autore: string; decision: string; reason: string; aggiornata_il: string }[]
  /** che cosa indica l'anomalia e le decisioni possibili, ciascuna con il suo effetto sui dati (REQ-VAL-G9) */
  oggetto?: { tipo: 'scheda' | 'coppia' | 'documento' | 'fattoide' | 'nessuno'; ids: number[] }
  scelte?: { decisione: string; etichetta: string; effetto: string }[]
  /** dopo una decisione: che cosa è cambiato nei dati */
  effetto?: { tipo: string; ids: number[]; cambiati: number; trattenuto_da?: string[] }
}
/** Un gruppo di attestazioni in una scheda che forse riunisce più persone (REQ-VAL-22). */
export interface GruppoAttestazioni {
  da: number; a: number; documenti: number; menzioni: number; accanto: string[]; fonti: string[]
  esempi: { documento: number; titolo: string; versione: number; anno: string }[]
}
/** Una scheda corretta nella rete: misure e posto in classifica. */
export interface SchedaCorretta {
  id: number; nome: string; grado: number; forza: number; betweenness: number
  posti: { grado: number; forza: number; betweenness: number }
}
/** Quanto cambiano centralità e comunità dopo aver unito o diviso delle schede (REQ-VAL-22). */
export interface EffettoCorrezione {
  fonti: { id: number; titolo: string }[]; fonti_totali: number; inferenze: boolean
  prima: { nodi: number; archi: number; schede: SchedaCorretta[] }
  dopo: { nodi: number; archi: number; schede: SchedaCorretta[] }
  altre: { id: number; nome: string; prima: number; dopo: number }[]
  classifica: Record<'forza' | 'betweenness', { tau: number | null; primi: number | null }>
  comunita: { prima: number; dopo: number; somiglianza: number; stabilita: number; cambiano: boolean; prove: number
              insieme_prima: number | null; insieme_dopo: number | null }
  pivot: number | null; modulo: string
}
/** Statistiche di qualità di un'edizione (REQ-VAL-G6). */
export interface ProfiloSchede {
  schede: number; menzioni: number; identificate: number | null; citate_una_volta: number | null
  provvisorie: number | null; ricondotte: number; con_coordinate?: number | null
  piu_citate: { id: number; label: string; menzioni: number }[]
}
export interface StatisticheEdizione {
  versione: number
  documenti: { totale: number; datati: number; quota_datati: number | null; segmenti: number; dal: number | null; al: number | null }
  menzioni: { totale: number; per_documento: number | null; per_tipo: Record<string, number>; dal_testo: number | null
              inferite: number | null; per_provenienza: Record<string, number>; certezza: Record<string, number | null>; riviste: number | null }
  persone: ProfiloSchede; luoghi: ProfiloSchede; gruppi: ProfiloSchede
  archivi_di_autorita: Record<string, number>
  relazioni: { fattoidi: Record<string, number>; tipi_piu_frequenti: { tipo: string; n: number }[]
               rete_persone: { persone: number; legami: number; densita: number; componenti: number
                               quota_componente_principale: number | null; persone_senza_legami: number } }
  dal_connettore: Record<string, unknown>
}
export interface ValidationRun {
  id: number; scope: 'versione' | 'portale'; version: number | null; trigger: string; requested_by: number | null
  policy_sha256: string; started_at: string; finished_at: string | null; error: string
  stats: { nuove?: number; ancora_presenti?: number; riapparse?: number; non_piu_rilevate?: number; totale?: number
           per_regola?: Record<string, number> }
}
export interface NetworkSpec {
  id?: number; name: string; method: string; unit: string; kinds: string[]
  layers: string[]; filters: Record<string, unknown>; include_inferred: boolean; profile: number | null
}
export interface NetworkParams { metodo: string; unita: string; tipi: string[]; include_inferenze: boolean; versioni: Record<string, string>; filtri?: Record<string, unknown> }
export interface NetworkRunSummary {
  id: number; spec: number; spec_name: string; versions: number[]; created_at: string
  params: NetworkParams; stats: Record<string, number>; sha256: string
}
export interface Confronto { nodi_comuni: number; nodi_persi: number; nodi_nuovi: number;
  forza: { tau: number | null; primi_10: number | null }; betweenness: { tau: number | null; primi_10: number | null } }
export interface Sintesi { osservato: number; media: number; dev: number; z: number | null; p: number }
export interface NetworkCheck {
  id: number; kind: 'robustezza' | 'modello nullo'; params: Record<string, unknown>; created_at: string
  result: {
    varianti?: ({ variante: string } & Confronto)[]
    senza_una_sezione?: ({ sezione: string } & Confronto)[]
    sezione_piu_influente?: string | null
    tolta?: 'sezione' | 'fonte'
    sezioni?: number
    fonti?: number
    campioni?: number
    globali?: Record<string, Sintesi>
    per_nodo?: Record<string, { grado: Sintesi; betweenness: Sintesi }>
    riferimenti?: string[]
  }
}
/** Ciò che serve per disegnare una rete: salvata o calcolata al volo. */
export interface GraphData {
  sha256: string
  measures: Record<string, Record<string, number>>
  nodes: [number, string, number, string, number][]
  edges: [number, number, number][]
}
export interface NetworkRun extends NetworkRunSummary {
  checks?: NetworkCheck[]
  measures: Record<string, Record<string, number>>
  /** [id, etichetta, menzioni, tipo, menzioni inferite] */
  nodes: [number, string, number, string, number][]
  edges: [number, number, number][]
}
/** Quanto dura un tipo di legame (REQ-RET-10): negli anni attestati, fino alla morte o alla rottura, tutta la vita. */
export type RegolaDurata = 'interazione' | 'fino-alla-fine' | 'tutta-la-vita'
/** Le regole cambiate rispetto a quelle di partenza, per tipo; «nessuna»: ogni legame solo negli anni attestati. */
export type DurateScelte = Record<string, RegolaDurata> | 'nessuna'
export type LegamiGuardati = '' | 'attivi' | 'potenziali'
/** Le regole dei tipi in vista e quante relazioni il periodo lascia fuori, e perché. */
export interface StatoDurate {
  interazioni: number; legami: LegamiGuardati
  regole: { tipo: string; etichetta: string; regola: RegolaDurata; predefinita: RegolaDurata }[]
  fuori: { non_ancora: number; finito: number; senza_data: number }
}
/** Anni in cui vale una relazione: null dove non si sa; `fino` è l'ultimo in cui conta. */
export interface DurataLegame { tipo: string; da: number | null; a: number | null; fino: number; inizio: string; fine: string }
export type ModoVita = '' | 'possibili' | 'note'
/** Parametri dell'esplorazione, come nell'indirizzo e nell'API /api/esplora/. */
export interface ExploreQuery {
  fonti: number[]; portale: string; tipo_fonte: string; raccolta: string
  tipi: string[]; unita: string; inferenze: boolean
  /** persone della rete ego (unione delle loro reti ego); nell'indirizzo «persona=11,12» */
  dal: number | null; al: number | null; persone: number[]; raggio: number
  /** le decisioni personali di chi ha fatto l'accesso (REQ-MOD-09); nell'indirizzo «vista=personale» */
  personale: boolean
  /** nel periodo, anche i documenti con la sola data ereditata dalla fonte o dalla raccolta (REQ-ARR-26);
   *  nell'indirizzo «date=ereditate» */
  ereditate?: boolean
  /** solo chi poteva essere in vita, dalle date degli archivi esterni (REQ-ANA-35): «possibili» tiene chi non ha date, «note» no;
   *  nell'indirizzo «vita=possibili» */
  vita?: ModoVita
  /** i documenti che una concordanza accettata dice essere lo stesso atto contano ciascuno da sé (REQ-VAL-32);
   *  nell'indirizzo «concordanze=separate». Senza, la co-presenza attestata in più edizioni conta una volta */
  edizioniSeparate?: boolean
  /** nodi mostrati al massimo (REQ-NF-06): oltre, i più legati; nell'indirizzo «limite=…» se non è quello solito */
  limite?: number
  /** livelli delle relazioni accesi sopra la co-presenza (REQ-ANA-15); nell'indirizzo «livelli=parentela,feudale» */
  livelli?: string[]
  /** la co-presenza nel testo come livello: spenta solo con altri livelli accesi; nell'indirizzo «copresenza=0» */
  copresenza?: boolean
  /** pesi dei livelli accesi diversi da 1 (modalità avanzata); nell'indirizzo «pesi=copresenza:0.5,parentela:2» */
  pesi?: Record<string, number>
  /** il tipo a cui è ristretto un livello acceso, con i più specifici (REQ-MOD-05); nell'indirizzo
   *  «relazioni=parentela:consanguineo-di» */
  relazioni?: Record<string, string>
  /** quanto durano i legami (REQ-RET-10), solo ciò che cambia: «durate=fedele-di:interazione» o «durate=nessuna» */
  durate?: DurateScelte
  /** 2: un'interazione vale anche nell'anno seguente; nell'indirizzo «interazioni=2» */
  interazioni?: number
  /** solo i legami attivi, o le sole parentele; nell'indirizzo «legami=potenziali» */
  legami?: LegamiGuardati
  /** senza chi compare negli atti per la sua funzione (REQ-RET-13); nell'indirizzo «ufficio=senza» */
  ufficio?: boolean
  /** presenze riconosciute da tenere, e persone da togliere anche se le regole non le riconoscono */
  ufficioTieni?: number[]; ufficioTogli?: number[]
}
/** Nodi mostrati per impostazione: oltre, la rete si riduce ai più legati (REQ-NF-06). */
export const LIMITE_NODI = 1500
export const LIMITI_NODI = [500, 1500, 3000, 5000] as const
export const REGOLE_DURATA: RegolaDurata[] = ['interazione', 'fino-alla-fine', 'tutta-la-vita']
export const EMPTY_QUERY: ExploreQuery = {
  fonti: [], portale: '', tipo_fonte: '', raccolta: '', tipi: ['person'], unita: 'sentence', inferenze: false,
  dal: null, al: null, persone: [], raggio: 1, personale: false, ereditate: false, vita: '', livelli: [], copresenza: true, pesi: {}, relazioni: {},
  durate: {}, interazioni: 1, legami: '', ufficio: false, ufficioTieni: [], ufficioTogli: [],
}
/** Il livello della co-presenza nel testo, accanto a quelli delle relazioni (REQ-ANA-15). */
export const COPRESENZA = 'copresenza'
/** Peso massimo di un livello nella combinazione lineare. */
export const PESO_MASSIMO = 10
export interface ScopeOptions {
  tipi_fonte: { valore: string; nome: string; edizioni: number }[]
  portali: { nome: string; edizioni: { id: number; titolo: string; tipo: string }[] }[]
  raccolte: { slug: string; nome: string; edizioni: number }[]
  /** gruppi di fonti (REQ-UI-27): si aggiungono tutte insieme */
  gruppi?: { id: number; nome: string; edizioni: number[] }[]
}
export interface Exploration {
  params: NetworkParams & { filtri: Record<string, unknown> }
  stats: Record<string, number>; sha256: string
  measures: Record<string, Record<string, number>>
  nodes: [number, string, number, string, number][]
  edges: [number, number, number][]
  disponibili: {
    anni: { min: number; max: number } | null
    /** anni coperti contando anche le date ereditate dalla fonte o dalla raccolta */
    anni_con_ereditate?: { min: number; max: number } | null
    documenti: { totale: number; datati: number; non_datati: number; date_ereditate?: RiepilogoDate }
    /** «ereditati»: documenti senza data propria, con la data della fonte o della raccolta (non sommati ai datati) */
    linea_del_tempo: { anno: number; documenti: number; ereditati?: number }[]
    tipi: Record<string, number>
    menzioni: { totali: number; inferite: number }
    persone: { id: number; label: string; menzioni: number }[]
    persone_totali: number
    /** quante persone dell'ambito hanno nascita, morte o floruit letti dagli archivi esterni */
    persone_con_date_di_vita?: number
    edizioni: { id: number; titolo: string; portale: string; tipo: string; versione: number; etichetta: string }[]
  }
  esclusi: { documenti_non_datati: number; documenti_fuori_periodo: number; periodo: boolean }
  /** rete ridotta ai nodi più legati: misure calcolate sulla rete mostrata (REQ-NF-06) */
  ridotta?: { nodi_totali: number; archi_totali: number; nodi: number; archi: number; limite: number; criterio: string; forza_minima: number } | null
  /** risultato letto dalla cache: stessi dati, stessa combinazione */
  dalla_cache?: boolean
  /** quanto della rete poggia su date ereditate (REQ-ARR-26) */
  date?: { modo: 'proprie' | 'ereditate'; documenti_con_data_ereditata: number; origini: Record<string, number>; quota_peso_ereditato: number }
  /** date di vita delle persone mostrate e, con «solo persone in vita», chi è uscito (REQ-ANA-35) */
  vita?: RiepilogoVita
  persona: { id: number; label: string; nella_rete: boolean } | null
  persone?: { id: number; label: string; nella_rete: boolean }[]
  persona_nel_tempo: { anno: number; menzioni: number; menzioni_ereditate?: number }[]
  luoghi: { id: number; label: string; lat: number; lon: number; weight: number }[]
  /** legami persona–luogo diversi dalla co-presenza: uffici, signorie, origine, presenze (REQ-ARR-23) */
  legami_luoghi?: LegamiLuoghi
  vista?: { tipo: 'comune' | 'personale'; decisioni: number; impronta: string | null }
  /** livelli accesi, quelli disponibili nell'ambito (con il motivo se spenti) e avvertenze (REQ-ANA-15) */
  livelli?: StatoLivelli
  /** con livelli accesi: gli archi che hanno relazioni dichiarate, con peso per livello, tipi, origini e certezza */
  strati?: { archi: ArcoStrati[]; totale: number }
  /** quanto durano i legami, e chi il periodo lascia fuori (REQ-RET-10) */
  durate?: StatoDurate
  /** con «senza presenze d'ufficio»: chi è stato tolto, chi è rimasto e perché (REQ-RET-13) */
  ufficio?: { attivo: boolean; persone: PresenzaUfficio[] }
}
/** Chi compare negli atti per la sua funzione, con i numeri che lo dicono (docs/presenze-ufficio.md). */
export interface PresenzaUfficio {
  id: number; label: string
  /** ruolo negli atti, autore di molti atti, titolo, sola frequenza, o scelta di chi guarda. Un codice: non si chiama
   *  «motivo» perché quel campo, nelle altre lingue, si traduce (src/lingue/server.ts) */
  segno: 'ruolo' | 'autore' | 'titolo' | 'frequenza' | 'mano'
  ruolo: string; atti: number; con_ruolo: number
  /** l'edizione in cui è nominata più spesso: in quanti documenti e su quanti */
  edizione: string; documenti: number; su: number; quota: number; nominata: number
  /** con il comando acceso: tolta, tenuta a mano, o rimasta perché la rete è intorno a lei */
  stato: 'tolta' | 'tenuta' | 'scelta'
}
export interface RiepilogoUfficio { nodi: number; legami: number; senza_legami: number; densita: number; componenti: number; principale: number }
interface PostoUfficio { legami: number; posto: number | null; ponte: number | null }
export interface RigaUfficio { id: number; label: string; tolta: boolean; con: PostoUfficio; senza: PostoUfficio | null }
/** Le presenze d'ufficio dell'ambito e la stessa rete con e senza di loro. */
export interface ConfrontoUfficio {
  persone: PresenzaUfficio[]; edizioni: number; narrative: number
  soglie: { atti_minimi: number; quota_ruolo: number; quota_titolo: number; quota_insieme: number; quota_frequenza: number; documenti_minimi: number }
  confronto: { con: RiepilogoUfficio; senza: RiepilogoUfficio; soli: number; stima: boolean; persone: RigaUfficio[]; entrano: RigaUfficio[] } | null
}
/** Un fondo di provenienza: registro perduto o archivio dichiarati dall'edizione, altrimenti l'edizione stessa. */
export interface FondoAtti { nome: string; origine: 'registro' | 'archivio' | 'edizione'; atti: number; quota: number; quota_legami: number }
interface RetePerPeriodo {
  atti: number; persone_per_atto: number; tipi: Record<string, number>; fondi: FondoAtti[]
  nodi: number; legami: number; primi: { id: number; label: string; grado: number }[]
}
export interface PeriodoDocumentato extends RetePerPeriodo { dal: number; al: number; anni: number }
/** Quanto cambiano documentazione e rete tra due periodi, da 0 a 1 per voce, con l'esito. */
export interface ConfrontoPeriodi {
  documentazione: Record<string, number>; rete: Record<string, number>
  esito: 'pochi_atti' | 'stabile' | 'documentazione' | 'entrambe' | 'rete'
}
/** La documentazione accanto alla rete (REQ-CMP-13) e la dipendenza dal fondo principale (REQ-QUA-10). */
export interface Documentazione {
  insieme: RetePerPeriodo; periodi: PeriodoDocumentato[]; confronti: ConfrontoPeriodi[]
  concentrazione: {
    fondo: FondoAtti; fondi: number; quota_legami: number; nido: boolean
    persone: { id: number; label: string; posto: number; grado: number; fondo: Pick<FondoAtti, 'nome' | 'origine'>; quota: number; posto_senza: number | null; grado_senza: number; dipende: boolean }[]
    senza: { nodi: number; legami: number; primi: { id: number; label: string; grado: number }[] }
  } | null
  non_datati: number; senza_archivio: number; soglie: { nido: number; simile: number; minimo_atti: number }
}
export interface LivelloDisponibile { codice: string; etichetta: string; coppie: number; acceso: boolean; motivo: string | null; tipi?: TipoContato[] }
/** Un tipo di relazione in gerarchia, dopo il suo padre, con le coppie distinte che comprende (REQ-MOD-05). */
export interface TipoContato { codice: string; etichetta: string; padre: string | null; profondita: number; generale: boolean; coppie: number }
export interface StatoLivelli {
  accesi: string[]; copresenza: boolean; pesi: Record<string, number>; relazioni?: Record<string, string>; disponibili: LivelloDisponibile[]; avvertenze: string[]
}
/** Un arco con relazioni: peso per livello (co-presenza compresa), tipi, origini, certezze, almeno una non inferita. */
export interface ArcoStrati {
  a: number; b: number; strati: Record<string, number>; tipi: string[]; origini: Record<string, number>; certezze: string[]; validato: boolean
  /** da quando a quando valgono le relazioni; una parentela senza altro è un legame potenziale (REQ-RET-10) */
  durate?: DurataLegame[]; potenziale?: boolean
}
/** I passi in cui due schede sono citate nella stessa unità: le prove della co-presenza (REQ-ANA-17). */
export interface PassiInsieme {
  a: number; b: number; unita: string; totale: number
  passi: { segmento: number; testo: string; documento: string; documento_id: number; versione: number; fonte: string }[]
}

/** Anni estremi di una data; null dove è aperta («dopo il 1267»). */
export type IntervalloAnni = [number | null, number | null]
/** Estremi della vita (anni compresi): da/a sono i più larghi che le date permettono; gli intervalli sono quelli letti. */
export interface DateVita { da: number; a: number; nascita: IntervalloAnni | null; morte: IntervalloAnni | null; floruit: IntervalloAnni | null
  /** gli archivi da cui vengono le date usate (REQ-ARR-35) */
  archivi?: string[] }
export interface RiepilogoVita {
  modo: ModoVita | null; durata_massima: number
  date: Record<string, DateVita>
  /** persone mostrate senza date di vita */
  senza_date: number
  tolte?: ({ id: number; label: string; menzioni: number } & DateVita)[]
  tolte_totale?: number; tolte_in_parte?: number; tolte_senza_date?: number
}

/** Documenti per origine della data (segmento, documento, fonte, raccolta, nessuna) e ampiezza media delle ereditate. */
export interface RiepilogoDate { origini: Record<string, number>; ampiezza_media_ereditate_anni: number | null }
/** Data di un documento: propria o ereditata, con il livello da cui viene (REQ-ARR-26). */
export interface Datazione { da: string; a: string; origine: 'segmento' | 'documento' | 'fonte' | 'raccolta'; ereditata: boolean; nota: string }

/** Forma canonica dei parametri: solo i valori diversi da quelli predefiniti, in ordine fisso. */
export function exploreParams(q: ExploreQuery): Record<string, string> {
  const out: Record<string, string> = {}
  if (q.fonti.length) out.fonti = [...q.fonti].sort((a, b) => a - b).join(',')
  if (q.portale) out.portale = q.portale
  if (q.tipo_fonte) out.tipo_fonte = q.tipo_fonte
  if (q.raccolta) out.raccolta = q.raccolta
  const tipi = [...q.tipi].sort().join(',')
  if (tipi && tipi !== 'person') out.tipi = tipi
  if (q.unita && q.unita !== 'sentence') out.unita = q.unita
  if (q.inferenze) out.inferenze = '1'
  if (q.dal !== null) out.dal = String(q.dal)
  if (q.al !== null) out.al = String(q.al)
  if (q.persone.length) {
    out.persona = [...new Set(q.persone)].sort((a, b) => a - b).join(',')
    if (q.raggio !== 1) out.raggio = String(q.raggio)
  }
  if (q.personale) out.vista = 'personale'
  // conta solo con un periodo: senza, la rete è la stessa e la combinazione non deve cambiare chiave
  if (q.ereditate && (q.dal !== null || q.al !== null)) out.date = 'ereditate'
  if (q.vita) out.vita = q.vita
  if (q.dal !== null || q.al !== null) {                 // la durata conta solo con un periodo
    if (q.interazioni === 2) out.interazioni = '2'
    const durate = q.durate === 'nessuna' ? q.durate
      : Object.entries(q.durate ?? {}).sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => `${k}:${v}`).join(',')
    if (durate) out.durate = durate
  }
  if (q.edizioniSeparate) out.concordanze = 'separate'
  if (q.ufficio) {
    out.ufficio = 'senza'
    const numeri = (x?: number[]) => [...new Set(x ?? [])].sort((a, b) => a - b).join(',')
    if (q.ufficioTieni?.length) out.ufficio_tieni = numeri(q.ufficioTieni)
    if (q.ufficioTogli?.length) out.ufficio_togli = numeri(q.ufficioTogli)
  }
  if (q.limite && q.limite !== LIMITE_NODI) out.limite = String(q.limite)
  const livelli = [...new Set(q.livelli ?? [])].filter(l => l && l !== COPRESENZA).sort()
  if (livelli.length) {
    out.livelli = livelli.join(',')
    const copresenza = q.copresenza !== false
    if (!copresenza) out.copresenza = '0'
    // solo i pesi dei livelli accesi diversi da 1: stessa rete, stesso indirizzo
    const pesi = Object.entries(q.pesi ?? {})
      .filter(([k, v]) => (livelli.includes(k) || (k === COPRESENZA && copresenza)) && v > 0 && v !== 1)
      .sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => `${k}:${Math.min(v, PESO_MASSIMO)}`)
    if (pesi.length) out.pesi = pesi.join(',')
    const relazioni = Object.entries(q.relazioni ?? {}).filter(([k, v]) => livelli.includes(k) && v)
      .sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => `${k}:${v}`)
    if (relazioni.length) out.relazioni = relazioni.join(',')
    if (q.legami) out.legami = q.legami
  }
  return Object.fromEntries(Object.entries(out).sort(([a], [b]) => a.localeCompare(b)))
}

export function parseExplore(raw: Record<string, unknown>): ExploreQuery {
  const str = (k: string) => (Array.isArray(raw[k]) ? raw[k][0] : raw[k]) as string | undefined
  const num = (k: string) => { const v = str(k); return v !== undefined && v !== '' && !isNaN(Number(v)) ? Number(v) : null }
  const numeri = (k: string) => [...new Set((str(k) ?? '').split(',').filter(Boolean).map(Number).filter(n => !isNaN(n)))]
  let dal = num('dal'), al = num('al')
  if (dal !== null && al !== null && dal > al) [dal, al] = [al, dal]        // come il server: un periodo al contrario si raddrizza
  return {
    fonti: (str('fonti') ?? '').split(',').filter(Boolean).map(Number).filter(n => !isNaN(n)),
    portale: str('portale') ?? '', tipo_fonte: str('tipo_fonte') ?? '', raccolta: str('raccolta') ?? '',
    tipi: (str('tipi') ?? 'person').split(',').filter(Boolean), unita: str('unita') || 'sentence',
    inferenze: ['1', 'true'].includes(str('inferenze') ?? ''),
    dal, al, raggio: num('raggio') ?? 1,
    persone: numeri('persona'),
    ufficio: str('ufficio') === 'senza', ufficioTieni: numeri('ufficio_tieni'), ufficioTogli: numeri('ufficio_togli'),
    personale: str('vista') === 'personale', ereditate: str('date') === 'ereditate',
    vita: (['possibili', 'note'] as const).find(v => v === str('vita')) ?? '',
    ...(str('concordanze') === 'separate' ? { edizioniSeparate: true } : {}),
    ...(num('limite') ? { limite: num('limite')! } : {}),
    livelli: [...new Set((str('livelli') ?? '').split(',').map(x => x.trim()).filter(x => x && x !== COPRESENZA))],
    copresenza: str('copresenza') !== '0' && !(str('legami') === 'potenziali' && str('livelli')),
    durate: str('durate') === 'nessuna' ? 'nessuna' : Object.fromEntries((str('durate') ?? '').split(',').map(x => x.split(':').map(y => y.trim()))
      .filter(([k, v]) => k && (REGOLE_DURATA as string[]).includes(v))) as Record<string, RegolaDurata>,
    interazioni: num('interazioni') === 2 ? 2 : 1,
    legami: str('livelli') ? (['attivi', 'potenziali'] as const).find(v => v === str('legami')) ?? '' : '',
    pesi: Object.fromEntries((str('pesi') ?? '').split(',').map(x => x.split(':'))
      .filter(([k, v]) => k && v !== undefined && Number(v) > 0).map(([k, v]) => [k.trim(), Number(v)])),
    relazioni: Object.fromEntries((str('relazioni') ?? '').split(',').map(x => x.split(':').map(y => y.trim()))
      .filter(([k, v]) => k && v)),
  }
}

/** Chiave della combinazione: «k=v&…» canonico; i file della versione dimostrativa ne usano l'hash FNV-1a. */
export function exploreKey(params: Record<string, string>): string {
  return Object.entries(params).sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => `${k}=${v}`).join('&')
}
export function fnv1a(text: string): string {
  let h = 0x811c9dc5
  for (const byte of new TextEncoder().encode(text)) { h ^= byte; h = Math.imul(h, 0x01000193) >>> 0 }
  return h.toString(16).padStart(8, '0')
}
/** Nella versione dimostrativa una combinazione non precalcolata non ha risposta. */
export class NotPrecomputed extends Error {}

/** Un tipo di legame persona–luogo, con il suo significato scritto (REQ-UI-15). */
export interface TipoLegameLuogo { codice: string; etichetta: string; significato: string; origine: 'fonte' | 'esterno'; coppie: number }
/** [persona, luogo, tipo, attestazioni, convalidate, prove (f… fattoidi, e… dati esterni)] */
export type LegameLuogo = [number, number, string, number, number, string[]]
export interface LegamiLuoghi {
  tipi: TipoLegameLuogo[]; legami: LegameLuogo[]; totale: number
  luoghi: { id: number; label: string; lat: number; lon: number }[]; senza_coordinate: number; fuori: Record<string, number>
  /** nomi delle persone dei legami, che possono non essere nel grafo */
  persone: Record<string, string>
}
/** L'edizione che si legge: titolo, curatori, provenienza e licenza accompagnano sempre il testo (REQ-NF-23). */
export interface FonteDelTesto { titolo: string; curatori: string; portale: string; indirizzo: string; licenza: string; versione: string; redazione?: TreDate['redazione'] }
export interface TextPage { version: number; documents: TextDocument[]; totale_documenti: number; pagina: number; pagine: number; fonte?: FonteDelTesto }
export interface DocIndexEntry { id: number; xml_id: string; title: string; date_not_before: string | null; date_not_after: string | null; pagina: number }

export interface Mention { id?: number; start: number; end: number; surface: string; entity: number; kind: string; label: string; provenance: string; cert: string; resp?: string }
/** Un altro documento legato da una concordanza (REQ-VAL-32), come lo dà il Lettore. */
export interface Gemello {
  id: number; relazione: string; relazione_etichetta: string; stato: 'proposta' | 'accettata'; origine: 'tavola' | 'proposta'
  tavola: string; documento: number; versione: number; titolo: string; fonte: string
}
export interface TextDocument { id: number; xml_id: string; title: string; date_not_before?: string | null; date_not_after?: string | null; date_cert?: string; doc_type?: string; datazione?: Datazione | null; concordanze?: Gemello[]; atto?: Atto | null; segments: { id: number; index: number; paragraph: number; text: string; mentions: Mention[]; data?: DataConCertezza }[] }
export interface Project {
  name: string; author: string; email: string; orcid: string; license: string
  plugins: { tipo: string; nome: string; versione: string; descrizione: string; riferimenti: string[] }[]
}

/** Il cookie CSRF, che il server imposta con la lettura della sessione; vuoto se manca. */
export function csrf(): string {
  return document.cookie.split('; ').find(c => c.startsWith('csrftoken='))?.split('=')[1] ?? ''
}

// Versione dimostrativa: l'interfaccia compilata con VITE_STATIC=1 legge un'istantanea in JSON
// (comando `manage.py esporta_demo`) al posto dell'API, e non permette modifiche.
export const STATIC = import.meta.env.VITE_STATIC === '1'
const cache = new Map<string, Promise<unknown>>()

function load<T>(file: string): Promise<T> {
  if (!cache.has(file)) {
    cache.set(file, fetch(`${import.meta.env.BASE_URL}demo/${file}`).then(r => {
      if (!r.ok) throw new Error(`${r.status} – demo/${file}`)
      return r.json()
    }))
  }
  return cache.get(file) as Promise<T>
}

const asPage = <T>(results: T[]): Page<T> => ({ count: results.length, next: null, previous: null, results })

/** Revisione nella versione dimostrativa (REQ-UI-34): filtri, ordine e pagine come li fa il server. */
export function revisioneStatica(tutte: ElencoRevisione, params: Record<string, string | number | undefined>): ElencoRevisione {
  const stato = String(params.stato || 'attive')
  const attiva = (e: EdizioneRevisione) => e.stato === 'in uso' || e.stato === 'trattenuta'
  const scegli: Record<string, (e: EdizioneRevisione) => boolean> = {
    attive: attiva, trattenute: e => e.stato === 'trattenuta', tutte: () => true,
    da_rivedere: e => attiva(e) && e.anomalie.da_rivedere > 0, segnalate: e => attiva(e) && (e.anomalie.segnalate ?? 0) > 0,
  }
  const testo = String(params.q ?? '').toLowerCase()
  const scelte = tutte.results
    .filter(scegli[stato] ?? attiva)
    .filter(e => !testo || [e.fonte, e.portale, e.versione].some(x => (x ?? '').toLowerCase().includes(testo)))
    .filter(e => !params.gruppo || String(e.gruppo?.id) === String(params.gruppo))
    .sort((a, b) => Number(attiva(b)) - Number(attiva(a))
      || b.anomalie.da_rivedere - a.anomalie.da_rivedere || (b.anomalie.segnalate ?? 0) - (a.anomalie.segnalate ?? 0)
      || a.fonte.localeCompare(b.fonte, 'it'))
  const n = 10
  const pagine = Math.max(1, Math.ceil(scelte.length / n))
  const pagina = Math.min(Math.max(1, Number(params.pagina) || 1), pagine)
  return { ...tutte, count: scelte.length, pagina, pagine, results: scelte.slice((pagina - 1) * n, pagina * n) }
}

async function staticGet(path: string, params: Record<string, string | number | undefined>): Promise<unknown> {
  const parts = path.replace(/\/$/, '').split('/')
  const [res, id, sub] = parts
  const filters = Object.entries(params).filter(([, v]) => v !== undefined && v !== '')
  if (res === 'progetto') return load('progetto.json')
  if (res === 'moduli' && !id) return load('moduli.json')                 // pannello «Moduli» (REQ-UI-30)
  if (res === 'esplora') {
    if (id === 'ambito') return load('esplora-ambito.json')
    if (id === 'indice') return load('esplora-indice.json')
    const key = exploreKey(Object.fromEntries(filters.map(([k, v]) => [k, String(v)])))
    const index = await load<{ k: string; l: string }[]>('esplora-indice.json')
    if (!index.some(e => e.k === key)) throw new NotPrecomputed(key)
    const hash = fnv1a(key)                               // 16 file, per prima cifra dell'hash
    return (await load<Record<string, unknown>>(`esplora/${hash[0]}.json`))[hash]
  }
  if (res === 'fonti' && id === 'versioni-in-uso') return load('versioni-in-uso.json')
  if (res === 'fonti' && id === 'panoramica') return load('fonti-panoramica.json')
  if (res === 'versioni' && id === 'revisione') return revisioneStatica(await load<ElencoRevisione>('revisione-edizioni.json'), params)
  if (res === 'versioni' && sub === 'revisione') {
    const e = (await load<ElencoRevisione>('revisione-edizioni.json')).results.find(x => String(x.id) === id)
    if (!e) throw new Error(`404 – ${path}`)
    return e
  }
  if (res === 'anomalie' && (!id || id === 'gruppi')) {    // come il server: «in_uso», regole e ricerca nel testo
    const tutte = await load<Anomaly[]>('anomalie.json')
    const q = Object.fromEntries(filters.map(([k, v]) => [k, String(v)]))
    const testo = (q.q ?? '').toLowerCase()
    const regole = q.regole ? q.regole.split(',') : null
    const scelte = tutte.filter(a => (!q.version || String(a.version) === q.version)
      && (!q.severity || a.severity === q.severity) && (!q.decision_status || a.decision_status === q.decision_status)
      && (!q.attiva || String(a.attiva) === q.attiva) && (!q.segnalate || !!a.segnalazioni?.length)
      && (!q.rule || a.rule === q.rule) && (!regole || regole.includes(a.rule))
      && (!testo || [a.message, a.target, a.rule].some(x => (x ?? '').toLowerCase().includes(testo))))
    if (!id) return asPage(scelte)
    const gruppi = new Map<string, { rule: string; severity: string; n: number; da_rivedere: number; edizioni: Set<number>; esempio: string }>()
    for (const a of scelte) {
      const k = `${a.rule}|${a.severity}`
      const g = gruppi.get(k) ?? { rule: a.rule, severity: a.severity, n: 0, da_rivedere: 0, edizioni: new Set<number>(), esempio: a.message }
      g.n += 1
      if (a.decision_status === 'automatica, non rivista') g.da_rivedere += 1
      if (a.version) g.edizioni.add(a.version)
      if (a.message < g.esempio) g.esempio = a.message
      gruppi.set(k, g)
    }
    return { count: scelte.length, results: [...gruppi.values()].map(g => ({ ...g, edizioni: g.edizioni.size }))
      .sort((x, y) => y.n - x.n || x.rule.localeCompare(y.rule)) }
  }
  if (res === 'versioni' && sub === 'indice') return load(`indice-${id}.json`)
  if (res === 'versioni' && sub === 'statistiche') return load(`statistiche-${id}.json`)
  if (res === 'versioni' && sub === 'testo') {
    const q = Object.fromEntries(filters.map(([k, v]) => [k, String(v)]))
    let page = Number(q.pagina || 1)
    if (q.documento) {
      const index = await load<{ documents: { id: number; pagina: number }[] }>(`indice-${id}.json`)
      const hit = index.documents.find(d => String(d.id) === q.documento)
      if (!hit) throw new Error(`404 – documento ${q.documento}`)
      page = hit.pagina
    }
    return load(`testo-${id}-${page}.json`)
  }
  if (res === 'reti' && id) return load(`rete-${id}.json`)
  if (res === 'entita' && sub === 'presenze') return { archivio: 'regesta-imperii', presenze: [], tappe: [] }   // dati non ridistribuibili
  if (res === 'entita' && sub === 'esterni') {                // non esportati nella dimostrativa
    const all = await load<Record<string, unknown[]>>('esterni.json').catch(() => ({} as Record<string, unknown[]>))
    return all[id] ?? []
  }
  if (res === 'entita' && sub === 'menzioni') {
    const all = await load<Record<string, Menzione[]>>('menzioni.json')
    const q = Object.fromEntries(filters.map(([k, v]) => [k, String(v)]))
    const scelte = (all[id] ?? []).filter(m => (!q.fonte || String(m.fonte_id) === q.fonte) && (!q.forma || m.surface === q.forma))
    return paginaSchede(scelte as never[], Number(q.page || 1))
  }
  if (res === 'entita' && (sub === 'profilo' || sub === 'linea')) {
    const cartella = sub === 'linea' ? 'linee' : 'profili'
    const parte = await load<Record<string, unknown>>(`${cartella}/${(Number(id) % 16).toString(16)}.json`).catch(() => ({} as Record<string, unknown>))
    if (!parte[id]) throw new Error(`404 – ${path}`)
    return parte[id]
  }
  if (res === 'entita' && !id) {                             // elenco e faccette: si filtra qui, come fa il server
    const tutte = await load<Entity[]>('entita.json')
    const f = Object.fromEntries(filters.map(([k, v]) => [k, String(v)])) as FiltriSchede & { page?: string }
    return paginaSchede(ordinaSchede(filtraSchede(tutte, f), f.ordine), Number(f.page || 1))
  }
  if (res === 'entita' && id === 'faccette') {
    const tutte = await load<Entity[]>('entita.json')
    return faccetteSchede(tutte, Object.fromEntries(filters.map(([k, v]) => [k, String(v)])) as FiltriSchede)
  }
  const list = await load<Record<string, unknown>[]>(`${res}.json`)
  if (id) {
    const item = list.find(x => String(x.id) === id)
    if (!item) throw new Error(`404 – ${path}`)
    return item
  }
  return asPage(list.filter(x => filters.every(([k, v]) =>
    k === 'q' ? String(x.label ?? '').toLowerCase().includes(String(v).toLowerCase()) : String(x[k]) === String(v))))
}

/** Risposta d'errore dell'API, con il codice HTTP (per esempio 429: troppi tentativi). */
export class ErroreApi extends Error {
  constructor(public status: number, messaggio: string, public dati: Record<string, unknown> = {}) { super(tr(messaggio)) }
}

/** L'API ha risposto 401: serve l'accesso (portale riservato o sessione scaduta). */
export class NonAutenticato extends Error {
  constructor() { super(tr('Serve l\'accesso al portale.')) }
}

/** Chiamata quando l'API risponde 401; il router la imposta per aprire la pagina di accesso. */
export let suNonAutenticato: () => void = () => {}
export function quandoNonAutenticato(fn: () => void) { suNonAutenticato = fn }

function controlla401(res: Response) {
  if (res.status === 401) {
    suNonAutenticato()
    throw new NonAutenticato()
  }
}

export async function get<T>(path: string, params: Record<string, string | number | undefined> = {}): Promise<T> {
  if (STATIC) return staticGet(path, params) as Promise<T>
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== '') qs.set(k, String(v))
  const url = `/api/${path}${qs.size ? `?${qs}` : ''}`
  const res = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
  controlla401(res)
  if (!res.ok) {                                             // se il server spiega il motivo, si mostra quello
    const dati = await Promise.resolve().then(() => res.json()).catch(() => null) as { errore?: unknown } | null
    throw new Error(typeof dati?.errore === 'string' ? traduciTesto(dati.errore) : `${res.status} ${res.statusText} – ${url}`)
  }
  // il server risponde in italiano: nelle altre lingue si traducono qui le parole fisse (REQ-UI-57)
  return LINGUA === 'it' ? res.json() as Promise<T> : traduciRisposta(await res.json()) as T
}

export async function post<T>(path: string, body: unknown): Promise<T> {
  if (STATIC) throw new Error('Nella versione dimostrativa le modifiche sono disattivate.')
  const modulo = body instanceof FormData                    // con un file: multipart, il browser mette il confine
  const res = await fetch(`/api/${path}`, {
    method: 'POST', credentials: 'same-origin',
    headers: { ...(modulo ? {} : { 'Content-Type': 'application/json' }), Accept: 'application/json', 'X-CSRFToken': csrf() },
    body: modulo ? body : JSON.stringify(body),
  })
  if (!path.startsWith('sessione/')) controlla401(res)
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new ErroreApi(res.status, (data as { errore?: string; detail?: string }).errore ?? (data as { detail?: string }).detail ?? `${res.status}`, data as Record<string, unknown>)
  return data as T
}

/** Le correzioni decise su un'edizione, per i suoi curatori (REQ-ARR-06) */
export interface RiepilogoCorrezioni {
  totale: number
  /** decisioni in conflitto con la fonte aggiornata: non escono finché non si scioglie */
  in_conflitto: number
  inviate_a_textor: number
  per_tipo: { tipo: string; nome: string; n: number }[]
}

/** Una rete da scaricare (REQ-ESP-01): la vista di Esplora com'è, o una rete salvata, con ciò che i filtri lasciano sul disegno. */
export interface RichiestaRete {
  formato: string
  parametri?: Record<string, string>
  rete?: number
  impronta?: string
  /** i nodi disegnati; senza, tutti */
  nodi?: number[]
  peso_minimo?: number
  ponte?: Record<string, number>
}
/** Un file scritto dal server, con il nome che il server gli dà. */
export async function scaricaFile(path: string, body: unknown): Promise<{ dati: Blob; nome: string }> {
  if (STATIC) throw new Error('Nella versione dimostrativa non si scarica.')
  const res = await fetch(`/api/${path}`, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf() }, body: JSON.stringify(body),
  })
  controlla401(res)
  if (!res.ok) {
    const dati = await res.json().catch(() => ({})) as { errore?: string }
    // 403 senza un motivo del server: la sessione è scaduta mentre la pagina era aperta
    throw new ErroreApi(res.status, dati.errore ? traduciTesto(dati.errore) : res.status === 403 ? 'Per scaricare la rete serve un account.' : `${res.status}`)
  }
  return { dati: await res.blob(), nome: res.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/)?.[1] ?? 'rete' }
}

export async function modifica<T>(path: string, body: unknown): Promise<T> {
  if (STATIC) throw new Error('Nella versione dimostrativa le modifiche sono disattivate.')
  const res = await fetch(`/api/${path}`, {
    method: 'PATCH', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'X-CSRFToken': csrf() }, body: JSON.stringify(body),
  })
  controlla401(res)
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new ErroreApi(res.status, (data as { errore?: string; detail?: string }).errore ?? (data as { detail?: string }).detail ?? `${res.status}`, data as Record<string, unknown>)
  return data as T
}

export async function elimina(path: string): Promise<void> {
  if (STATIC) throw new Error('Nella versione dimostrativa le modifiche sono disattivate.')
  const res = await fetch(`/api/${path}`, {
    method: 'DELETE', credentials: 'same-origin', headers: { Accept: 'application/json', 'X-CSRFToken': csrf() },
  })
  controlla401(res)
  if (!res.ok) {
    const data = await res.json().catch(() => ({})) as { detail?: string }
    throw new ErroreApi(res.status, data.detail ?? `${res.status}`)
  }
}

// ------------------------------------------------------------------ decisioni personali sulle schede (REQ-MOD-08…10)
export type TipoDecisione = 'unisci' | 'separa' | 'escludi' | 'includi'
export interface SchedaBreve { id: number; label: string; kind: string }

/** Intervallo di anni letto da Wikidata, con precisione e calendario dichiarati. */
export interface TempoEsterno { da: number; a: number; precisione: string; data: string | null; calendario: string; testo: string }

/** Dato letto da un archivio esterno (Wikidata), distinto dalle fonti (REQ-ARR-20, 21). */
/** Un luogo trovato su GeoNames cercandone il nome, con le prove della scelta (REQ-ARR-16). */
export interface LuogoGeonames {
  lat: number; lon: number; codice: string; nome_cercato: string; certezza: 'medium' | 'low'; distanza_km: number
  contesto: 'passo' | 'documento'; luoghi_vicini: number; vicini: string[]; altri: { id: string; etichetta: string }[]
}
export interface DatoEsterno {
  id: number; entita: number; entita_scheda: SchedaBreve; archivio: string; elemento: string; revisione: number | null
  letto_il: string; proprieta: string; tipo: 'nascita' | 'morte' | 'floruit' | 'carica' | 'evento' | 'parentela' | 'presenza' | 'luogo' | 'identificativo'
  rapporto: string; oggetto_qid: string; oggetto: number | null; oggetto_scheda: SchedaBreve | null; etichetta: string
  anno_da: number | null; anno_a: number | null; tempo: { tempo?: TempoEsterno; inizio?: TempoEsterno; fine?: TempoEsterno } & Partial<LuogoGeonames>
  rango: string; riferimenti: number; stato: 'informativo' | 'proposta' | 'accettato' | 'rifiutato'
  motivazione: string; decisa_da: string | null; decisa_il: string | null
  /** la data che si usa, dove la danno più archivi (REQ-ARR-35); null se la dà uno solo */
  prevale?: boolean | null
  /** che cosa sa già il portale, da leggere prima di decidere una proposta (REQ-ARR-21) */
  avvisi?: string[]
}
/** Il sovrano in un luogo in certi giorni, dal luogo di emissione di un regesto dei Regesta Imperii (REQ-ARR-23). */
export interface Presenza {
  id: number; regesto: string; luogo: string; scheda_luogo: number | null; scheda_luogo_nome: string
  stato: 'informativo' | 'accettato' | 'rifiutato'; da: string; a: string
  precisione: 'giorno' | 'mese' | 'anno' | 'intervallo'; lat: number; lon: number; geonames: string; url: string
  collegamento: { metodo: 'geonames' | 'nome e distanza' | 'vicinanza'; distanza_km: number | null } | null
  incompatibile_con: string[] | null
}
/** Presenze consecutive nello stesso luogo (REQ-ANA-24). */
export interface Tappa {
  luogo: string; lat: number; lon: number; geonames: string; da: string; a: string; regesti: string[]; incerta: boolean
  scheda_luogo: number | null; scheda_luogo_nome: string
}
export interface Presenze { archivio: string; presenze: Presenza[]; tappe: Tappa[] }
/** Modulo di arricchimento avviabile dal pannello (REQ-ARR-25). */
export interface ModuloArricchimento {
  nome: string; titolo: string; descrizione: string; file: string; avviso: string; documentazione: string
  versione: string; riferimenti: string[]
  /** su che cosa lavora, che cosa fa in una riga, che cosa ne esce (REQ-UI-45) */
  gruppo?: string; breve?: string; produce?: string; ultimo?: Arricchimento | null
  parametri: { nome: string; tipo: 'anno' | 'si/no' | 'fonte'; etichetta: string; predefinito: number | boolean | null }[]
}
/** L'ordine degli archivi esterni per le date di vita (REQ-ARR-35): il primo che dà la data vale. */
export interface GerarchiaArchivi {
  archivi: { archivio: string; nome: string; persone: number }[]; discordi: number; predefinito: string[]
  aggiornata_da: string | null; aggiornata_il: string | null
}
/** Un'esecuzione di un modulo, con chi l'ha avviata e com'è andata. */
export interface Arricchimento {
  id: number; modulo: string; parametri: Record<string, unknown>; nome_file: string
  stato: 'in coda' | 'in corso' | 'finito' | 'errore' | 'interrotto'; esito: Record<string, unknown>; errore: string
  avviato_da: string | null; creato_il: string; iniziato_il: string | null; finito_il: string | null
  avanzamento?: Avanzamento | null
}
export interface Avviso { codice: string; livello: 'alto' | 'medio' | 'info'; messaggio: string; valore: unknown }
export interface Decisione {
  id: number; entita: number; entita_scheda: SchedaBreve; tipo: TipoDecisione
  bersaglio: number | null; bersaglio_scheda: SchedaBreve | null; nota: string; avvisi: Avviso[]
  creata_il: string; aggiornata_il: string
  proposta: { id: number; stato: StatoProposta; motivazione: string } | null
}
/** Dove si vedono tutte le proprie decisioni sulle schede e si propongono agli amministratori (REQ-MOD-15). */
export const MIE_DECISIONI = '/amministrazione?scheda=proposte&vista=decisioni'
/** Si può proporre se non è già in attesa. Una proposta accettata toglie la decisione: se la decisione c'è ancora è stata ripresa dopo, e si ripropone. */
export const proponibile = (d: Decisione) => d.proposta?.stato !== 'in attesa'
export type StatoProposta = 'in attesa' | 'accettata' | 'rifiutata'
export interface Proposta {
  id: number; autore_nome: string; entita: number; entita_scheda: SchedaBreve; tipo: TipoDecisione
  bersaglio: number | null; bersaglio_scheda: SchedaBreve | null; nota: string; avvisi: Avviso[]
  stato: StatoProposta; motivazione: string; decisa_da_nome: string | null; decisa_il: string | null; creata_il: string
}
/** Una marcatura toccata da una proposta sulla citazione, fotografata. */
export interface MenzioneFoto { id: number; start: number; end: number; surface: string; entita: number; label: string; kind: string; provenance: string }
export interface AvvisoCitazione { codice: string; livello: 'info' | 'attenzione'; messaggio: string }
/** La scelta del modulo «disambiguazione» tra schede omonime (REQ-ARR-11), tra gli avvisi della proposta. */
export interface SceltaTraOmonime extends AvvisoCitazione {
  codice: 'disambiguazione'; modulo: string; certezza: string; probabilita: number; nessuna: number
  candidate: { id: number; label: string; probabilita: number; prove: { nome: string; valore: string; peso: number }[] }[]
}
/** Perché una citazione indica un gruppo, un luogo o una persona, dal modulo «tipo-citazioni» (REQ-ARR-36). */
export interface TipoDellaCitazione extends AvvisoCitazione {
  codice: 'tipo-citazioni'; modulo: string; certezza: string; tipo: string; prove: string[]
  wikidata: { id: string; scheda: string; tipo: string }[]
}
/** Proposta di marcatura su un passo (REQ-MOD-13): un tratto del testo e la scheda, esistente o nuova, a cui ricondurlo. */
export interface PropostaCitazione {
  id: number; autore_nome: string; mia: boolean; versione: number; fonte: string; documento: number | null; documento_xml_id: string
  segmento: number | null; start: number; end: number; testo: string; contesto: { prima: string; testo: string; dopo: string }
  entita: number | null; entita_scheda: SchedaBreve | null; nuova_label: string; nuova_kind: string
  prima: MenzioneFoto[]; avvisi: AvvisoCitazione[]; nota: string; stato: StatoProposta; motivazione: string
  sostituite: MenzioneFoto[]; menzione_creata: number | null; decisa_da_nome: string | null; decisa_il: string | null; creata_il: string
}
export interface AnteprimaCitazione {
  start: number; end: number; testo: string; avvisi: AvvisoCitazione[]; prima: MenzioneFoto[]
  entita: SchedaBreve | null; nuova: { label: string; kind: string } | null
}
/** Proposte che aspettano un amministratore, per tipo (REQ-UI-32). */
export interface DaDecidere {
  conflitti?: number; schede: number; citazioni: number; date: number; wikidata?: number; concordanze?: number; relazioni?: number
  partecipazioni?: number; titoli?: number; totale: number
}

/** Un documento in breve, come lo danno concordanze e date nel testo. */
export interface DocumentoBreve { id: number; xml_id: string; titolo: string; fonte: string; versione: number; dal: string | null; al: string | null }
export type RelazioneConcordanza = 'stesso_atto' | 'regesto' | 'copia' | 'citato'
export const RELAZIONI_CONCORDANZA: Record<RelazioneConcordanza, string> = {
  stesso_atto: 'stesso atto', regesto: "regesto dell'atto", copia: 'copia o inserto', citato: "citato nell'altro",
}
/** Due documenti di edizioni diverse che attestano lo stesso atto (REQ-VAL-32), da una tavola o proposti dal portale. */
export interface Concordanza {
  id: number; documento_a: DocumentoBreve; documento_b: DocumentoBreve; relazione: RelazioneConcordanza
  origine: 'tavola' | 'proposta'; tavola: string
  evidenza: { data?: string; giorni?: number | null; luogo?: string; persone_in_comune?: string[]; rarita_persone?: number
    contenimento_del_testo?: number; motivo?: string; modulo?: string }
  stato: 'proposta' | 'accettata' | 'rifiutata'; motivazione: string; decisa_da: string | null; decisa_il: string | null; creata_il: string
}
export type ConcordanzaInCoda = Concordanza & {
  estratti: { a: string; b: string }; fonti: { a: string; b: string }; relazioni_possibili: { codice: RelazioneConcordanza; etichetta: string }[]
}

// ------------------------------------------------------------------ coda unica delle proposte (REQ-UI-36)
export type TipoVoce = 'conflitto' | 'scheda' | 'citazione' | 'data' | 'wikidata' | 'concordanza' | 'relazione' | 'partecipazione' | 'titolo'
export type StatoVoce = 'attesa' | 'accettata' | 'rifiutata'
export type EsitoVoce = 'accetta' | 'rifiuta' | 'correggi'
/** Un pezzo del passo: i tratti con un ruolo si evidenziano (le due schede di una relazione, il tratto proposto, la data). */
export interface PezzoPasso { t: string; ruolo: null | 'soggetto' | 'oggetto' | 'proposta' | 'data' | 'titolo' }
interface VoceComune {
  voce: string; id: number; stato: StatoVoce; stato_proprio: string; autore: string; quando: string | null
  fonte: string | null; contesto: PezzoPasso[] | null; schede: SchedaBreve[]; avvisi: string[]; nota: string
  motivazione: string; decisa_da: string | null; decisa_il: string | null
}
export type RelazioneInCoda = Relazione & { tipi_possibili: { codice: string; etichetta: string }[] }
/** Una partecipazione a un atto, con il ruolo, o un titolo di una persona (REQ-MOD-03). */
export interface AttributoInCoda {
  id: number; segment: number; soggetto: SchedaBreve; valore: string; valore_etichetta: string; valore_significato: string
  /** la lettura del modulo, se qualcuno l'ha corretta */
  valore_proposto: string
  documento: string; documento_id: number; versione: number; origine: 'fonte' | 'modulo' | 'studioso'; resp: string; cert: string
  status: string; not_before: string | null; not_after: string | null; date_origine?: string; luogo: string
  valori_possibili: { codice: string; etichetta: string }[]
}
export type VoceCoda = VoceComune & (
  | { tipo: 'conflitto'; dettaglio: Conflitto }
  | { tipo: 'scheda'; dettaglio: Proposta } | { tipo: 'citazione'; dettaglio: PropostaCitazione }
  | { tipo: 'data'; dettaglio: DataNelTesto } | { tipo: 'wikidata'; dettaglio: DatoEsterno }
  | { tipo: 'concordanza'; dettaglio: ConcordanzaInCoda } | { tipo: 'relazione'; dettaglio: RelazioneInCoda }
  | { tipo: 'partecipazione' | 'titolo'; dettaglio: AttributoInCoda })
/** Una cosa che la fonte dice in un punto: una marcatura (parole e scheda) oppure un tratto di testo o una data. */
export type LetturaFonte = { testo: string } | { parole: string; etichetta: string; scheda: SchedaBreve | null }
/** Una decisione già presa su un punto che la fonte aggiornata ha cambiato (REQ-AGG-05). */
export interface Conflitto {
  id: number; genere: 'menzione' | 'relazione' | 'data'; caso: string; perche: string; descrizione: string
  /** che cosa conta finché non si sceglie */
  vale: 'decisione' | 'fonte'
  decisione: { stato: string; etichetta: string; parole: string; nota: string; chi: string; quando: string }
  /** nullo se non è registrato che cosa diceva */
  fonte_prima: LetturaFonte[] | null; fonte_ora: LetturaFonte[]
  /** il testo del passo quando si è deciso, se ora è diverso */
  passo_prima: string | null
  versione: number; documento: number | null; documento_titolo: string
}
export interface PaginaCoda { totale: number; inizio: number; quante: number; per_tipo: Partial<Record<TipoVoce, number>>; risultati: VoceCoda[] }
export interface EsitoCoda {
  decise: string[]; errori: { voce: string; errore: string }[]
  per_tipo: Partial<Record<TipoVoce, { decise: number; saltate: number }>>; prova: boolean
  /** conflitti chiusi da sé, perché ciò che si è deciso li ha messi a posto (REQ-AGG-05) */
  chiuse?: string[]
}
/** Il tratto e la data giusti, dati da chi decide (REQ-UI-41). */
export interface DataCorretta { start: number; end: number; da: string; a: string }
/** Una data scritta in un passo e non marcata, proposta dal modulo «non-marcati» (REQ-ARR-32). */
export interface DataNelTesto {
  id: number; segmento: number
  documento: { id: number; xml_id: string; titolo: string; fonte: string; versione: number; dal: string | null; al: string | null }
  fonte_titolo: string; start: number; end: number; testo: string
  contesto: { prima: string; data: string; dopo: string }
  /** il testo intorno senza puntini, per correggere il tratto; `inizio` è la sua posizione nel passo */
  intorno: { inizio: number; prima: string; data: string; dopo: string }
  not_before: string; not_after: string; precisione: string; certezza: 'high' | 'medium' | 'low'; metodo: string
  evidenza: { indizione?: { citata: number; stile: string; attesa: number | number[]; concorda: boolean }; calendario?: string
    /** come l'anno scritto è stato ricondotto allo stile moderno (REQ-ARR-15) */
    stile_anno?: { esito: string; anno_scritto: number; motivo?: string; ambito?: string; scelta?: string; fonti?: string[]
      possibili?: { da: string; a: string; stili: string[] }[] }
    /** la lettura del modulo, se chi ha deciso l'ha corretta (REQ-UI-41) */
    proposta?: { testo: string; not_before: string; not_after: string }; [k: string]: unknown }
  resp: string; stato: 'proposta' | 'accettata' | 'rifiutata'
  /** se accettata: è la data propria del passo (vero) o un'altra data che il passo nomina */
  del_passo: boolean; motivazione: string
  decisa_da: string | null; decisa_il: string | null; creata_il: string
}
export const TIPI_DECISIONE: Record<TipoDecisione, string> = {
  unisci: 'ricondotta a', separa: 'separata dall\'unione della base comune', escludi: 'esclusa dalle reti', includi: 'rimessa nelle reti',
}

export const DECISIONS = ['accettare', 'tenere entrambi', 'adattare', 'rifiutare', 'rinviare'] as const
/** Solo per i duplicati candidati, una coppia alla volta: le due schede si uniscono subito (REQ-ARR-28). */
export const UNIRE = 'unire'
/** Le parole delle decisioni nella revisione (REQ-VAL-G9); le decisioni di prima restano come si chiamavano. */
export const ETICHETTE_DECISIONE: Record<string, string> = { accettare: 'va bene', rinviare: 'rinvia', rifiutare: 'escludi', unire: 'unire', dividere: 'dividi' }
export const etichettaDecisione = (d: string) => ETICHETTE_DECISIONE[d] ?? d

/** Un'opzione tarabile di un modulo (REQ-UI-30). */
export interface OpzioneModulo {
  chiave: string; tipo: 'si/no' | 'intero' | 'numero' | 'scelta' | 'ordine'; etichetta: string; aiuto: string
  predefinito: unknown; valore: unknown; cambiata: boolean; scelte: { valore: string; etichetta: string }[]
  minimo: number | null; massimo: number | null
}
/** Un modulo nel pannello «Moduli»: descrizione, bibliografia, documentazione, opzioni. */
export interface SchedaModulo {
  tipo: 'connector' | 'enricher' | 'rule' | 'measure'; nome: string; versione: string; descrizione: string
  riferimenti: string[]; documentazione: string; opzioni: OpzioneModulo[]
  aggiornate_da: string | null; aggiornate_il: string | null
}

// ------------------------------------------------------------------ notifiche (REQ-UI-18)
export type TipoNotifica = 'arricchimento' | 'importazione' | 'segnalazione' | 'anomalie' | 'proposta' | 'versione' | 'suggerimento'
export interface Notifica {
  id: number; tipo: TipoNotifica; esito: 'info' | 'ok' | 'errore'; titolo: string; testo: string
  collegamento: string; creata_il: string; letta: boolean
}
export interface ElencoNotifiche { non_lette: number; notifiche: Notifica[] }
export interface PreferenzeNotifiche { spenti: TipoNotifica[]; tipi: { tipo: TipoNotifica; etichetta: string }[] }

// ---------------------------------------------------------------- relazioni a più livelli (REQ-ARR-17, REQ-ANA-16)
export interface TipoRelazione { codice: string; etichetta: string; inverso: string; livelli: string[]; oggetto: 'persona' | 'luogo'; simmetrico: boolean
  /** il tipo più generale che lo comprende; «generale»: raggruppa altri tipi; «assegnabile»: si può dare a una relazione (REQ-MOD-05) */
  padre: string | null; generale: boolean; assegnabile: boolean }
export interface Vocabolario { livelli: { codice: string; etichetta: string }[]; tipi: TipoRelazione[]; regole: Record<string, string> }
export interface NodoPrimo { id: number; nome: string; grado: number }
export interface MisureLivello {
  codice: string; etichetta: string; nodi: number; legami: number; densita: number; componenti: number
  componente_maggiore: number; primi: NodoPrimo[]; origini: Record<string, number>; tipi: Record<string, number>
  gerarchia?: TipoContato[]
}
export interface Multilivello {
  modulo: string; livelli: MisureLivello[]
  aggregata: Omit<MisureLivello, 'codice' | 'etichetta' | 'origini' | 'tipi' | 'gerarchia'>
  sovrapposizione: { coppie: { a: string; b: string; comuni: number; jaccard: number }[]; media: number; coppie_collegate: number; coppie_in_piu_livelli: number }
  partecipazione: { id: number; nome: string; o: number; P: number; livelli: number; gradi: Record<string, number> }[]
  distribuzione: Record<string, number>
  contrasti: { id: number; nome: string; centrale_in: string; grado: number; senza_legami_in: string; legami_dell_altro_livello: number; nodi_dell_altro_livello: number }[]
  deduzioni: { a: number; b: number; nome_a: string; nome_b: string; tipo: string; regola: string; certezza: string; prove: string[] }[]
  deduzioni_totale: number; regole: Record<string, string>; avvertenze: string[]; inferenze_incluse: number
  /** comunità di Louvain per livello e confronto a due a due (REQ-ANA-16) */
  comunita?: ComunitaLivelli
  fuori: Record<string, number>; copresenza: { unita: string; nodi: number; legami: number } | null; dalla_cache?: boolean
  /** le relazioni dichiarate una per una (non co-presenza, non dedotte), al più 5000; legami_totale le conta tutte */
  legami?: LegameDichiarato[]; legami_totale?: number; tipi_etichette?: Record<string, string>
}
export interface GruppoLivello { gruppo: number; dimensione: number; membri: NodoPrimo[] }
export type ComunitaLivello =
  | { codice: string; calcolate: true; legami: number; comunita: number; modularita: number; gruppi: GruppoLivello[]; in_gruppi_piccoli: number }
  | { codice: string; calcolate: false; legami: number; motivo: string }
/** Un gruppo di un livello seguito nell'altro: i suoi membri presenti in entrambi, in quanti gruppi dell'altro stanno. */
export interface GruppoDiviso {
  livello: string; altro: string; gruppo: number; capo: NodoPrimo; dimensione: number; comuni: number
  gruppi_nell_altro: number; nel_maggiore: number
}
export interface ConfrontoComunita { a: string; b: string; comuni: number; nmi: number | null; ari: number | null; pochi: boolean; divisi: GruppoDiviso[] }
export interface ComunitaLivelli { livelli: ComunitaLivello[]; confronti: ConfrontoComunita[] }
/** Una relazione dichiarata tra due schede, sul primo livello scelto del suo tipo. */
export interface LegameDichiarato { a: number; b: number; tipo: string; livello: string; origine: string; validato: boolean }
export interface Relazione {
  id: number; segment: number; soggetto: { id: number; label: string; kind: string }; oggetto: { id: number; label: string; kind: string }
  tipo: string; tipo_etichetta: string; livelli: string[]; fonte: string; documento: string
  azione?: AzioneNarrata | null
  /** per aprire il passo nel lettore */
  documento_id?: number; versione?: number
  origine: 'fonte' | 'modulo' | 'studioso' | 'esterno'; provenance: string; resp: string; cert: string
  status: 'non verificato' | 'convalidato' | 'corretto' | 'rifiutato' | 'rinviato'; nota: string; decisa_da: string | null; decisa_il: string | null; contesto: string
  /** fatto, documento e redazione (REQ-MOD-06); la nota, chi e quando di una data scritta da uno studioso */
  date?: TreDate; date_nota?: string; date_da?: string | null; date_il?: string | null
}
export const ORIGINI_RELAZIONE: Record<string, string> = {
  fonte: 'dichiarata dalla fonte', modulo: 'dalle formule (inferenza)', studioso: 'letta da uno studioso',
  esterno: 'fonte esterna', wikidata: 'Wikidata (accettata)', 'norman-sicily': 'Norman Sicily Project (accettata)', deduzione: 'dedotta', copresenza: 'co-presenza',
}

// ------------------------------------------------------------------ proposte verso Textor (REQ-CON-11, REQ-CON-13)
export type OrigineTextor = 'citazione' | 'menzione' | 'data' | 'unione' | 'wikidata'
  | 'marcatura' | 'voce' | 'tipo' | 'relazione' | 'anomalia'
/** Una voce dell'API delle proposte di Textor, esattamente come partirebbe. */
export interface VoceVersoTextor {
  type: 'markup' | 'suggestion' | 'correction'; document: string; ref: string; find: string; replace?: string
  occurrence: number; note?: string
}
export interface CandidataTextor {
  chiave: string; origine: OrigineTextor; descrizione: string; edizione: string
  fonte: { id: number; titolo: string; slug: string }; versione: number
  passo: { prima: string; tratto: string; dopo: string; riferimento: string; documento: number } | null
  tipo: VoceVersoTextor['type'] | null; voce: VoceVersoTextor | null; motivo: string
}
export interface CandidateTextor {
  totale: number; inizio: number; quante: number; per_origine: Record<OrigineTextor, number>; origini: OrigineTextor[]
  fonti: { id: number; titolo: string; edizione: string; candidate: number }[]; fonti_textor: number; chiave: boolean
  risultati: CandidataTextor[]
  /** Versioni in uso con passi senza riferimento DTS e l'ultimo lavoro che ha provato a riempirli (REQ-CON-10). */
  senza_riferimento: SenzaRiferimentoTextor[]
}
export interface SenzaRiferimentoTextor {
  fonte: { id: number; titolo: string; slug: string }; versione: number; passi: number
  lavoro: { task: string; stato: 'in coda' | 'in corso' | 'finita' | 'errore' | 'interrotta'; esito: string; il: string } | null
}
export interface ControlloDts { esito: 'confermato' | 'diverso' | 'non verificabile' | 'non verificato'; perche: string }
export interface AnteprimaTextor {
  impronta: string; voci: number; chiave: boolean
  richieste: { edizione: string; corpo: { edition: string; id: string; note: string; items: VoceVersoTextor[] }
    voci: { chiave: string; origine: OrigineTextor; descrizione: string; controllo: ControlloDts | null }[] }[]
  escluse: { chiave: string; descrizione: string; motivo: string }[]
}
export interface InvioTextor {
  id: number; edizione: string; id_esterno: string; id_textor: string
  stato: 'inviato' | 'rifiutato' | 'non_inviato'; stato_nome: string; codice_http: number | null; messaggio: string
  tentativi: number; inviato_da: string | null; creato_il: string; inviato_il: string | null; stato_letto_il: string | null
  richiesta: AnteprimaTextor['richieste'][number]['corpo']; risposta: unknown; esiti: Record<string, number>
  chiusa: boolean
  voci: { posizione: number; origine: OrigineTextor; origine_id: number; tipo: string; descrizione: string; esito: string
    esito_nome: string; nota_textor: string; esito_il: string | null; modificata: boolean; decisa_il: string }[]
}
export interface StatoLettoTextor { letti: number; cambiate: number; applicate: number; reimportate: string[]; non_trovati: number }
