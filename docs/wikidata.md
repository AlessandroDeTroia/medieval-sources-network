# Wikidata come archivio di confronto

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-ARR-20, REQ-ARR-21, REQ-VAL-G7 e REQ-UI-11. Il progetto generale è in `docs/livelli-semantici.md`.

Le decisioni già prese, le unioni e le divisioni valgono per tutti i moduli: [decisioni-e-moduli.md](decisioni-e-moduli.md).

## Che cosa dice la letteratura

**Wikidata è un archivio collaborativo, non una fonte.** Le dichiarazioni hanno un rango: «deprecato» segna dati
superati o ritenuti sbagliati. Uno studio sull'intero archivio conta oltre dieci milioni di dichiarazioni deprecate.
Le violazioni dei vincoli sui legami inversi e simmetrici, come «padre» e «figlio», vanno dallo 0,6% al 6,6% secondo il tipo e lo stato del vincolo. Più di metà
delle date tolte è stata sostituita dalla stessa data scritta in un altro modo
([Shenoy et al. 2022](https://doi.org/10.1016/j.websem.2021.100679)).

**I riferimenti contano, ma non garantiscono.** Su un campione di 2.586 riferimenti esterni, circa due terzi sono
pertinenti e circa il 40% non supera almeno una delle due prove, pertinenza o autorevolezza
([Piscopo et al. 2017](https://doi.org/10.1007/978-3-319-68288-4_32)).

**Per le persone storiche la copertura è parziale e diseguale.** Su un campione della Realencyclopädie dell'antichità
classica, solo il 44% delle persone è in Wikidata. Mancano soprattutto le persone attestate una volta e i parenti delle
figure note ([Fantoli et al. 2026](https://doi.org/10.5334/johd.457)). Per 11.347 pittori del Salon di Parigi l'autrice
confronta le date con un archivio specialistico. Raccomanda di controllare i grafi generalisti contro le basi di dati
del campo, non contro altri grafi generalisti ([Dupin de Beyssat 2025](https://doi.org/10.5334/johd.399)).

Ne seguono le scelte del modulo:

- **Wikidata non è un fattoide.** I suoi dati stanno in una tabella a parte (`DatoEsterno`), con elemento, revisione,
  data di lettura, rango, numero di riferimenti, precisione e calendario. Non entrano nelle reti né sostituiscono ciò
  che dicono le fonti.
- **Dichiarazioni deprecate escluse;** se ci sono dichiarazioni «preferite» si usano quelle.
- **Le date sono intervalli secondo la precisione:** secolo, decennio, anno, mese, giorno. Il confronto si fa sugli
  anni, con un anno di margine, così il calendario giuliano o gregoriano non sposta l'esito.
- **I riferimenti si mostrano** («senza riferimenti», «2 riferimenti»), ma non bastano a dare per buono un dato.
- **L'assenza di un dato in Wikidata non dice nulla:** i controlli scattano solo sui dati presenti.
- **Il confronto serve a trovare errori da entrambe le parti.** Ogni contrasto è un'anomalia da rivedere, con
  decisione predefinita «accettare»: il dato della fonte resta.

## Che cosa fa la versione 0.2

`python manage.py leggi_wikidata` legge da Wikidata ogni persona del portale che ha un identificativo Wikidata non
messo da parte e non è ricondotta a un'altra scheda. Il modulo:

- legge nascita (P569), morte (P570), floruit (P1317), cariche (P39 con inizio e fine), eventi (P1344, P793 e, per
  battaglie e guerre, P607), parentele (P22 padre, P25 madre, P26 coniuge, P40 figli, P3373 fratelli e sorelle) e
  identificativi VIAF (P214) e GND (P227);
- fa le richieste a gruppi di 50 con una pausa tra l'una e l'altra, dichiarando il progetto nell'User-Agent come
  chiede la politica di Wikimedia;
- rileggendo sostituisce solo i dati non decisi.

**Proposte (REQ-ARR-21).** Ciò che Wikidata ha e la base no diventa una proposta, tranne le date, che restano un
termine di confronto:

| Dato | Quando si propone | Che cosa succede accettando |
|---|---|---|
| Parentela | verso un'altra persona del portale, se il portale non la conosce; letta dalle due schede (P22 sul figlio, P40 sul padre) è una sola proposta | entra nel livello «parentela» dell'analisi a più livelli |
| Carica, evento | sempre, se non è fuori dalla vita; lo stesso evento con gli stessi anni in due proprietà è una sola proposta | compare a tutti nella linea del tempo della scheda, con l'archivio da cui viene |
| Identificativo VIAF o GND | se né la scheda né le sue varianti hanno quel codice | entra tra gli identificatori della scheda, come quelli delle fonti |

- **Fuori dalla vita.** Una carica o un evento che comincia più di un anno dopo la morte, o finisce prima della nascita,
  secondo le date dello stesso elemento, resta informativo: Wikidata si contraddice, oppure è un fatto postumo, come una
  canonizzazione.
- **Avvisi prima di decidere.** Accanto a una carica si leggono gli uffici e le signorie che le fonti del portale danno
  già alla persona, con il numero di passi: se dicono la stessa cosa lo giudica chi decide, il modulo non confronta i
  nomi. Accanto a un identificativo si legge se un'altra scheda ha lo stesso codice (forse è la stessa persona) o se la
  scheda ha già un altro GND. VIAF ne ha spesso più d'uno per persona, quindi per VIAF non si avvisa.
- **Un codice messo da parte** da una decisione di validazione non si ripropone, e accettare una vecchia proposta non lo
  riprende.
- **Una carica o un evento già deciso** non torna in coda se in Wikidata cambia solo la datazione: la versione nuova
  resta visibile nella scheda, come dato informativo. Due mandati in anni diversi sono due proposte.
- **I riferimenti si mostrano ma non filtrano:** anche un dato senza riferimenti si propone, e lo dice.

**Decisione e visibilità.** La proposta la vedono tutti, nella scheda e in `/api/dati-esterni/?stato=proposta`. Nella casella delle
proposte il filtro «Dato» sceglie parentele, cariche, eventi o identificativi, anche per deciderli insieme. La
decide un amministratore, accettando o rifiutando, sempre con una motivazione. Una proposta decisa non torna in coda
quando si rilegge. Le relazioni accettate saranno lette dai livelli di Esplora come relazioni «da Wikidata,
accettate», distinte da quelle delle fonti (REQ-ARR-18).

**Controlli (REQ-VAL-G7)**, nell'esecuzione dei controlli sull'intera base:

- *menzione dopo la morte*: menzione in un documento datato più di un anno dopo la morte indicata da Wikidata. Non
  conta se poco prima della menzione c'è «quondam», «condam», «qd.», «quond.», «olim», «bone memorie», «felicis
  recordationis», «dive memorie» o simili: nei registri si cita spesso un defunto;
- *menzione prima della nascita*: menzione in un documento datato prima della nascita indicata da Wikidata;
- *parentela in contrasto*: la fonte dice X figlio di Y, Wikidata conosce padre e madre di X, e Y non è tra loro.
  Se Wikidata conosce un solo genitore il contrasto non si può dire.

**Nella scheda della persona**, il riquadro «Da Wikidata» mostra:

- date con precisione e calendario;
- cariche con inizio e fine, eventi, parentele con il collegamento alle schede del portale;
- identificativi VIAF e GND che la scheda non ha;
- riferimenti, rango, proposte e decisioni.

Le date, le cariche e gli eventi stanno anche nella linea del tempo della panoramica, accanto alle menzioni datate delle
fonti ([schede.md](schede.md), REQ-UI-11).

## Prova sui dati veri

Prova del 7 dicembre 2026 su una copia temporanea della base dimostrativa, poi cancellata. Il modulo delle relazioni
era già applicato. Wikidata è stato letto davvero: 65 persone identificate (tutte da Pseudo-Iamsilla e Saba Malaspina),
65 elementi letti, 58 nascite, 56 morti, 2 floruit, 63 cariche, 29 eventi, 341 parentele.

**Proposte: 23.** Ho controllato ciascuna sulla storia nota; la valutazione va ripetuta da uno storico. 22 sono
corrette per le persone del portale: per esempio Corrado IV figlio di Federico II e di Isabella di Brienne, Costanza
figlia di Manfredi e moglie di Pietro III d'Aragona, Federico I di Baden figlio di Ermanno VI. In Wikidata «fratello o
sorella» comprende i fratellastri: Manfredi e Corrado IV sono figli dello stesso padre.

**L'unica proposta sbagliata è un errore d'identificazione nella fonte, ed è il controllo a scoprirlo.** Pseudo-Iamsilla
dice che la prima moglie di Manfredi, Beatrice, era «filia quondam A. Sabaudiae», cioè di Amedeo IV di Savoia. Il modulo
delle relazioni ne ricava «Beatrice figlia di Amedeo IV». La scheda di Beatrice però rinvia all'elemento Wikidata di
un'altra Beatrice di Savoia, figlia di Tommaso I e contessa di Provenza. Il controllo «parentela in contrasto» lo
segnala: Wikidata conosce padre e madre di quella Beatrice, e Amedeo IV non è tra loro. La proposta «Amedeo IV fratello
di Beatrice» viene dallo stesso errore e va rifiutata. Va corretto l'identificativo della scheda: non lo segnalo ai
curatori della fonte, secondo le regole del progetto.

**Date.** Nella base dimostrativa le persone identificate compaiono solo nelle cronache, che non hanno date. I
controlli su nascita e morte sono quindi provati sui dati di prova e non sui dati veri. Scatteranno quando le persone
dei registri angioini avranno un identificativo Wikidata.

**Cariche, eventi e identificativi.** Prova del 23 dicembre 2026 sulla sola lettura, senza la base: 22 persone del Regno di
Sicilia e del loro tempo, scelte a mano da Alessandro IV a Tancredi. Wikidata dà 44 cariche, 10 eventi (4 dalla
proprietà dei conflitti), 26 codici VIAF e 21 GND: circa cinque proposte a persona, se la base non ne ha già. Nessuna
carica e nessun evento è fuori dalla vita. Galvano Lancia non ha né cariche né identificativi.

Alcune proposte sono da rifiutare o da correggere, ed è il motivo per cui decide una persona: Ruggero II è detto «re di
Napoli», Manfredi «partecipa» al *De vulgari eloquentia*, che è un'opera, ed Ermanno di Salza è gran maestro solo dal
1239. Altre sono generiche («cardinale», «re», «signore») e molte non hanno date. La valutazione va ripetuta da uno
storico.

## Che cosa manca

- Altri identificativi, come il Dizionario biografico degli Italiani.
- Le cariche accettate non sono relazioni con un luogo: non entrano nelle reti né nella mappa.
- Confronto tra cariche delle fonti (fattoidi «ufficio in») e cariche di Wikidata (resto di REQ-VAL-G7).
- Controllo dell'identificativo che rinvia a una persona di un altro secolo.
- Lettura pianificata e periodica.
- Esportazione dei dati esterni nella versione dimostrativa.

## Riferimenti

Letti per intero: Shenoy et al. 2022 (preprint arXiv 2107.00156), Piscopo et al. 2017 (copia nel deposito
dell'Università di Southampton), Fantoli et al. 2026 e Dupin de Beyssat 2025 (accesso aperto). La rassegna di Piscopo
e Simperl 2019 sulla qualità di Wikidata non è citata perché non l'ho letta per intero. I DOI sono verificati.

- Dupin de Beyssat C. (2025), Victims of posterity. Identifying gaps on 19th-century French art history with
  Wikidata, *Journal of Open Humanities Data* 11, 59, [doi:10.5334/johd.399](https://doi.org/10.5334/johd.399).
- Fantoli M., Boano V. I., de Graaf E., Pellizzari di San Girolamo C. C. (2026), Wikidata as a knowledge base for
  people of the Greco-Roman world, *Journal of Open Humanities Data* 12, 21,
  [doi:10.5334/johd.457](https://doi.org/10.5334/johd.457).
- Piscopo A., Kaffee L.-A., Phethean C., Simperl E. (2017), Provenance information in a collaborative knowledge
  graph: an evaluation of Wikidata external references, *The Semantic Web – ISWC 2017*, Lecture Notes in Computer
  Science, 542–558, [doi:10.1007/978-3-319-68288-4_32](https://doi.org/10.1007/978-3-319-68288-4_32).
- Shenoy K., Ilievski F., Garijo D., Schwabe D., Szekely P. (2022), A study of the quality of Wikidata, *Journal of
  Web Semantics* 72, 100679, [doi:10.1016/j.websem.2021.100679](https://doi.org/10.1016/j.websem.2021.100679).
- Vrandečić D., Krötzsch M. (2014), Wikidata: a free collaborative knowledgebase, *Communications of the ACM* 57(10),
  78–85, [doi:10.1145/2629489](https://doi.org/10.1145/2629489).
