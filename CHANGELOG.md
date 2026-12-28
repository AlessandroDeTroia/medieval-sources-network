# Novità

I numeri seguono il [versionamento semantico](https://semver.org/lang/it/): fino alla 1.0 l'interfaccia, l'API e il
modello dei dati possono ancora cambiare da una versione all'altra. La versione citata nella pagina «Come citare» e
nelle citazioni di Esplora è quella di [CITATION.cff](CITATION.cff). Lo stato di ogni funzione è nel
[catalogo dei requisiti](docs/requisiti.yml).

## Dopo la 0.5.0

- Tutti i moduli di arricchimento tengono conto delle decisioni già prese, delle unioni e delle divisioni: un'unione rifiutata, una separazione, un tipo scelto a mano o una citazione rivista valgono anche dopo che una scheda è stata ricondotta a un'altra. Le proposte dei moduli che una decisione ha superato escono da sole dalla casella; quelle scritte da una persona restano. Si ripropone solo ciò che cambia nel testo di una versione nuova ([docs/decisioni-e-moduli.md](docs/decisioni-e-moduli.md)). La base di dati non cambia; basta ricostruire il backend.
- «Verso Textor» torna a caricare le proposte: ogni segnalazione dei controlli già rivista costava tre letture della base di dati, e con molte edizioni la pagina restava su «Carico…». Basta ricostruire il backend; la base di dati non cambia.
- Amministrazione sul telefono: le schede si vedono tutte, con icona e nome, su più righe. In alcuni browser le icone si riducevano a niente e la fila restava vuota. Il numero delle proposte nella barra in basso non copre più l'ingranaggio. Basta ricostruire l'interfaccia.
- Esplora torna a disegnare la rete quando tra le schede ci sono parentele di persone vissute avanti Cristo: la durata dei legami si fermava sugli anni negativi di Wikidata, con un errore 500 anche senza periodo. Basta ricostruire il backend; la base di dati non cambia.
- Pagina «Suggerimenti», aperta a tutti: si scrive a chi cura il portale con nome, cognome, indirizzo email e, se si vuole, istituto. Una protezione antispam senza immagini da riconoscere né servizi esterni ferma gli invii automatici. Gli amministratori ricevono una notifica e li leggono in Amministrazione → Suggerimenti ([docs/suggerimenti.md](docs/suggerimenti.md)). La base di dati va migrata; interfaccia e backend vanno ricostruiti insieme.
- Esplora, periodo: le due caselle e la linea del tempo sono la stessa scelta. Le maniglie della striscia in basso sono l'inizio e la fine del periodo e scrivono gli anni nelle caselle, e viceversa. Una casella vuota non mette limiti da quel lato. Dove quasi tutti i documenti hanno solo una data ereditata, il periodo comprende anche quelli, con un avviso: prima restava un solo nodo.
- Gli arricchimenti non ripropongono più ciò che si è già deciso. In un passo con più date si accettano tutte: la prima è la data del passo, le altre restano registrate come lette bene. Le decisioni sulle relazioni, lette nel testo o da Wikidata, valgono anche dopo l'unione di due schede. La casella mostra le date delle sole versioni in uso. La base di dati va migrata.
- Esplora, periodo: i legami hanno una durata. La fedeltà vale fino alla morte o alla rottura, la parentela finché sono in vita entrambi, il resto solo negli anni attestati; un legame già finito o non ancora cominciato non conta. Da «durata dei legami», accanto al periodo, le regole si cambiano e si guardano da soli i legami attivi o le parentele. Le reti salvate prima non cambiano ([docs/durata-legami.md](docs/durata-legami.md)). Interfaccia e backend vanno ricostruiti insieme.
- Sul telefono notifiche e attività in corso si aprono in un foglio in basso, largo quanto lo schermo: prima uscivano dal bordo sinistro. Si chiudono con la X o toccando fuori, e i pulsanti per interrompere un lavoro si toccano col dito.
- Esplora: scelta una persona dall'elenco di un luogo, o da un altro elenco del riquadro, il grafo la porta al centro invece di restare vuoto. Se la rete ridotta non la disegna, le si stringe intorno.
- Esplora, «Che cosa vuoi capire?»: «Tempo» dice chi sta al centro periodo per periodo e chi vi entra; «Luoghi» dice quali luoghi legano più persone e accende la rete tra luoghi; «Relazioni» mette in risalto chi ha più relazioni dichiarate. Gli indirizzi salvati restano validi.
- Esplora, modalità avanzata: quanti nodi e legami si vedono lo dice solo la testata, che conta a parte chi è senza legami; se ne è disegnata una parte, una nota dice quant'è grande la rete intera.
- «Le mie decisioni sulle schede» si apre da Esplora, dalla scheda e dal menu dell'utente. Da lì si vedono tutte, si annullano e si propongono agli amministratori, anche più insieme, e si legge l'esito ([docs/decisioni-personali.md](docs/decisioni-personali.md)). Interfaccia e backend vanno ricostruiti insieme.
- La vista «Analisi» torna a scorrere nel suo riquadro: il testo finiva sopra i filtri attivi e la linea del tempo.
- Esplora si apre con rete e mappa affiancate; una vista scelta resta nell'indirizzo.
- Le relazioni hanno una gerarchia: «parente di sangue di» comprende figli, fratelli e nipoti, «ha autorità sul luogo» uffici e signorie. In Esplora un livello acceso si restringe a un tipo dalla legenda dei legami, con il numero di coppie accanto; in Amministrazione → Proposte si filtrano le relazioni allo stesso modo ([docs/gerarchia-relazioni.md](docs/gerarchia-relazioni.md)). Interfaccia e backend vanno ricostruiti insieme.
- Nelle cronache latine «Relazioni dalle formule» legge anche chi fa che cosa a chi: catture, battaglie, giuramenti, ribellioni, aiuti, richieste, ambascerie, con la direzione e il segno (aiuto o ostilità). Due livelli nuovi in Esplora, «influenza» e «comunicazione». Sono inferenze da rivedere e una piccola parte di ciò che le cronache raccontano ([docs/relazioni-dalle-cronache.md](docs/relazioni-dalle-cronache.md)). Per averle va riavviato il modulo; interfaccia e backend vanno ricostruiti insieme.
- I conflitti con la fonte già messi a posto escono dall'elenco: si chiudono da sé quando il punto si corregge dal Lettore, dalle relazioni o unendo due schede. Una rilettura non apre più conflitti che non ci sono sulle relazioni di nomi aggiunti dal portale. La base di dati va migrata: la migrazione chiude quelli rimasti ([docs/versioni-e-schema.md](docs/versioni-e-schema.md)).
- Nuovo modulo «Gruppi, luoghi e persone nelle citazioni»: trova, citazione per citazione, i popoli marcati come luoghi («Gallicorum» ricondotto alla Francia), i luoghi marcati come popoli e qualche persona marcata come luogo, dalla forma latina, dalle parole vicine e da Wikidata. Ogni correzione è una proposta da decidere; il gruppo che manca («Francesi») nasce una volta sola ([docs/tipo-citazioni.md](docs/tipo-citazioni.md)). La base di dati non cambia; interfaccia e backend vanno ricostruiti insieme.
- Importando una fonte, un gruppo e un luogo con lo stesso elemento Wikidata restano due schede: i «Greci» non finiscono più sull'Impero bizantino. Le schede già unite non si dividono da sole: si correggono con le proposte di «Gruppi, luoghi e persone nelle citazioni» ([docs/tipo-citazioni.md](docs/tipo-citazioni.md)).
- I comandi per riposizionare i nodi della rete ci sono anche nella modalità base.
- Quando una fonte si aggiorna si rielaborano solo i documenti cambiati: gli altri restano com'erano, e nella versione nuova passano anche nomi, date e relazioni trovati dai moduli e non ancora rivisti, che prima andavano ricercati da capo. `rielabora_versione` fa lo stesso; con `--completa` rifà tutto ([docs/versioni-e-schema.md](docs/versioni-e-schema.md)). La base di dati va migrata, poi conviene lanciare una volta `rielabora_versione --tutte`.
- Conflitti con la fonte aggiornata: quando una versione nuova cambia proprio ciò su cui si era deciso, la casella delle proposte mette a confronto la fonte di prima, la decisione e la fonte di adesso, e si sceglie quale vale. La scelta resta nelle versioni seguenti ([docs/versioni-e-schema.md](docs/versioni-e-schema.md)). La base di dati va migrata.
- Le sezioni di Esplora si allargano e si restringono trascinandone i bordi, e il browser ricorda le misure; al computer rete e mappa partono più grandi.
- Nella rete di Esplora i legami diventano più trasparenti e sottili quando sono tanti; quelli più ripetuti nelle fonti, e quelli di chi si sceglie, restano leggibili.
- I nomi nel grafo di Esplora non si sovrappongono più: ognuno cerca un posto libero attorno al suo nodo, ha un fondo che lo stacca dai legami e cresce avvicinandosi. Dove la rete è fitta si leggono i più importanti, gli altri compaiono con lo zoom.
- Nelle reti grandi di Esplora i nodi al centro sono più distanziati e si coprono molto meno.
- Esplora riconosce chi compare negli atti per la sua funzione, come sovrani, notai, giudici e cancellieri, dal ruolo e dalla frequenza. Nessuno esce da solo: «senza presenze d'ufficio» li toglie, e dice chi manca; nella modalità avanzata si leggono i motivi, si sceglie chi tenere e si confronta la stessa rete con e senza di loro ([docs/presenze-ufficio.md](docs/presenze-ufficio.md)). La base di dati non cambia; interfaccia e backend vanno ricostruiti insieme.
- Sulla mappa di Esplora la «Rete tra luoghi» accesa non allarga più il riquadro dei legami: la soglia si cambia aprendolo.
- Esplora sul telefono: la rete si vede subito, con la mappa appena sotto; filtri e scheda di chi si tocca si aprono in un foglio sopra il disegno, i nodi si scelgono col dito.
- Esplora risponde più in fretta: scelta una persona o un luogo, grafo e mappa si aggiornano insieme in circa 50 millesimi di secondo sul computer; sul telefono il tempo scende di circa un terzo ([docs/persone-e-luoghi.md](docs/persone-e-luoghi.md)).
- Con il portale riservato si possono aprire a tutti, in sola lettura, anche le schede e le fonti con il lettore: `MSN_SEZIONI_PUBBLICHE=esplora,schede,fonti`. Ai visitatori non escono note, nomi di revisori, proposte e dati rifiutati; il testo intero si legge solo se la licenza dell'edizione lo permette. Le schede aperte entrano nei motori di ricerca, tranne quelle quasi vuote (`MSN_INDICE_MENZIONI`).
- Pagina «Qualità dei dati», da Fonti e corpus: indicatori di tutto il portale, delle raccolte e dei gruppi, e schede di qualità di corpus e reti con contenuto, limiti, controlli FAIR, licenze e versioni, da scaricare in testo e in JSON-LD. La scheda di una rete si apre dall'esportazione di Esplora ([docs/qualita.md](docs/qualita.md)). Interfaccia e backend vanno ricostruiti insieme.
- La bibliografia sui centri di potere di oggi comprende anche studi investigativi e fonti giuridiche, con una tabella di ciò che si può trasferire alle fonti medievali e di ciò che no ([docs/bibliografia-centri-di-potere.md](docs/bibliografia-centri-di-potere.md)).
- «Relazioni dalle formule» legge anche chi possiede o riceve un feudo o dei beni in un luogo, e chi vi è presente: soggiorni, arrivi, assedi, battaglie, morti e chi dà l'atto. Sono inferenze da rivedere e due voci nuove nella legenda della mappa di Esplora ([docs/relazioni-dalle-fonti.md](docs/relazioni-dalle-fonti.md)). Per averle va riavviato il modulo.
- Appartenenze ai gruppi ed eventi con più partecipanti. Dal Lettore un amministratore registra chi fa parte di un gruppo, con ruolo, periodo e i passi che lo provano o lo contraddicono, e chi prende parte a battaglie, assemblee e giuramenti. Un titolo o un giuramento da solo resta un indizio; comparire insieme non lo è mai. Si leggono nelle schede ([docs/gruppi-ed-eventi.md](docs/gruppi-ed-eventi.md)). La base di dati va migrata; interfaccia e backend vanno ricostruiti insieme.
- Esplora: sotto ogni frase della lettura si leggono la misura, la soglia che ne ha scelto le parole, che cosa è incerto e, aprendo «Passi delle fonti», i passi da cui viene, con il collegamento al lettore. Nodi nascosti dai filtri e date incerte sono detti accanto alle frasi. Tolte da «In evidenza» le interpretazioni storiche automatiche: spettano allo studioso ([docs/comprensione-delle-reti.md](docs/comprensione-delle-reti.md)).
- «Verso Textor» propone ai curatori, come suggerimenti, anche i nomi marcati sulla persona sbagliata o da non marcare, le voci dell'indice unite in Revisione, i tipi sbagliati, le relazioni marcate da rivedere e le segnalazioni dei controlli. Un'unione accettata e poi annullata non resta più tra le proposte da inviare ([docs/connettore-textor.md](docs/connettore-textor.md)).
- Il lettore mostra in testa titolo, curatori, licenza e rimando all'edizione.
- Nuovi controlli sui dati che si contraddicono: genealogie in cerchio, relazioni che si escludono, più padri per la stessa persona, date di vita incompatibili tra parenti, luoghi con coordinate lontane da dove il nome o i passi li mettono. In Revisione ogni caso apre le schede collegate e i passi da leggere ([docs/coerenza-dati.md](docs/coerenza-dati.md)).
- Da Fonti e corpus un amministratore scarica le correzioni decise su un'edizione, da mandare ai suoi curatori: nomi, date, voci dell'indice, relazioni e difetti, ognuno con il passo, la proposta e il motivo, in una pagina da leggere o in una tabella ([docs/correzioni-curatori.md](docs/correzioni-curatori.md)). Interfaccia e backend vanno ricostruiti insieme.
- Gli atti si leggono con i loro partecipanti, ruolo per ruolo: autore, destinatario, beneficiario, esecutore, giudice, notaio, cancelliere e testimoni, riconosciuti dalle formule del testo, nel Lettore e nelle schede. Chi è soltanto citato resta a parte. Dei testimoni si può dire se sono della cerchia dell'autore o del beneficiario. Sono inferenze da rivedere, e molte persone restano senza ruolo. Dopo l'aggiornamento va riavviato «Relazioni dalle formule» ([docs/titoli-e-ruoli.md](docs/titoli-e-ruoli.md)).
- La cache ha un tetto di memoria (`MSN_CACHE_MEMORIA`, 512 MB).
- Si importano anche le edizioni con un codice più lungo di 50 caratteri: in Textor sono 464. L'aggiornamento allunga una colonna della base, senza toccare i dati.
- Motori di ricerca: la presentazione del progetto si legge anche senza JavaScript, i collegamenti condivisi hanno un'immagine, il DOI è nei dati strutturati, gli indirizzi inesistenti rispondono 404 e il `noindex` delle pagine di servizio si può leggere. Interfaccia e backend vanno ricostruiti insieme: `docker compose up -d --build`.
- Titoli e uffici delle persone («cavaliere», «notaio», «giudice») si leggono accanto ai nomi, anche quando il passo non dice dove. Con le partecipazioni agli atti entrano nella casella delle proposte, dove si convalidano, si rifiutano o si correggono, e nelle schede ([docs/titoli-e-ruoli.md](docs/titoli-e-ruoli.md)). La base di dati va migrata; per avere i titoli va riavviato «Relazioni dalle formule».
- Le pagine non si spostano più mentre si aprono.
- Esito delle proposte a Textor letto nel formato delle risposte vere: una proposta chiusa dai curatori non si chiede più ogni notte, l'avviso arriva solo se una voce è stata decisa, e si vede se i curatori l'hanno modificata e quando.
- `stato_textor --mostra` stampa com'è fatta la risposta di Textor sulle proposte, senza chiave né testi.
- Il catalogo di Textor torna intero: l'elenco si legge dall'API di Textor e non dalla pagina della biblioteca, che mostra solo le prime 60 edizioni e faceva risultare le altre «non più elencate». Un elenco interrotto o parziale di un portale non cambia più il catalogo ([docs/connettore-textor.md](docs/connettore-textor.md)).
- La parte pubblica si legge anche in inglese, tedesco e francese, ognuna con i suoi indirizzi (`/en/`, `/de/`, `/fr/`); la lingua si sceglie dalla testata. Le traduzioni aspettano la revisione di studiosi ([docs/lingue.md](docs/lingue.md)). Interfaccia e backend vanno ricostruiti insieme.
- Con più domini l'indirizzo canonico resta quello di `MSN_URL_PUBBLICO` anche dopo l'esecuzione del JavaScript.
- Le schede identificate dichiarano ai motori di ricerca il loro elemento di Wikidata.
- «Relazioni dalle formule» lega le persone anche ai gruppi (re, duchi, maestri, membri di un ordine) e riconosce fedeli, vassalli e cavalieri, compreso «fidelis noster» verso chi emette l'atto. Se un'edizione marca già le relazioni, si importano come asserzioni della fonte. La copertura è misurata su passi letti a mano: il modulo trova una parte piccola di ciò che le fonti dicono ([docs/relazioni-dalle-fonti.md](docs/relazioni-dalle-fonti.md)). Per averle va riavviato il modulo.
- Chi ha un account scarica da Esplora la rete com'è disegnata in GraphML, GEXF e CSV e, con i livelli delle relazioni accesi, nei formati a più livelli, anche per muxViz e multinet. Senza account non si scarica più nessuna rete, nemmeno in CSV; citazione, indirizzo e scheda restano aperti a tutti. Nei CSV le colonne `inferite`, `etichetta sorgente` ed `etichetta destinazione` si chiamano ora `menzioni_inferite`, `etichetta_sorgente` ed `etichetta_destinazione`, come nelle reti salvate ([docs/esporta.md](docs/esporta.md)).
- La scelta della lingua ha l'aspetto degli altri comandi della testata: un globo con la sigla e una tendina, con la spunta sulla lingua in uso.
- «Nomi e date non marcati» riconosce anche nomi mai visti: impara dalle edizioni già marcate, misura quanto sbaglia e propone una scheda nuova per ogni nome, da decidere in Amministrazione → Proposte ([docs/non-marcati.md](docs/non-marcati.md)).
- Ogni relazione distingue tre date: quella del fatto, quella del documento che lo attesta e quella della redazione dell'opera, con intervallo e certezza. Una data accettata in un passo vale per i fatti che racconta, e chi amministra può scriverla a mano; con un periodo scelto, i legami dichiarati di Esplora contano negli anni del fatto ([docs/tre-date.md](docs/tre-date.md)). L'aggiornamento cambia la base di dati; interfaccia e backend vanno ricostruiti insieme.
- Le date lette nel testo tengono conto dello stile dell'anno (Natività, Incarnazione, bizantino e altri), secondo il luogo o la cancelleria; dove lo stile è incerto la proposta è un intervallo. Le date normalizzate dagli editori non cambiano ([docs/stili-anno.md](docs/stili-anno.md)).
- La scheda di una persona ha la linea del tempo: menzioni datate delle fonti accanto a nascita, morte, cariche ed eventi degli archivi esterni, con le provenienze distinte e le incoerenze segnalate ([docs/schede.md](docs/schede.md)).
- La linea del tempo si legge anche sul telefono e in una finestra a metà schermo: ogni voce ha la sua barra subito sotto, e il testo non passa più sopra il disegno.
- Tra 900 e 1000 px di larghezza la pagina non scorre più di lato: la barra in alto passa prima alle sole icone.

## 0.5.0 – 23 dicembre 2026

Primo rilascio ufficiale del portale.

### Fonti

- Connettori per Textor (CESURA), Mezzogiorno medievale e openMGH, con catalogo delle edizioni e aggiornamento notturno.
- Versioni delle edizioni a confronto, schema dichiarato, provenienza e certezza di ogni dato.
- Lettore del testo con le menzioni evidenziate; concordanze tra documenti e proposte di marcatura verso Textor.

### Schede e arricchimenti

- Schede di persone, luoghi e gruppi con menzioni nel contesto, relazioni, attività negli anni e identificatori esterni.
- Moduli per Wikidata (con cariche, eventi, VIAF e GND proposti), GeoNames, Regesta Imperii e Norman Sicily Project; ordine degli archivi quando le date discordano.
- Decisioni personali sopra la base comune, con proposte agli amministratori.

### Qualità e revisione

- Anomalie della validazione con decisioni motivate; doppioni, schede omonime e metadati mancanti segnalati.
- Schede che uniscono più persone segnalate, con la decisione «Dividi» ([docs/schede-da-dividere.md](docs/schede-da-dividere.md)).
- Le decisioni prese a mano restano dopo una rilettura e nelle versioni nuove di una fonte.
- In revisione si può anche adattare un dato o tenere entrambi.
- I dati rinviati o rifiutati restano fuori dalle reti.

### Esplora

- Rete, misure, linea del tempo e mappa aggiornate insieme, per edizione, tipo di fonte, portale, raccolta e periodo.
- Livelli semantici, relazioni a più livelli, ponti tra gruppi, solo persone in vita, rete tra luoghi.
- Confronto tra i cambiamenti della rete e quelli della documentazione; robustezza delle classifiche e modello nullo.
- Citazione della vista in testo, BibTeX, RIS e CSL-JSON.

### Accesso e gestione

- Pagine «Informativa sulla privacy», «Note legali» e «Come citare», raggiungibili dal piè di pagina, dove la citazione si copia con un clic.
- «Il progetto» come pagina iniziale, con motivi, fonti, autori, progetti collegati e note di rilascio.
- Accesso riservato con Esplora e la pagina «Il progetto» aperte a tutti in sola lettura; API pubblica delle schede con chiave.
- Installazione con Docker su x86_64 e ARM, copia notturna su Google Drive, controlli entro un server da 4 GB.

### Dopo l'aggiornamento

- Le migrazioni della base di dati partono da sé con `docker compose up -d --build`; poi vanno rieseguiti i controlli, perché compaiano le
  anomalie nuove: `docker compose exec web python manage.py esegui_controlli`.
