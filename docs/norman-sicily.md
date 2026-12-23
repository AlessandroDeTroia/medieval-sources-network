# Norman Sicily Project come archivio di confronto

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-ARR-34. Il modulo affianca quello di Wikidata (`wikidata.md`) e ne segue le regole.

## Che cos'è

Il [Norman Sicily Project](https://www.normansicily.org) di Dawn Marie Hayes e Joseph Hayes raccoglie la genealogia degli
Altavilla e delle famiglie collegate, e i monasteri della Sicilia normanna. Pubblica tutto come dati aperti sotto
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Il portale legge la sola genealogia, un file JSON-LD di circa 3 MB:
`https://www.normansicily.org/export/nsp_people.jsonld`.

Citazione chiesta dal progetto: *Dawn Marie Hayes, Joseph Hayes and Norman Sicily Project contributors, Norman Sicily
Project, https://normansicily.org*.

**Che cosa contiene** (versione del 5 novembre 2026, contata il 23 dicembre 2026):

| | Tutte le persone | Con identificativo Wikidata |
|---|---:|---:|
| Persone | 1.931 | 1.062 |
| con data di nascita | 147 | 140 |
| con data di morte | 700 | 542 |

**Limiti.**

- Il progetto stesso avverte che la genealogia è «suggestive, not comprehensive»: indicativa, non completa.
- È ricavata da studi pubblicati, ma nel file la singola data o parentela **non cita la sua fonte**. I riferimenti
  bibliografici del progetto riguardano i legami tra persone e monasteri, che il modulo non legge.
- Le nascite sono poche; i titoli sono in inglese e senza date.
- Molte persone sono fuori dal Regno (Francia, Inghilterra, Spagna, Terrasanta), perché la genealogia segue i matrimoni.

Quindi è un secondo parere, più specialistico di Wikidata sui Normanni, non un'autorità che decide da sola.

## Come lavora il modulo

`python manage.py leggi_norman_sicily`, oppure Amministrazione → Arricchimenti → «Date, titoli e parentele dal Norman Sicily
Project».

- **Riconosce una persona solo dall'identificativo Wikidata**, mai dal nome. Nel progetto ci sono cinque «Tancred of
  Hauteville» e sei «William of Hauteville»: il nome non basta. Le schede senza identificativo Wikidata restano scoperte.
- **Scrive dati esterni** (`DatoEsterno`, archivio `norman-sicily`), distinti dalle fonti e da Wikidata. Nella scheda hanno un
  riquadro proprio, così due archivi che non concordano si vedono entrambi.
- **Date.** Restano come le scrive il progetto («ca. 1072») e diventano un intervallo di anni per i confronti:

  | Scrittura | Intervallo |
  |---|---|
  | `1154`, `16 Apr 1118` | quell'anno |
  | `1130 - 1132` | dal 1130 al 1132 |
  | `ca. 1072` | 1067–1077: cinque anni per parte, **convenzione del portale**, non del progetto |
  | `before 1089`, `by 1089` | fino al 1089, inizio ignoto |
  | `after 1103` | dal 1103, fine ignota |
  | altre forme | nessun anno: si mostra il testo |

  Il calendario non è dichiarato e il portale non lo suppone.
- **Parentele.** Se entrambe le persone hanno una scheda e il portale non conosce il legame, nasce una proposta in
  Amministrazione → Proposte → «Archivi esterni». «Fratello» e «sorella» comprendono i fratellastri.
- **Nessun doppione tra archivi.** Una parentela già proposta da Wikidata non si ripropone, e viceversa. Una parentela
  accettata o rifiutata non torna in coda, da qualunque archivio venga.
- **Rileggere** sostituisce i dati non decisi e conserva le decisioni.
- **Controlli (REQ-VAL-G7).** Le date contano nei controlli sulle menzioni fuori dalla vita. Se gli archivi non
  concordano vale il primo nell'ordine scelto (`gerarchia-archivi.md`); il messaggio dice quale archivio ha dato la data.

## Copertura

L'esito del modulo dà il numero esatto: `schede_coperte` su `schede_identificate`.

**Stima dall'esterno.** Il 23 dicembre 2026, tra le 789 persone della rete pubblica di Esplora, 42 hanno un nome di almeno
due parole uguale a un nome del progetto. È solo un ordine di grandezza: comprende possibili omonimi, e non vede chi è scritto
in un altro modo («Roberto il Guiscardo», «Ruggero I d'Altavilla»). Sono soprattutto Altavilla e sovrani
dell'XI e XII secolo. Per gli ufficiali e i nobili dei Registri angioini il progetto non serve.

## Che cosa manca

- Legami tra persone e monasteri (fondatore, signore), i soli con un riferimento bibliografico.
- Proposta dell'identificativo per le schede che non hanno Wikidata.
- Elenco delle date in contrasto tra Wikidata e Norman Sicily Project: per ora se ne conta il numero in Arricchimenti.
