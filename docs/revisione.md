# Revisione delle fonti

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

La revisione raccoglie le anomalie trovate dai controlli, edizione per edizione o sull'intera base (REQ-VAL-G4),
e serve a due cose: decidere **quale versione di ogni fonte usa il portale** e **che cosa fare di ciascuna anomalia**.
Dal 19 dicembre 2026 sta in una pagina sola, pensata per moltissime edizioni (REQ-UI-34). Richiesta di Alessandro
De Troia del 15 dicembre 2026: con tante edizioni la coda era inservibile, e non era chiaro a che cosa servissero
l'esito e le decisioni.

## La pagina (REQ-UI-34)

In alto, cinque numeri che sono anche filtri: **Attive** (le edizioni in uso e le versioni nuove trattenute, la
scelta predefinita), **Da ammettere**, **Segnalate**, **Da rivedere**, **Tutte** (anche versioni precedenti,
rifiutate e delle fonti scollegate). Se ci sono versioni da ammettere, un avviso lo dice
e le mostra con un clic.

Sotto, le dieci edizioni con più anomalie da rivedere (a parità, prima le segnalate, poi per nome), così il dettaglio
resta vicino anche con moltissime edizioni (richiesta di Alessandro De Troia del 22 dicembre 2026). Le altre si
raggiungono con le pagine, la ricerca per nome della fonte o del portale e la scelta del gruppo. Con «Tutte», le
versioni non attive vengono dopo le attive. Ogni riga dice che cosa è quella versione per il portale: «in uso», «trattenuta» (con la
versione che si usa intanto), «precedente», «rifiutata», «scollegata».

Aprendo un'edizione (anche dall'indirizzo, `/revisione?versione=<id>`, come nelle notifiche):
- una frase dice che cosa usa il portale;
- gli amministratori ammettono, ammettono con riserva o rifiutano la versione, con la motivazione, e decidono in
  blocco le anomalie da rivedere («Vanno bene», «Escludi»), anche per tutto il gruppo; ricontrollano l'edizione;
- le statistiche di qualità si aprono a richiesta.

Sotto ancora le anomalie: quelle dell'edizione aperta oppure, senza edizione, quelle delle edizioni in uso e
dell'intera base. Filtri: gravità, stato (da rivedere, riviste, non più rilevate, tutte), solo le segnalate,
ricerca nel testo.

Le scelte seguono «prima la panoramica, poi filtri e dettagli a richiesta» (Shneiderman 1996,
[doi:10.1109/VL.1996.545307](https://doi.org/10.1109/VL.1996.545307)). Ogni azione dice prima che cosa farà
(feedforward: Vermeulen et al. 2013, [doi:10.1145/2470654.2466255](https://doi.org/10.1145/2470654.2466255)).
Le due viste «Consulta» e «Decidi» non ci sono più: ognuno vede le azioni che può fare, sul posto (REQ-UI-28).

## Molte cose insieme (REQ-UI-35)

Richiesta di Alessandro De Troia del 20 dicembre 2026: con tante righe era difficile rivedere molte cose insieme e
scegliere le modifiche da lanciare tutte assieme.

**Anomalie.** Ogni anomalia è una riga compatta: gravità, messaggio, segnalazioni, stato. Un clic sul messaggio apre
il dettaglio (che cosa indica, segnalazioni, scelte). Chi può decidere o segnalare ha una casella per riga:
- clic su una casella: quella riga; clic con il tasto Maiuscolo: tutte le righe tra l'ultima scelta e questa;
- la casella in testa: tutta la pagina; poi «Scegli tutte le N che rispondono ai filtri», come nelle caselle di posta;
- «Per regola» raggruppa le anomalie per regola e gravità, le più numerose prima, con un esempio, quante sono e in
  quante edizioni: si apre un gruppo per rivederlo e lo si sceglie intero con la sua casella.

Con qualcosa di scelto, in basso compare una barra: quante sono e le decisioni. Una decisione non parte subito:
prima un'anteprima dice che cosa cambierà, per tipo (per esempio «280 schede: non contano più in reti…»), e quante
anomalie si salteranno perché quella scelta non vale per loro. Poi si conferma con la motivazione. Oltre mille
anomalie la decisione va in coda e si segue tra le attività in corso, interrompibile; oltre duemila l'anteprima è
una stima da un campione. Al più 20 000 in una volta. Chi ha un account fa lo stesso, ma segnala.

Con un'edizione di un gruppo aperta, «Tutto il gruppo insieme» mostra le anomalie di tutte le edizioni in uso del
gruppo e decide l'esito per tutte.

**Edizioni.** Gli amministratori scelgono più edizioni con le caselle dell'elenco e le ammettono, ammettono con
riserva o rifiutano in una volta, con una motivazione.

Fondamenti: prima la panoramica, poi il dettaglio (Shneiderman 1996,
[doi:10.1109/VL.1996.545307](https://doi.org/10.1109/VL.1996.545307)); dire l'effetto prima dell'azione (Vermeulen
et al. 2013, [doi:10.1145/2470654.2466255](https://doi.org/10.1145/2470654.2466255)); per le operazioni grandi,
conferma esplicita e possibilità di tornare indietro (Norman 1983,
[doi:10.1145/2163.358092](https://doi.org/10.1145/2163.358092)): ogni decisione si annulla cambiandola.

## L'esito fa da cancello (REQ-VAL-G8)

Il portale usa **l'ultima versione ammessa** di ogni fonte, cioè accettata o accettata con riserva.
- Una versione nuova in quarantena o in attesa resta **trattenuta**: il portale continua a usare quella di prima
  finché un amministratore non la ammette. Gli amministratori ricevono una notifica che porta all'edizione.
- Una versione rifiutata non entra mai.
- La prima versione di una fonte entra comunque, anche se non ancora ammessa, con il suo esito in vista.
- Una versione fissata a mano da un amministratore (REQ-AGG-08) vale sopra tutto.

## Che cosa fa una decisione (REQ-VAL-G9)

Ogni anomalia offre solo le scelte che hanno senso per ciò che indica, e ciascuna dice il suo effetto prima di
confermare:

| L'anomalia indica | Va bene | Rinvia | Escludi | Unire o dividere |
|---|---|---|---|---|
| una scheda | la scheda resta e conta | fuori da reti, Esplora e analisi finché non si decide | fuori da reti, Esplora e analisi; resta visibile come «esclusa» | |
| una scheda che forse riunisce più persone | la scheda resta intera | come sopra | come sopra | «Dividi»: ogni gruppo di attestazioni diventa una scheda sua ([schede-da-dividere.md](schede-da-dividere.md)) |
| due schede | restano come sono ora, unite o separate | | | le due schede si uniscono subito (si annulla dalla scheda) |
| la data di un documento | la data resta e conta | la data resta da parte finché non si decide | la data si mette da parte: il documento eredita quella della fonte | |
| un'affermazione (fattoide) | resta | «rinviata»: in sospeso, fuori dalle relazioni, ancora tra quelle da decidere | rifiutata, fuori dalle relazioni | |
| nulla di preciso (un'osservazione sull'edizione o sulla base) | presa visione | | | |

Ogni effetto si annulla cambiando la decisione. Le decisioni passano alle versioni successive della stessa fonte,
con il loro effetto, e si rimettono dopo una rielaborazione. In blocco, «Rinvia» ed «Escludi» saltano le anomalie che non
indicano nulla da escludere, che restano da rivedere. Le decisioni prese prima di queste regole restano come erano,
senza effetto nuovo.

### Adattare e tenere entrambi (REQ-VAL-D1)

Sono le decisioni predefinite che l'importazione applica alle schede. Dal 23 dicembre 2026 si possono anche scegliere e
cambiare nella revisione, e i dati seguono.

| Decisione | Dove si offre | Effetto |
|---|---|---|
| **Adattare** | dove il controllo propone una correzione tra schede: voce di rinvio («X vd. Y»), variante di un luogo («oggi …»), riconduzione a catena | la variante si riconduce alla scheda principale indicata dal controllo |
| **Tenere entrambi** | negli stessi casi e su ogni coppia di schede | le schede sono distinte: se l'importazione, «adattare» o «unire» le aveva unite si separano |

- «Unire» sceglie la scheda principale con i criteri del modulo «abbinamento-persone»; «adattare» usa il verso indicato
  dalla fonte, e rovescia un'unione fatta nel verso opposto.
- Separando, le varianti che l'unione aveva spostato tornano alla loro scheda. Le forme del nome arrivate con la variante
  si tolgono dalla principale, tranne per le unioni fatte prima del 23 dicembre 2026, che non le avevano registrate.
- Ciò che si decide vale anche dopo: rielaborazioni, versioni nuove e unione automatica non riuniscono schede tenute
  distinte. Una rielaborazione non annulla nemmeno un'unione o una separazione fatta più tardi dalla scheda.
- Se le due schede sono entrambe ricondotte a una terza, «tenere entrambi» non indovina quale staccare: lo dice, e si
  separa dalla scheda. In blocco quella coppia si salta.
- Due luoghi tenuti distinti con lo stesso identificativo esterno possono comparire anche come «identificativo condiviso»
  nei controlli dell'intera base: è un'altra domanda, a quale dei due appartiene.
- Altre correzioni predefinite («adattare» per coordinate non valide, URI segnaposto, menzioni senza `@sameAs`, luoghi con
  riferimento locale) si fanno leggendo la fonte e non hanno un'alternativa da scegliere. Per una voce senza menzioni
  «tenere entrambi» equivale a «va bene».
- Le reti già calcolate e salvate restano come erano: vanno ricalcolate.

### Fuori dalle reti finché qualcuno lo trattiene (REQ-VAL-D7)

«Rinvia» ed «Escludi» tengono il dato fuori dalle reti, sia come decisione predefinita dell'importazione sia come
decisione di uno studioso. «Rinvia» dice che non si sa ancora: le anomalie rinviate si ritrovano nella revisione con
lo stato «rinviate».

- Lo stesso dato può essere trattenuto da più anomalie, per esempio una data che discorda sia con l'indizione sia con
  l'anno di regno. Rientra solo quando **nessuna** lo trattiene più: dopo «Va bene» la revisione dice quali restano.
- «Va bene» rimette in rete anche una scheda che era stata esclusa all'importazione. Non annulla invece
  un'esclusione che viene da una proposta accettata, né un rifiuto dato nella coda delle relazioni.
- Se è esclusa la scheda principale, restano fuori anche le menzioni delle varianti ricondotte a lei. Una decisione
  personale «includi» vale comunque nella propria vista.
- Le menzioni e le relazioni rifiutate o rinviate non entrano in reti, Esplora e API pubblica delle reti.
- Le reti già calcolate e salvate restano come erano: vanno ricalcolate.
- Confermare in blocco le decisioni predefinite lascia i dati come l'importazione li ha messi; solo un'affermazione
  con «rinviare» o «rifiutare» predefinito esce dalle reti in quel momento.

Un rinvio su una **coppia** di schede non si offre: le due schede restano separate finché non si uniscono.

## Chi vede, chi segnala, chi decide (REQ-VAL-G5)

| Azione | Chiunque | Con un account | Amministratore |
|---|:-:|:-:|:-:|
| Vedere edizioni, anomalie, segnalazioni, statistiche, controlli | sì | sì | sì |
| Segnalare che cosa fare di un'anomalia (scelta + motivazione), cambiarla o ritirarla | | sì | |
| Decidere un'anomalia, decidere in blocco | | | sì |
| Ammettere o rifiutare una versione, decidere l'esito | | | sì |
| Rieseguire i controlli (tutti o di una sola edizione) | | | sì |
| Importare fonti e aggiornarle dai portali (REQ-CON-09) | | | sì |

Ogni persona ha al più una segnalazione per anomalia: inviarla di nuovo la aggiorna. Le segnalazioni restano anche
dopo la decisione, come storia. L'amministratore può partire da una segnalazione: stessa scelta, motivazione che
cita chi l'ha proposta. La decisione registra chi l'ha presa.

API:
- `GET /api/versioni/revisione/?stato=attive|trattenute|segnalate|da_rivedere|tutte&q=&gruppo=&pagina=`: elenco con
  `riepilogo`, `gruppi`, `results`; `GET /api/versioni/<id>/revisione/`: una sola edizione;
- `GET /api/anomalie/` con `version`, `in_uso=true`, `severity`, `decision_status`, `attiva`, `segnalate=true`, `q`;
  ogni anomalia porta `oggetto` e `scelte` (decisione, etichetta, effetto);
- `POST /api/anomalie/<id>/segnala/` con `{decision, reason}` o `{ritira: true}` (accesso richiesto);
- `GET /api/anomalie/gruppi/` con gli stessi filtri (più `gruppo` e `regole`): gruppi per regola e gravità;
- `POST /api/anomalie/selezione/` con `{ids?, filtri?, decision, reason, prova?}`: decisione (amministratori) o
  segnalazione (gli altri) su tutte le scelte; `prova: true` è l'anteprima; oltre mille risponde 202 con `task`;
- solo amministratori: `POST /api/versioni/esito-in-blocco/` con `{ids, esito, motivazione}`;
  `POST /api/anomalie/<id>/decide/` (risponde anche con `effetto`),
  `POST /api/anomalie/decidi-in-blocco/` (`accettare`, `rifiutare` o `conferma`; risponde con `decise` e `saltate`),
  `POST /api/versioni/<id>/esito/`, `POST /api/versioni/<id>/ricontrolla/`, `POST /api/controlli/`.

## Statistiche di qualità di un'edizione (REQ-VAL-G6)

Aprendo un'edizione, «Statistiche di qualità» si apre a richiesta
(`GET /api/versioni/<id>/statistiche/`, calcolata una volta e tenuta finché l'edizione non si rielabora):

- **indicatori della valutazione** con il loro livello;
- **documenti**: quanti, quanti datati, anni coperti, frasi;
- **menzioni**: per documento, quante lette nel testo e quante inferite, certezza, quante riviste;
- **persone, luoghi, gruppi**: schede, quota identificata con un archivio di autorità (le chiavi interne della
  fonte non contano), luoghi con coordinate, schede citate una sola volta, provvisorie, le più citate;
- **relazioni**: quelle dichiarate dalla fonte e la rete delle persone per co-presenza nella frase (legami,
  densità, parti separate, quota nella parte maggiore, persone senza legami);
- **archivi di autorità** usati e ciò che il **connettore** ha registrato all'importazione.

Sopra le schede, avvertenze a frasi fisse quando un valore passa una soglia dichiarata in
`frontend/src/qualita.ts` (per esempio meno della metà dei documenti datati, più della metà delle menzioni
inferite, meno del 20% delle persone identificate, più del 70% citate una sola volta, parte maggiore della rete
sotto il 30%). Non sono un giudizio sull'edizione: dicono che cosa le reti possono dire con questi dati.

Le dimensioni seguono la distinzione tra qualità intrinseca e qualità per l'uso (Wang, Strong 1996,
[doi:10.1080/07421222.1996.11518099](https://doi.org/10.1080/07421222.1996.11518099)); l'attenzione a
frammentazione e schede citate una volta viene dalla verifica dell'affidabilità delle misure di centralità con fonti
storiche frammentarie (Düring 2016, [doi:10.1093/oso/9780198748519.003.0011](https://doi.org/10.1093/oso/9780198748519.003.0011)).
