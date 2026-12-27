# Versioni di una fonte: quale si usa, che cosa cambia, se rispetta lo schema

Requisiti: REQ-AGG-08 (versione in uso), REQ-VAL-16 (regressioni rispetto alla versione precedente),
REQ-VAL-11 (validità rispetto allo schema dichiarato dalla fonte), REQ-AGG-02 (confronto tra versioni),
REQ-AGG-07 (reti toccate dagli aggiornamenti), REQ-AGG-05 (conflitti tra fonte aggiornata e decisioni),
REQ-AGG-04 (si rielaborano solo i documenti cambiati).

## Quale versione si usa

Vale sempre **l'ultima versione importata** di ogni fonte. Reti, Esplora, controlli del portale e
avviso delle reti calcolate su versioni superate seguono questa regola.

Un amministratore può fissare una versione precedente in **Amministrazione → Edizioni**, aprendo le versioni sotto l'edizione,
per esempio mentre si verifica che cosa ha cambiato la nuova. Servono sempre il motivo e un account di
amministratore; il pannello registra chi ha scelto e quando, e finché la scelta resta mostra che esiste
una versione più recente. Scegliere di nuovo l'ultima equivale a tornare alla regola. Nel pannello Django
la scelta si legge soltanto.

Il pannello mostra sempre lo stato (quale versione, chi, perché) e chiede il motivo prima di salvare: sono due
delle euristiche di Nielsen e Molich, visibilità dello stato del sistema e prevenzione degli errori
([Nielsen e Molich 1990](https://doi.org/10.1145/97243.97281)).

Le reti salvate restano legate alle versioni con cui sono state calcolate (REQ-AGG-06): fissare una versione
non le cambia.


## Fonti disattivate (REQ-AGG-09)

Un amministratore può disattivare una fonte sincronizzata dai portali, sempre con un motivo, e riattivarla quando vuole
(richiesta di Alessandro De Troia, 14 dicembre 2026). Il comando sta in **Amministrazione → Edizioni**, sopra le
versioni di ciascuna fonte.

**Quando la fonte è disattivata:**
- **Resta nella base**, con tutte le versioni, le menzioni e le anomalie. Non si cancella nulla.
- **Non conta da nessuna parte.** È fuori da:
  - versioni in uso, schede e loro profili;
  - Esplora, quindi anche reti, mappe, linea del tempo e date;
  - controlli del portale e concordanze.
  - relazioni dei passi (parentele, uffici, signorie e gli altri livelli): non compaiono nella scheda, nella
    «Selezione» di Esplora, nel dettaglio di un legame, nei livelli né nella revisione in Amministrazione, e non vi
    se ne aggiungono di nuove. Con esse restano fuori le relazioni delle versioni non in uso. Le parentele di
    Wikidata restano fuori quando una delle due schede è citata solo in fonti disattivate.

  Le schede che compaiono solo in fonti disattivate non si mostrano più nell'elenco. Le reti già salvate restano
  quelle che erano: registrano le versioni usate.
- **Non si aggiorna di notte.** Il segno «segui» dell'edizione nel catalogo resta e l'aggiornamento riprende quando la
  fonte si riattiva. Nel catalogo la riga dice «disattivata: aggiornamento sospeso».
- **Si vede sempre.** In Fonti c'è l'etichetta «disattivata», con il motivo. Nel pannello si leggono chi l'ha
  disattivata, quando e perché. Gli altri amministratori ricevono una notifica.

API: `POST /api/fonti/<id>/attiva/`, solo amministratori.
- Per disattivare: `{"attiva": false, "motivo": "…"}`. Il motivo è obbligatorio.
- Per riattivare: `{"attiva": true}`.

Per le ricerche ci sono `versioni_in_uso(anche_disattivate=True)` e il campo `attiva` della fonte.

## Metadati mancanti (REQ-VAL-15)

A ogni importazione, rielaborazione e ricontrollo si guarda se l'edizione dichiara DOI, licenza, versione e data. Se
ne manca qualcuno, un'anomalia sola (`metadati_mancanti`, gravità media) dice quali. È un'osservazione: il dato
resta. Le edizioni già importate la ricevono al primo controllo, senza reimportarle.

| Connettore | Da dove vengono versione e data |
|---|---|
| Textor | la nota «Generato da Textor … il …» |
| Mezzogiorno medievale | l'ultima revisione dichiarata (`revisionDesc/change/@when`), anche con il solo anno o mese |
| openMGH | la data di generazione del file (`publicationStmt/date/@when`) |

- Nessuno dei tre portali numera le edizioni: la versione si ricava dalla data, quindi oggi le due mancano insieme.
- La data dell'edizione (`data_edizione`) è distinta da quella che misura il ritardo del portale (`generated_on`), che
  richiede il giorno e non vale per openMGH, i cui file non cambiano.
- L'anomalia è una per edizione: se è già stata rivista e poi manca un metadato in più, la decisione resta e cambia
  l'elenco.

## Confronto con la versione precedente (REQ-VAL-16)

A ogni importazione, rielaborazione e ricontrollo la versione si confronta con quella importata subito prima
della stessa fonte (`rfm/confronto.py`). Non si guarda solo se il file è diverso: si dice che cosa è cambiato,
oggetto per oggetto. È la distinzione tra revisione del file e cambiamento dei dati proposta per i dati
versionati da [Klump et al. 2021](https://doi.org/10.5334/dsj-2021-012).

| Oggetto | Come si appaia | Che cosa si conta |
|---|---|---|
| Documenti | chiave della sezione o dell'unità | rimossi, nuovi |
| Segmenti | identificativo; se manca, stesso testo a spazi normalizzati | uguali, testo cambiato, spostati, rimossi, nuovi |
| Menzioni | segmento appaiato, posizione e forma; se il testo è cambiato, forma e ordine di comparsa | uguali, cambio di tipo, cambio di voce, rimosse, nuove |
| Voci | identificativo; una voce scomparsa le cui menzioni vanno tutte a un'altra è la stessa voce rinominata | identificativi esterni persi |
| Indicatori | codice | peggiorati oltre la tolleranza |

Ogni gruppo di cambiamenti diventa un'anomalia di livello «confronto», con le prove: esempi di testo prima e
dopo, forme, voci di partenza e di arrivo. Un cambiamento può essere una correzione o un errore, quindi la
decisione predefinita è sempre «rinviare» e decide un amministratore. Le regole e le gravità sono in
`rfm/config/policy.json`:

- `regressione_documento_rimosso` (alta);
- `regressione_testo_cambiato` e `regressione_segmenti_rimossi` (media);
- `regressione_menzioni_rimosse` (media);
- `cambio_tipo_menzioni` (media);
- `cambio_voce_menzioni` (bassa);
- `regressione_identificativi` (media);
- `regressione_indicatore` (media).

Queste anomalie non escludono voci dalle reti, perché il loro oggetto non è una voce.

Un indicatore è peggiorato se scende, o sale per quelli da tenere bassi, di più della tolleranza. La
tolleranza è assoluta per i rapporti (0,01) e relativa per i numeri (10 %, almeno 1). Il peggioramento di una
misura di qualità tra una consegna e la successiva è un controllo esplicito, con una soglia dichiarata
([Schelter et al. 2018](https://doi.org/10.14778/3229863.3229867)). Il ritardo sulla fonte dipende dalla data
dell'importazione e non si confronta. Le tolleranze sono in `parametri.confronto_versioni` della politica.

Se la versione precedente non si legge più (file conservato mancante), il confronto registra l'errore e non
blocca nulla.

### Reti toccate (REQ-AGG-07)

Accanto ai cambiamenti di ogni versione si legge che cosa cambia **nella rete della fonte**: persone nuove o in meno,
legami nuovi, in meno o con un altro peso. Seguono le cinque **reti personali più toccate**, cioè le persone con più
legami cambiati; se la versione è in uso, ognuna si apre in Esplora.

- La rete è quella con cui parte Esplora: persone, co-presenza nella stessa frase, sola fonte in questione. Con altre
  scelte (paragrafo, periodo, più fonti) i numeri possono essere diversi.
- Le due reti si calcolano entrambe con le schede e le decisioni di oggi. Le differenze vengono quindi dalla fonte, non
  dalle revisioni fatte tra una versione e l'altra.
- Il confronto vale anche per una versione ferma in quarantena: aiuta a decidere se accettarla.
- Per l'ultima versione si calcola aprendo le versioni dell'edizione; per le altre a richiesta. Il risultato resta nella
  cache delle esplorazioni finché i dati non cambiano. Nella versione dimostrativa non c'è.

Non dipende dalle reti salvate. Il codice è in `apps/networks/aggiornamenti.py`.

### Prova sui dati reali (13 dicembre 2026, base temporanea poi cancellata)

Saba Malaspina, versione 6 rispetto alla 5:

| | Risultato |
|---|---|
| Testo | lo stesso: 181 documenti e 2.033 segmenti uguali |
| Menzioni | 2.329 in entrambe; 1.529 uguali |
| Cambio di tipo | 556 menzioni (523 da persona a luogo, 33 da luogo a persona), in 44 gruppi |
| Cambio di voce | 244 menzioni, in 19 gruppi |
| Identificativi persi | nessuno |
| Indicatori peggiorati | nessuno |

I cambi di tipo sono soprattutto etnonimi ricondotti a un luogo. Per esempio *Gallicus* (persona) diventa
*Francia* (luogo) in 161 menzioni, *Catalanus* diventa *Catalogna*, *Syculus* diventa *Sicilia*. I cambi di
voce sono aggettivi ricondotti alla città, per esempio *Romanus* → *Roma* e *Messanensis* → *Messina*.

Leggere «i Francesi» come il luogo Francia cambia le reti. Un etnonimo indica un gruppo di persone, non un
luogo: per questo il confronto lo mostra e un amministratore decide. Intanto può fissare la versione 5.
Le citazioni si correggono una per una con il modulo «Gruppi, luoghi e persone nelle citazioni» ([tipo-citazioni.md](tipo-citazioni.md)).

Pseudo-Iamsilla, versione 4 rispetto alla 1: stesso testo e 910 menzioni nuove.

## Validità rispetto allo schema dichiarato (REQ-VAL-11)

Un file TEI dichiara i suoi schemi con `<?xml-model href="…" schematypens="…"?>`. Per ogni file XML della
versione conservata (un file, ogni XML di un archivio zip o di una cartella) `rfm/schema.py` controlla:

- **RELAX NG** e **XML Schema**: con lxml (libxml2);
- **Schematron in XSLT 1** (o senza `queryBinding`): con lxml;
- **Schematron in XSLT 2 o 3**: non verificabile, perché il portale non ha un processore XSLT 2 libero già
  integrato. Lo si dice come anomalia informativa (`schema_non_verificabile`) e non conta né come valido né
  come non valido.

Gli schemi remoti si scaricano una volta e si conservano con impronta e data in `<archivio>/_schemi/`, così i
ricontrolli non dipendono dalla rete e si sa contro quale testo si è validato. Una connessione interrotta si
ritenta tre volte; se lo schema resta irraggiungibile è «non verificabile».

Uno schema con percorso relativo che il pacchetto non contiene si cerca in `rfm/config/schemi.json`. Per
esempio `tei_all.rng` → `tei_all.rng` dell'ultima versione delle Linee guida TEI P5. Il sostituto si dichiara
(`schema_sostituito`, informativa), perché la versione esatta usata dalla fonte non è nota.

La **conformità allo schema** è la quota di file validi rispetto a tutti gli schemi verificabili che dichiarano.
Senza schemi dichiarati o verificabili vale «non misurato» e non incide sull'esito. Ogni file non valido è
un'anomalia `schema_non_valido` (media) con i primi errori e la riga.

### Che cosa la validità non dice

Un file valido rispetta le regole che il suo autore si è dato, niente di più. Due codifiche TEI entrambe valide
possono rappresentare la stessa cosa in modi diversi: la validità permette lo scambio, non garantisce
l'interoperabilità ([Bauman 2011](https://doi.org/10.4242/BalisageVol7.Bauman01);
[Cummings 2019](https://doi.org/10.1093/llc/fqy071)). Per questo i connettori restano necessari, e la
conformità è un indicatore tra gli altri, non un giudizio sulla qualità scientifica dell'edizione.

### Prova sui dati reali

| Fonte | Schemi | Esito |
|---|---|---|
| Textor (Saba Malaspina 5 e 6, Pseudo-Iamsilla 1 e 4) | `textor.rng`, `textor.sch` (XSLT 2) | RELAX NG valido; Schematron non verificabile |
| Mezzogiorno medievale (ra04, 1.261 file) | `../../schema/tei_all.rng`, assente dal pacchetto | tutti validi rispetto a `tei_all` P5 4.12.0, dichiarato come sostituto |

Le prove sono del 13 dicembre 2026. Conformità: 1,0 per tutte le versioni.

## Dove si vede

- **Fonti → Qualità**: per la versione scelta, schema dichiarato (file controllati e validi, schemi verificati,
  sostituiti o non verificabili, primi errori) e confronto con la precedente (cifre, passaggi di tipo, gruppi,
  identificativi persi, indicatori peggiorati). L'etichetta «in uso» indica la versione usata da reti ed Esplora.
- **Amministrazione → Edizioni**, «versioni» sotto ogni edizione importata: tutte le versioni di ogni fonte con l'esito, la conformità allo schema
  e i cambiamenti rispetto alla precedente, nel testo e nella rete; per gli amministratori, la scelta della versione.
- **Revisione**: le anomalie del confronto e dello schema, da decidere come le altre.

API:

- `GET /api/fonti/versioni-in-uso/`;
- `POST /api/fonti/<id>/versione-in-uso/` con `versione` e `motivo`, solo amministratori;
- `GET /api/versioni/<id>/`, con i campi `schema` e `confronto`;
- `GET /api/versioni/<id>/rete-cambiata/`, i cambiamenti nella rete (`cambi`, vuoto per la prima versione).

## Si rielaborano solo i documenti cambiati (REQ-AGG-04)

Di ogni documento si conserva l'**impronta** di ciò che il connettore vi ha letto: testo dei passi, marcature con la scheda a
cui portano, relazioni marcate, date e metadati (`backend/apps/sources/mirata.py`). Il file e i numeri progressivi non
contano: una frase aggiunta all'inizio di una cronaca non cambia i libri che seguono.

| Quando | Documenti uguali | Documenti cambiati o nuovi |
|---|---|---|
| **Rilettura** (`rielabora_versione`, indici nuovi) | restano dove sono, con i loro numeri e tutte le decisioni | si rifanno, e le decisioni seguono il testo |
| **Versione nuova** | ciò che i moduli avevano trovato e nessuno ha ancora rivisto passa com'era | i moduli già usati sulla versione di prima li rileggono |

I moduli sono: nomi noti e date non marcati, coreferenza, relazioni dalle formule con titoli e atti. Prima, nella versione
nuova, nomi, date e coreferenza non rivisti andavano persi finché non si riavviava il modulo, e le relazioni si rileggevano
su tutta l'edizione. Le decisioni degli studiosi si portano da tutti i documenti, come si dice qui sotto.

Nel dubbio si rifà:
- un documento letto prima che si conservasse l'impronta, o con la chiave ripetuta nella fonte, conta come cambiato;
- se una voce della fonte porta ora a un'altra scheda, i documenti che la citano si rifanno;
- se un modulo ha cambiato versione, rilegge tutta l'edizione;
- `rielabora_versione --completa` rifà tutti i documenti.

L'esito nel catalogo delle edizioni dice quanti documenti sono uguali, cambiati, nuovi e tolti; il riepilogo intero è nella
versione (`meta.mirata`, `meta.rielaborazioni`).

**Limiti.**
- Il file si scarica, si legge e si controlla sempre per intero, e una versione nuova conserva tutti i suoi documenti: si
  risparmia il lavoro sui documenti, non la lettura.
- I nomi mai visti e le menzioni tra schede omonime non si cercano da soli nei documenti cambiati: per farlo rileggono tutto il
  portale e le proposte portano il nome di chi avvia il modulo. Quelle in attesa seguono la versione in uso.
- I risultati passati com'erano non tengono conto delle schede nate dopo: per quello si riavvia il modulo.
- In Mezzogiorno medievale una persona senza chiave ha un identificativo che dipende da quante menzioni la precedono
  nell'edizione: se cambia un documento prima, quelli dopo che ne contengono una contano come cambiati.

## Le decisioni seguono il testo

Relazioni riviste o aggiunte dal Lettore, indizi delle appartenenze, partecipazioni agli eventi, menzioni riviste, date del testo, concordanze e proposte di marcatura stanno
attaccate a un passo. Quando il testo si rifà, ogni passo si ritrova nello stesso documento
(`backend/apps/sources/conservazione.py`):

1. stesso posto e stesso testo;
2. stesso testo in un altro posto; le formule ripetute si ritrovano in ordine;
3. solo per il lavoro umano: testo cambiato di poco (somiglianza di almeno 0,8), se nessun altro passo gli somiglia
   quasi altrettanto. Una relazione chiede anche che il passo citi ancora le stesse schede; una menzione o una data che le
   stesse parole ci siano ancora.

Le soglie sono una scelta di partenza, non una misura fatta su versioni vere.

- **Rilettura** (`rielabora_versione`, indici nuovi): nei documenti rifatti le decisioni si spostano sul testo nuovo e restano le stesse righe.
- **Versione nuova**: riceve una copia delle decisioni, e quella di prima resta com'è. La copia si aggiorna quando la
  versione in uso cambia (esito deciso, versione fissata), perché nel frattempo si può aver lavorato ancora su quella di
  prima. Se la stessa relazione è stata decisa in entrambe, vale la decisione più recente. Le proposte di marcatura
  passano alla versione in uso.
- **Ciò che non si ritrova** non conta più, ma resta scritto con il passo com'era, la nota e chi l'ha deciso: pannello
  Django, «Decisioni non ritrovate». Gli amministratori ricevono una notifica.
- **Unioni di schede** e **schede rimesse nelle reti** a mano prevalgono sulle regole della validazione.

## Quando la fonte aggiornata contraddice una decisione (REQ-AGG-05)

Il passo c'è ancora, ma la fonte ha cambiato proprio ciò su cui qualcuno aveva deciso. È un confronto a tre, come quando si
uniscono due modifiche dello stesso testo ([Khanna, Kunal e Pierce 2007](https://doi.org/10.1007/978-3-540-77050-3_40)):
com'era la fonte quando si è deciso, che cosa si è deciso, che cosa dice la fonte adesso (`backend/apps/sources/conflitti.py`).

| La fonte, in quel punto | Che cosa succede |
|---|---|
| non è cambiata | vale la decisione |
| è cambiata e ora dice ciò che si era deciso | vale la fonte, nessun conflitto; lo stesso se non dice più ciò che si era rifiutato |
| è cambiata e dice un'altra cosa | **conflitto**: decide un amministratore |

| Conflitto | Quando | Intanto conta |
|---|---|---|
| Menzione convalidata o rinviata | la fonte riconduce le stesse parole a un'altra scheda, o non le marca più | la fonte: la decisione confermava una lettura che non c'è più |
| Menzione corretta o proposta accettata | la fonte marca quel punto in un modo diverso da prima e da quello scelto | la decisione |
| Relazione decisa o aggiunta dal Lettore | è cambiato il testo tra le due schede (con cinque parole prima e dopo), oppure il testo è lo stesso ma la fonte riconduce i nomi ad altre schede | la decisione |
| Data accettata di un passo | la fonte ha cambiato la data del documento, e quella del passo ora ne sta fuori | la decisione |

Maiuscole, punteggiatura e varianti grafiche (u/v, i/j) non contano come cambiamento del testo di una relazione. Le cinque
parole sono una scelta di partenza, non una misura fatta su versioni vere.

**Dove si decide.** Amministrazione → Proposte, tipo «Conflitti» ([proposte-coda.md](proposte-coda.md)): solo per le versioni
in uso. Gli amministratori ricevono una notifica quando la versione entra in uso o una rilettura ne trova di nuovi. Il motivo
è sempre obbligatorio, perché si scavalca il lavoro del curatore dell'edizione o di chi aveva deciso.

- **Tieni la decisione**: vale anche sul testo aggiornato. Una menzione torna alla scheda scelta.
- **Segui la fonte**: vale ciò che la fonte dice adesso. Una marcatura accettata lascia il posto a quella della fonte e la
  proposta risulta rifiutata; una relazione convalidata è rifiutata e una rifiutata torna da rivedere; la data del passo si
  toglie. La versione di prima resta com'era.

**Chi mette a posto il punto altrove ha già scelto.** Il conflitto si chiude da sé, con lo stato «risolto altrove» e il motivo,
e si ritrova tra gli «Accettati» della casella, quando (`chiudi_superati`):
- le parole sono state marcate di nuovo dal Lettore, con la scheda decisa, quella della fonte o una terza;
- la scheda decisa e quella che dà la fonte sono state unite;
- la relazione è stata convalidata, corretta o rifiutata di nuovo, o il passo cita di nuovo le sue schede e il testo non è cambiato;
- la data del passo e quella del documento non si contraddicono più.

Per una relazione conta solo ciò che marca la fonte: i nomi aggiunti dal portale (proposte accettate, coreferenze) tornano sul
passo dopo le relazioni, e fino al 26 dicembre 2026 a ogni rilettura parevano spariti e aprivano un conflitto che non c'era. La
migrazione `factoids.0012` chiude quelli rimasti.

La scelta resta dopo una rilettura e nelle versioni seguenti: si torna a chiedere solo se la fonte cambia ancora in quel
punto. Un conflitto ancora aperto passa alla versione dopo, con ciò che la fonte diceva all'inizio.

**Anomalie di data.** Una decisione su un'anomalia passa alla versione nuova, ma non se riguarda la data di un documento che
la fonte intanto ha cambiato: valeva per un'altra data. L'anomalia resta da rivedere e in Revisione si legge che cosa si era
deciso e come è cambiata la data.

Le decisioni sulle relazioni prese in Revisione, da un'anomalia, si rivedono lì e non diventano conflitti. Unioni e
separazioni di schede non dipendono da un passo: quelle fatte a mano prevalgono sempre.

`python manage.py controlla_riletture` legge soltanto, ed elenca le tracce di ciò che si è perso nelle riletture fatte prima
del 23 dicembre 2026, quando relazioni aggiunte o corrette, date, concordanze e nomi convalidati non si conservavano.

## Che cosa manca

- Schematron in XSLT 2: servirebbe un processore libero (per esempio SaxonC-HE, MPL 2.0, o la libreria
  pyschematron, GPL-3.0-or-later). Va valutato a parte, per peso delle dipendenze.
- Riancoraggio delle annotazioni ai passi molto cambiati, con una proposta da confermare (REQ-AGG-03): oggi restano
  nell'elenco delle decisioni non ritrovate.
- Una data di un passo riscritta dalla fonte in un altro modo non diventa un conflitto: resta tra le decisioni non ritrovate.
