# Le tre date di un'affermazione

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

## Il requisito (REQ-MOD-06)

Un atto del 1270 può ricordare un ufficio del 1254, e l'opera che lo contiene può essere stata compilata nel 1285. Sono
tre tempi diversi. Il portale li tiene distinti, ciascuno con un intervallo (`notBefore`/`notAfter`), la sua certezza e la
sua origine:

| Data | Che cosa dice | Dove sta | Certezza |
|---|---|---|---|
| **fatto** | quando è vero ciò che il passo dice | fattoide: `not_before`, `not_after` | `date_cert` |
| **documento** | quando fu scritto l'atto, o a che tempo appartiene la sezione di una cronaca | `Document.date_not_before`, `date_not_after` | `date_cert` |
| **redazione** | quando l'opera fu scritta o compilata | `Source.redazione_da`, `redazione_a` | `redazione_cert` |

## Da dove viene la data del fatto

Prima era sempre una copia di quella del documento. Ora ogni relazione dice da dove viene la sua (`date_origine`):

| Origine | Quando | Quale data |
|---|---|---|
| `documento` | il passo non dice quando: è la regola | quella che il documento ha adesso; si legge «non detta: vale quella del documento» |
| `passo` | nel passo è stata accettata una data propria (REQ-ARR-32) | quella del passo, con la certezza della lettura |
| `prima` | un modulo legge che il passo parla al passato | solo il termine finale: «entro il 1270» |
| `studioso` | un amministratore l'ha scritta, con la nota che dice da dove viene | quella scritta |

- Accettare una data in un passo cambia subito le relazioni lette in quel passo; se la data si toglie, tornano indietro.
- Una data scritta da uno studioso non si tocca mai: resta quando si riavvia il modulo, quando la fonte si rilegge e quando
  ne arriva una versione nuova. Se il passo non si ritrova, resta tra le decisioni non ritrovate.
- Chi data una relazione l'ha letta: se era da rivedere, salvando la data la convalida.
- Le partecipazioni a un atto hanno la data dell'atto.
- Un estremo che manca resta mancante: non si completa con quello del documento.

**Nelle reti.** Dove si sceglie un periodo, una relazione conta negli anni del fatto, se ne ha una data propria; altrimenti
in quelli del documento. Vale per i livelli e per i legami con i luoghi di Esplora, e per «solo persone in vita».
Da quella data la relazione può durare: la fedeltà fino alla morte o alla rottura, la parentela per tutta la vita
([durata-legami.md](durata-legami.md)).
La co-presenza resta agli anni del documento: dice chi è nominato insieme, non quando accadde il fatto.

## La certezza della redazione

- Dall'intestazione TEI: `@cert` della data di creazione. Con più date vale la più incerta.
- Se c'è solo la data del testimone manoscritto la certezza è bassa: il manoscritto dice che l'opera non è posteriore, non
  quando fu scritta.
- Se nessuno la dichiara resta vuota e si legge «certezza non dichiarata»: il portale non la indovina.
- A mano, nel pannello Django, Fonti → «Datazione dell'opera». Da allora la data è «scritta a mano» e non si tocca più.

La redazione si mostra e non passa mai ai documenti né ai fatti ([date-ereditate.md](date-ereditate.md)).

## Dove si vedono insieme

- casella delle proposte, nel dettaglio di una relazione, con il comando «Data il fatto»;
- scheda, sezione Relazioni; in Esplora, nel profilo della scheda scelta;
- lettore, scegliendo una menzione: le date del passo;
- API: campo `date` delle relazioni ([api-pubblica.md](api-pubblica.md)).

Un fatto che risulta posteriore al documento che lo attesta, o alla redazione dell'opera, è segnalato lì accanto. Non si
corregge da solo: può essere sbagliata una qualunque delle tre date.

## Limiti

- La data accettata in un passo vale per tutte le relazioni lette in quel passo. Se il passo racconta più fatti di tempi
  diversi, le altre si datano a mano.
- La data scritta a mano si dà a una relazione alla volta, e solo dopo che la relazione esiste.
- Un termine solo («entro il 1270») conta nella rete nell'anno di quel termine, come le altre date con un solo estremo.

## Dopo l'aggiornamento

La migrazione dà alle relazioni già presenti la data dei passi che ne hanno una accettata; non serve rilanciare il modulo. Per
leggere la certezza della redazione dai file già importati: `python manage.py aggiorna_coperture --rileggi`.
