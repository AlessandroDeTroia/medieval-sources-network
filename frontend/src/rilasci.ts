// Note di rilascio per chi usa il portale (REQ-UI-54), nella pagina «Il progetto»: il rilascio più recente per primo.
// Le novità per chi installa il portale stanno in CHANGELOG.md; un test verifica che versioni e date coincidano.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { tr } from './lingua'
export interface Rilascio {
  versione: string
  /** AAAA-MM-GG, come in CITATION.cff */
  data: string
  presentazione: string
  gruppi: { titolo: string; voci: string[] }[]
  /** ciò che ancora manca o va letto con cautela */
  limiti: string[]
}

export const RILASCI: Rilascio[] = [
  {
    versione: '0.5.0', data: '2026-12-23',
    presentazione: tr('È il primo rilascio ufficiale. Raccoglie tutto ciò che il portale sa fare oggi.'),
    gruppi: [
      { titolo: tr('Esplora'), voci: [
        tr('Rete, misure, linea del tempo e mappa cambiano insieme. Si scelgono le edizioni, il tipo di fonte, il periodo e le persone.'),
        tr('Le relazioni dichiarate dalle fonti, come parentele e uffici, si distinguono dalle semplici presenze nello stesso documento o passo.'),
        tr('Si vedono i ponti tra gruppi, la rete tra luoghi con persone in comune e, a scelta, solo le persone in vita nel periodo.'),
        tr('Esplora aiuta a capire se a cambiare è la rete o la documentazione conservata.'),
        tr('Ogni vista ha un indirizzo che la riapre. Si cita in testo, BibTeX, RIS e CSL-JSON, e nodi e legami si esportano in CSV.'),
      ] },
      { titolo: tr('Fonti e testi'), voci: [
        tr('Il portale legge le edizioni di Textor, di Mezzogiorno medievale e dei Monumenta Germaniae Historica (openMGH).'),
        tr('Le edizioni seguite si aggiornano ogni notte. Le versioni si confrontano tra loro e ogni dato conserva la sua provenienza.'),
        tr('Il lettore mostra il testo con le persone e i luoghi evidenziati.'),
      ] },
      { titolo: tr('Schede'), voci: [
        tr('Persone, luoghi e gruppi hanno una scheda con i passi che li citano, le relazioni e gli anni di attività.'),
        tr('Date, coordinate e identificatori vengono anche da Wikidata, GeoNames, Regesta Imperii e Norman Sicily Project, sempre con la fonte indicata.'),
        tr('Ogni studioso può unire, separare o escludere schede nella propria vista e proporre le sue scelte a un amministratore.'),
      ] },
      { titolo: tr('Controllo dei dati'), voci: [
        tr('Il portale segnala doppioni, omonimi, schede che uniscono più persone e metadati mancanti.'),
        tr('Ogni decisione di revisione è motivata, resta registrata e si conserva quando la fonte si aggiorna.'),
        tr('I dati rinviati o rifiutati restano fuori dalle reti.'),
      ] },
    ],
    limiti: [
      tr('Il portale è in evoluzione: fino alla versione 1.0 l\'interfaccia e i dati possono cambiare. Per questo conviene citare sempre la versione.'),
      tr('La prima area coperta è il Mezzogiorno medievale.'),
      tr('Le edizioni openMGH non hanno nomi di persona e di luogo marcati.'),
    ],
  },
]
