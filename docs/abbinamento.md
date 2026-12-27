# Duplicati tra fonti e concordanze tra documenti

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Due controlli che si somigliano: la stessa **persona** in due fonti (REQ-VAL-51) e lo stesso **atto** in due
edizioni (REQ-VAL-32). Nessuno dei due unisce nulla da solo: propone, scrive perché, e decide un
amministratore.

Le decisioni già prese, le unioni e le divisioni valgono per tutti i moduli: [decisioni-e-moduli.md](decisioni-e-moduli.md).

## Perché conta per le reti

Una persona divisa in due schede divide anche i suoi legami: nessuna delle due metà sembra centrale quanto la
persona intera. Gli studi sulle reti ricostruite da archivi giudiziari mostrano che alias, omonimie e
trascrizioni diverse sottostimano così la centralità ([Bright, Brewer e Morselli 2021](https://doi.org/10.1016/j.socnet.2021.01.006)
(non letto per intero)). All'opposto, due omonimi uniti per errore creano un ponte che non c'era. Per questo
il controllo deve essere preciso prima che ampio.

## Persone: confronto su più campi

**Il problema.** Fino alla versione precedente il controllo confrontava solo i nomi (Jaro-Winkler) e nella
versione dimostrativa segnalava 445 coppie, 412 di persone. Molte erano lo stesso nome di battesimo in casi
latini diversi («Philippo» e «Philippus», «Iohanne» e «Iohannes»), che da solo non dice nulla. Altre erano
persone diverse con nomi simili («Giovanni di Mareri» e «Giovanni di Trani»). E mancavano le coppie scritte in
latino in una fonte e in italiano nell'altra («Teobaldo Annibaldi» e «Theobaldus de Aniballis»).

**Il metodo.** È il modello di Fellegi e Sunter ([1969](https://doi.org/10.1080/01621459.1969.10501049)
(non letto per intero)), la base del record linkage anche per le fonti storiche
([Ruggles, Fitch e Roberts 2018](https://doi.org/10.1146/annurev-soc-073117-041447);
[Abramitzky et al. 2021](https://doi.org/10.1257/jel.20201599) (entrambi non letti per intero)). Ogni coppia di
fonti diverse si confronta su quattro campi, ognuno con un peso:

| Campo | Livelli | Da dove viene |
|---|---|---|
| nome di battesimo | uguale, simile, diverso | ricondotto alla stessa forma tra latino declinato e italiano con una tavola di equivalenze (`rfm/config/nomi.json`), sul modello della standardizzazione dei nomi nel linkage storico ([Bloothooft 1998](https://doi.org/10.1023/A:1001158516460); [Vick e Huynh 2011](https://doi.org/10.1080/01615440.2010.514849), non letti per intero) |
| cognome, soprannome o origine | concorda, discorda | «de Nasellis», «di Trani», «comes Sabaudie»: nella prosopografia medievale il descrittore territoriale è ciò che distingue gli omonimi ([Keats-Rohan 1999](https://doi.org/10.1017/9781846153105.003), non letto per intero); concorda con meno di una lettera su quattro diversa (distanza di Levenshtein) |
| titolo o ufficio | concorda, discorda | «conte», «marchio», «decano»; non quelli di un parente nella descrizione («nipote di Bertoldo marchese») |
| persone citate accanto | molti, uno, nessuno | i compagni nella stessa frase, confrontati per nome: due menzioni con gli stessi compagni sono più probabilmente la stessa persona ([Willigan e Lynch 1982](https://doi.org/10.1016/B978-0-12-757020-4.50014-6); [Bhattacharya e Getoor 2007](https://doi.org/10.1145/1217299.1217304), non letti per intero) |

**I pesi.** Il peso di un livello è log₂(*m*/*u*):
- ***m*** è quanto spesso il campo concorda tra due menzioni della stessa persona;
- ***u*** è quanto spesso concorda per caso tra persone diverse; si stima su 20.000 coppie a caso di fonti diverse.

Per il nome e per il cognome *u* è la frequenza del valore: un «Iohannes» o un «de Monte» pesano poco, un
«Galvanus» o un «Filangerius» molto. Un campo che manca in una delle due menzioni non pesa. Un accordo non pesa
mai contro (vincolo di monotonia).

**La probabilità.** Alla somma dei pesi si aggiunge la probabilità di partenza. Ogni persona ha al più un
corrispondente nell'altra fonte, quindi la quota di coppie vere non supera 1 diviso il numero di persone della
fonte più grande. Ne viene la probabilità che la coppia sia la stessa persona:
- **probabile** sopra 0,9, purché almeno un campo oltre al nome concordi: il solo nome non basta mai;
- **possibile** tra 0,5 e 0,9;
- sotto 0,5 la coppia non si segnala.

Le anomalie probabili hanno gravità media, le possibili bassa. Soglie e probabilità *m* stanno nella politica
dei controlli (`parametri.duplicati`).

**Perché le *m* sono dichiarate e non stimate.** La via classica stima *m* con l'algoritmo EM
([Jaro 1989](https://doi.org/10.1080/01621459.1989.10478785); [Enamorado, Fifield e Imai 2019](https://doi.org/10.1017/S0003055418000783),
non letti per intero). Sui dati della demo l'ho provata, il 12 dicembre 2026, e degenera: su 4103 coppie
candidate stima che il 99,9% siano vere. Le coppie candidate hanno già il nome uguale, e gli altri campi
mancano quasi sempre, quindi non resta nulla che separi le vere dalle false. Le *m* sono perciò valori
editoriali dichiarati:

| Campo | Livelli e *m* |
|---|---|
| nome | uguale 0,95 · simile 0,04 · diverso 0,01 |
| aggiunta | concorda 0,9 · discorda 0,1 |
| titolo | concorda 0,7 · discorda 0,3 |
| vicini | molti 0,2 · uno 0,2 · nessuno 0,6 |

**Niente scatola nera.** Ogni anomalia porta nell'evidenza:
- la probabilità e la probabilità di partenza;
- il valore di ogni campo nelle due menzioni, il livello e il peso;
- il modulo con la versione (`rfm.abbinamento 0.1`).

Le coppie si confrontano una alla volta e non si conservano: restano solo quelle sopra la soglia del «possibile»
(memoria: [installazione.md](installazione.md#memoria)).

Il messaggio lo dice in una riga, per esempio: «probabile, probabilità 1.00: nome di battesimo uguale +9.8;
cognome, soprannome o origine concorda +8.0». È la richiesta di trasparenza della letteratura sul linkage
nominale ([Mandemakers 2026](https://doi.org/10.1080/1081602X.2026.2659954), non letto per intero).

**Luoghi e gruppi.** Restano confrontati per somiglianza del nome. Due luoghi omonimi con coordinate a più di
50 km non sono lo stesso luogo; sotto, la distanza è scritta nel messaggio.

## Valutazione sui dati della demo

Ho eseguito il controllo su una copia temporanea della base della demo, poi cancellata.

| | Prima | Dopo |
|---|---|---|
| duplicati candidati in tutto | 445 | 110 |
| di persone | 412 | 77 (42 probabili, 35 possibili) |
| di luoghi | 33 | 33 |

Delle 42 coppie probabili, 29 il controllo precedente non le trovava affatto: sono le persone scritte in latino
in una fonte e in italiano nell'altra. Qualche esempio:
- «Corrado Capece» / «Corradus Capicius»;
- «Fulco de Podio Riccardi» / «Fulco di Puy-Richard»;
- «Iacobus Neapoleon» / «Iacopo Napoleone Orsini».

Ho giudicato una per una tutte le coppie con le mie conoscenze del periodo. È una valutazione preliminare,
da rifare con uno storico come per il modulo delle relazioni.

| Esito | Coppie | Vere | Sbagliate | Dubbie |
|---|---|---|---|---|
| probabile | 42 | 39 | 0 | 3 |
| possibile | 35 | 22 | 4 | 9 |

- **Dubbie tra le probabili:** «Iohannes de Manerio» / «Giovanni di Mareri»; «Gervasius de Macina» / «Gervasio
  de Matino»; «Philippus de Monteforti» / «Filippo II di Montfort», che può essere un altro dei Montfort.
- **Sbagliate tra le possibili:** il nipote di Bertoldo di Hohenburg confuso con il marchese (due casi);
  «Ludovicus VIII» con il nipote Ludovico; «Rodulphus rex Romanorum» con un «Rodulfo» dei registri.

Le possibili sono appunto la coda da rivedere.

**Limiti:**
- **Copertura non misurata:** manca un campione di coppie vere marcate a mano.
- **Doppioni dentro la stessa fonte:** questo confronto non li guarda; li cerca un controllo a sé (sotto).
- **Tavola dei nomi:** copre i nomi più frequenti del Duecento meridionale e si allarga senza toccare il codice.

## Doppioni dentro la stessa fonte (REQ-VAL-51, 23 dicembre 2026)

Dove le schede nascono dal testo e non da un indice curato, la stessa persona si divide: «Corrado Capece» e «Corradi
Capicis» sono due schede dello stesso registro. Il controllo dell'intera base ora le cerca, fonte per fonte, e ne fa
anomalie `doppione_stessa_fonte`. In revisione si uniscono o si tengono distinte, come i duplicati tra fonti. L'unione
automatica non le tocca mai.

Il confronto è lo stesso, con ciò che cambia dentro una sola fonte (`rfm/doppioni.py`):

- **Pesi della fonte.** Le *u*, la frequenza dei nomi e la probabilità di partenza si stimano sulle coppie di quella
  fonte. In un registro il re sta accanto a quasi tutti: averlo in comune pesa poco.
- **Anni di attestazione.** «Vicini» fino a 15 anni (*m* 0,8), «lontani» fino a 70 (*m* 0,2), valori dichiarati.
  Pesano solo se nella fonte gli anni distinguono: in un registro di un anno il peso è zero.
- **Aggiunte una per una.** «Nicolao Rufulo de Ravello» e «Nicolao Campanino de Ravello» hanno in comune solo la città
  e si scartano; così «de Sancto Severino» e «de Sancto Blasio». «Andreas de Barulo» e «Andreas Bonellus de Barulo»
  restano al più «possibili».
- **Coppie impossibili.** Si scartano le schede citate insieme nella stessa frase, attestate a più di 70 anni di
  distanza, con identificativi diversi dello stesso archivio, e quelle che sono due voci dell'indice curato
  dell'edizione. I nomi nudi non si confrontano mai.
- **Luoghi e gruppi.** Si confrontano con i pesi di `rfm/abbinamento_luoghi.py`, qui sotto. Servono coordinate vicine o
  schede citate accanto in comune.

Per impostazione si segnalano solo le coppie «probabili». Nel pannello «Moduli» (*abbinamento-persone*, «Schede doppie
dentro la stessa fonte») si aggiungono le «possibili» o si spegne il controllo. Una coppia già proposta come unione, in
attesa o rifiutata, non si ripete; una tenuta distinta in revisione non torna dal confronto di una fonte con le schede.

**Prova su edizioni vere.** Otto edizioni in una base temporanea: Registri della cancelleria angioina III, IV, VI e
XXXVIII, Codice aragonese II/1, Dispacci sforzeschi V, Pseudo Iamsilla, Saba Malaspina.

| | |
|---|---:|
| Coppie probabili di persone | 443 |
| Coppie di luoghi | 2 |
| Nelle due cronache, che hanno un indice curato | 0 |
| Tempo | 3,4 secondi |

Ho letto 80 coppie di persone scelte a caso tra le probabili, guardando solo i nomi: circa 65 sembrano la stessa
persona, una quindicina è dubbia («Gaufrido Bovet» / «Gaufridus Bonnet», «Riccardi de Martano» / «Riccardi de Mardano»)
e almeno una è sbagliata («Guillelmum Pilatum» / «Guillelmum Sillatum de Salerno»). È un giudizio preliminare, da
rifare con uno storico sui passi. Quante ne sfuggono non è misurato.

**Identificativi in contrasto.** Un altro controllo segnala la scheda che, con le sue varianti, porta due identificativi
diversi dello stesso archivio (Wikidata, GeoNames, Pleiades, GND): di solito è un'unione sbagliata. VIAF non si
guarda, perché può avere più voci per la stessa persona. Nella stessa prova non ce n'erano. Codice dei due controlli:
`apps/quality/doppioni.py`; test in `tests/unit/test_doppioni.py` e `tests/integration/test_doppioni_stessa_fonte.py`.

**L'errore opposto.** Più persone finite in una scheda sola, e quanto cambia la rete dopo aver unito o diviso
(REQ-VAL-22): [schede-da-dividere.md](schede-da-dividere.md).

## Documenti: concordanze tra edizioni

Lo stesso atto può stare in più edizioni (registro e regesto, originale e copia, lettera inserita in una
cronaca). Si possono avere concordanze in due modi:

- **Tavola pubblicata.** `manage.py importa_concordanze tavola.csv --nome "Autore, opera, pagine"` legge un CSV
  con `fonte_a, documento_a, fonte_b, documento_b` (e facoltativamente `relazione` e `nota`). Le righe si
  accettano per l'autorità della tavola, che resta citata.
- **Proposte del portale.** `manage.py proponi_concordanze` confronta i documenti delle versioni più recenti
  di fonti diverse su quattro campi:
  - *data*: intervalli che si sovrappongono o distanti al più un mese;
  - *luogo di emissione*;
  - *persone in comune*, contate secondo la loro rarità;
  - *testo*: la quota delle sequenze di tre parole del testo più breve che compaiono nell'altro (contenimento,
    [Broder 1997](https://doi.org/10.1109/SEQUEN.1997.666900), non letto per intero), con almeno otto
    sequenze nel testo più breve.

La regola è dichiarata. Una coppia si propone se le date sono compatibili, il luogo non è in disaccordo e c'è
almeno una di queste due cose: metà del testo più breve contenuta nell'altro, oppure due persone rare in comune
con la data nota. Tra cronache la relazione proposta è «copia o inserto», tra fonti documentarie «stesso atto».
Le decisioni restano e le coppie rifiutate non si ripropongono. Un amministratore decide nella **casella delle
proposte** (Amministrazione → Proposte, tipo «Concordanze», docs/proposte-coda.md), sempre con una motivazione. Il
dettaglio mostra i due documenti affiancati, con fonte, data e un estratto, e le prove: data, luogo, persone in
comune e quota di testo in comune. Accettando si può cambiare la relazione, per esempio da «stesso atto» a «regesto
dell'atto». Resta anche l'API `concordanze/<id>/decidi/`, e l'elenco `concordanze/` è visibile a tutti.

**Nel Lettore.** Sotto il titolo di un documento compaiono le sue concordanze accettate: la relazione, l'altra
edizione con il rimando al suo testo e la tavola che la attesta. Agli amministratori compaiono anche le proposte
ancora da decidere, con il rimando alla casella.

**Nelle reti.** I documenti uniti da concordanze accettate di tipo «stesso atto», «copia o inserto» o «regesto
dell'atto» formano un solo atto, anche a catena: se A concorda con B e B con C, sono un atto solo. Due persone
presenti nello stesso atto in due edizioni contano una volta sola, con il peso più alto tra le edizioni, non con la
somma. «Citato nell'altro» non unisce, perché un documento citato non è lo stesso atto. In Esplora una nota dice
quanti documenti sono stati contati insieme. Con «Conta ogni edizione da sé» si torna al conteggio separato, e
l'indirizzo lo conserva (`concordanze=separate`). I parametri dell'analisi registrano la scelta.

**Valutazione sui dati della demo:**
- **Prima prova sbagliata:** con sequenze di cinque lettere dava 2298 proposte, tutte false. Un breve atto
  latino ritrovava metà delle sue sequenze di lettere dentro qualunque libro di cronaca, perché sono
  combinazioni comuni della lingua.
- **Con sequenze di tre parole:** resta una proposta sola, ed è vera. Il libro 8 dello Pseudo-Iamsilla e il
  capitolo 8 del libro II di Saba Malaspina condividono 105 sequenze, il 55% del passo di Saba: è lo stesso
  racconto della cattura di Corrado d'Antiochia a Monticchio, con frasi identiche («cuius cordis intrinseca
  generi captio violenta pupugerat»). Saba riprende qui il testo dello Pseudo-Iamsilla.
- **Limite:** tra registri e cronache non ci sono atti comuni, quindi la regola sui documenti d'archivio
  (date, persone, luogo) si potrà misurare solo con un secondo archivio documentario, per esempio i Regesta
  Imperii.

## Evitare le schede doppie senza unire persone diverse (REQ-ARR-28, 15 dicembre 2026)

Richiesta di Alessandro De Troia: evitare centinaia di schede che sono sempre lo stesso personaggio, senza unire persone diverse.

**Nomi nudi.** Un nome senza cognome, epiteti o ruoli («Roberto», «Philippo», «Carlo») non basta a dire chi è.
- All'importazione è la stessa persona solo nello stesso documento, o, con l'opzione, in nessun caso (Winchester 1970).
- Nel controllo dei duplicati e negli arricchimenti non diventa mai una coppia da unire. Con l'opzione «al più possibili» si segnala, ma non oltre «possibile».
- `abbinamento.nudo()` lo riconosce: nessuna aggiunta e nessun titolo.

**Nomi pieni.** Nome di battesimo con cognome, origine, ordinale o almeno un titolo («Riccardi de Rebursa», «Karolus rex»). Nel connettore Mezzogiorno medievale un nome pieno è la stessa persona in tutta l'edizione: stesso nome di battesimo normalizzato e stesse aggiunte, oppure, se non ci sono aggiunte, stessi titoli. Prima le schede restavano una per documento.

Prova su una copia dei dati del 2 dicembre (Registri angioini IV, 1.261 documenti):

| Identità delle persone | Schede |
|---|---|
| Una per documento (prima) | 2.440 |
| Nomi pieni per edizione, nudi per documento (ora) | 2.215 |
| Nomi pieni per edizione, nudi per menzione | 2.546 |

Le varianti flesse confluiscono: «Riccardi», «Riccardo», «Riccardus de Rebursa».

**«Unire» in revisione.** Per un duplicato candidato un amministratore sceglie «unire» e le due schede si uniscono subito; chi segnala può chiederlo. Quale scheda resta principale lo decidono i criteri del modulo, nell'ordine scelto nel pannello «Moduli». Il primo che distingue le due schede decide:
1. nome nella lingua preferita: italiano per impostazione, quindi «Carlo I d'Angiò» e non «Karolus»;
2. identificativi esterni;
3. più menzioni;
4. più fonti;
5. creata prima.

La lingua si riconosce dalle tavole di `config/nomi.json` (forme italiane e latine dei nomi, particelle «di/da/d'» contro «de», «filius»…) e dalle desinenze latine; quando i segni non bastano, il criterio non decide.

Dopo l'unione:
- le varianti già ricondotte passano alla principale;
- il nome della variante resta tra le forme della principale;
- la storia di entrambe le schede registra chi, quando, perché e con quale criterio.

L'unione si annulla o si rovescia dalla scheda (REQ-MOD-11). Codice: `apps/prosopography/unioni.py`.

**Unione automatica.** È spenta per impostazione. Accesa, le coppie sopra la soglia (0,99 per impostazione), con nome pieno su entrambe le schede, si uniscono al controllo dell'intera base con il verso dei criteri (`da: regola`); le coppie si ricalcolano dopo le unioni.

**Confronto di una fonte con le schede (REQ-ARR-27).** È il modulo di arricchimento «confronto-fonte-schede». Per ogni persona della versione in uso di una fonte cerca la stessa persona tra tutte le schede del portale: nelle altre fonti e, con l'opzione, negli altri documenti della stessa fonte. Ne nascono proposte, mai cambiamenti diretti:
- **unione**, con il verso dei criteri; si chiama **identificazione** quando l'altra scheda ha identificativi esterni. Per impostazione si propongono solo le coppie «probabili», mai i nomi nudi né le coppie con cognomi o origini diversi.
- **esclusione dalle reti** per i probabili errori di individuazione:
  - un nome che è un luogo del portale;
  - un etnico da solo;
  - una parola di istituzioni o uffici in prima posizione (tavola `non_persone` di `config/nomi.json`);
  - un nome che comincia con la minuscola.

Le coppie e le schede già proposte o decise non tornano: un'unione rifiutata si ripropone solo verso un'altra
scheda (bersaglio diverso), un'esclusione rifiutata mai. Codice: `apps/prosopography/confronto.py`.

Si confrontano solo le coppie in cui almeno una scheda è della fonte scelta: sono le stesse coppie che il confronto
avrebbe tenuto, ma il lavoro per blocco scende da n² a k·n, con k le persone della fonte. Su una base di prova con
90.000 schede il confronto di una fonte passa da oltre mezz'ora a circa 30 secondi. L'avanzamento si vede nelle
Attività in corso e il modulo si può interrompere (REQ-ARR-29).

Prova su una copia temporanea dei dati del 2 dicembre, poi cancellata:
- **Registri IV:** 2.440 persone, 583 proposte di unione «probabili», di cui 9 identificazioni con schede che hanno Wikidata; 19 errori di individuazione (Cisterciensis, Templi, Sarracenus, Lombardo, Gargano, Casale Barranerii…). Le proposte sono soprattutto le stesse persone rimaste in schede diverse documento per documento, come «Thomasio/Thomasius de Aquino» e «Radulfo/Radulphi de Cortiniaco»: con la nuova identità dei nomi pieni, alla prossima rielaborazione confluiscono già all'importazione.
- **Saba Malaspina:** 8 proposte, tra cui «Galvanus Lancea → Galvano Lancia» e «Richardus Filangerius → Riccardo Filangieri» (identificazioni).

**Luoghi e gruppi (REQ-ARR-31, 18 dicembre 2026).** Lo stesso modulo confronta anche i luoghi e i gruppi della fonte
con tutte le schede del portale (`rfm/abbinamento_luoghi.py`). Prima luoghi e gruppi arrivavano solo al controllo
dei duplicati, sulla sola etichetta. Ogni coppia si confronta su più campi, con pesi dichiarati (logaritmo del
rapporto di verosimiglianza, sommato e ricondotto a una probabilità, come nel modello di Fellegi e Sunter 1969):

| Campo | Come si confronta | Peso |
|---|---|---|
| a priori | | −2,0 |
| nome | etichetta e forme lette nelle fonti, stessa grafia e senza desinenza latina, parola per parola: «uguale» o «simile» (Jaro-Winkler ≥ 0,9 per parola) | +3,0 / +1,5 |
| identificativi esterni | lo stesso identificativo; identificativi diversi dello stesso archivio escludono la coppia | +8,0 |
| distanza (luoghi) | entro 5 km; oltre la distanza massima (50 km) la coppia si esclude: le due Troia | +2,5 |
| schede citate accanto | almeno il 30% delle più piccole delle due liste, due o più: «molti»; la metà di quella quota: «uno» | +1,5 / +0,5 |
| membri (gruppi) | almeno una persona membro di entrambi | +2,0 |
| stessa fonte | due voci distinte dell'indice della stessa edizione sono di solito volute | −2,0 |

Il nome si riconduce così:
- «Lucerie», «Luceria» e «Lucera» diventano tutti «lucer»; «Fogia» e «Foggia» «fogi»;
- «Sancti Severi» e «San Severo» si equivalgono («san» per sanctus, sancti, santo, san…);
- per i luoghi cadono le parole che dicono che cosa è il luogo e non quale: civitas, castrum, terra, casale,
  villa, locus, territorium, diocesis, burgus, insula. Così «civitas Neapolis» è «Neapolis» e «castrum Lucerie»
  è «Lucera». «Castel» resta, perché fa parte del nome («Castel del Monte»);
- per i gruppi il confronto è parola per parola: «milites Lucerie» e «milites Fogie» non si somigliano per il
  solo «milites»;
- i numeri restano tali e quali.

Il solo nome resta «possibile» (probabilità 0,73): per «probabile» serve un identificativo comune, la vicinanza,
compagni o membri in comune. Come per le persone, per impostazione si propongono solo le coppie «probabili». La nota
della proposta e i suoi avvisi riportano ogni campo con il suo peso, per esempio: «Stesso luogo proposto dal
confronto con «Cronaca di prova»: probabile, probabilità 0,97: nome uguale (Lucera / Lucerie) +3,0; distanza vicini
(0,7 km) +2,5».

**Ciò che è già deciso conta.** Non tornano:
- le coppie già proposte, in attesa, accettate o rifiutate, separate o divise, anche se una delle due è stata poi unita a un'altra;
- i duplicati candidati che un amministratore ha deciso nella revisione senza unirli («tenere entrambi»,
  «rifiutare»…).

Su una base di prova con 43.000 schede, di cui 3.000 luoghi tutti diversi, la fase dei luoghi e dei gruppi dura
1,5 secondi e non propone nulla. Una prima versione univa «Luogo 2988» e «Luogo 2998» (le doppie scempie toccavano
anche le cifre) e contava i compagni senza proporzione: due città molto citate hanno sempre qualche compagno in
comune. Entrambe le cose sono corrette e coperte da test.

**Opzioni (pannello «Moduli», REQ-UI-30):**
- *abbinamento-persone*: soglie di «probabile» e «possibile», nomi nudi, criteri del verso, lingua preferita, unione automatica e la sua soglia;
- *confronto-fonte-schede*: probabilità minima, anche le coppie solo «possibili», anche la stessa fonte, errori di individuazione, luoghi e gruppi, distanza massima tra luoghi omonimi.

## Tempi dei controlli sull'intera base (21 dicembre 2026)

I controlli sull'intera base girano dopo ogni importazione, nelle Attività («controlli sull'intera base»). Con molte
fonti il confronto delle persone era lento per tre motivi:
- il nome di ogni persona si analizzava due volte, parola per parola;
- in ogni blocco (le prime due lettere del nome) si confrontavano tutte le coppie, anche Riccardo con Rinaldo, che
  il primo campo scarta subito;
- le anomalie ancora presenti si riscrivevano una per una.

Ora:
- l'ortografia delle parole e l'accordo di due nomi o di due aggiunte si calcolano una volta;
- nel blocco si confrontano solo i gruppi di schede con nomi uguali o simili;
- le coppie con aggiunte che discordano e meno di due compagni comuni si scartano prima del confronto completo;
- le anomalie invariate cambiano solo l'ultimo controllo, con una scrittura in blocco.

Le coppie, il loro ordine e le anomalie restano gli stessi: lo verifica un test che confronta il percorso nuovo con
il confronto coppia per coppia.

| Base | Prima | Dopo |
|---|---|---|
| base di sviluppo, 6.000 schede (3.000 persone), 401 anomalie: controlli e registrazione | 3,4 s, 435 query | 0,7 s, 35 query |
| 20 edizioni sintetiche, 24.000 schede, 642.000 coppie: solo il controllo dei duplicati | 301 s | 44 s |

Le edizioni sintetiche hanno pochissimi nomi diversi (20 nomi di battesimo e 18 cognomi), quindi moltissime coppie
vere da giudicare: sono un caso peggiore di una base reale. Le anomalie trovate sono identiche prima e dopo.

## Codice e test

- `backend/rfm/abbinamento.py`, `backend/rfm/config/nomi.json`, `backend/apps/quality/portal.py`;
  test in `tests/unit/test_abbinamento.py` e `tests/integration/test_controlli.py`.
- `backend/rfm/abbinamento_luoghi.py` e `backend/apps/prosopography/confronto.py`; test in
  `tests/unit/test_abbinamento_luoghi.py` e `tests/integration/test_confronto_luoghi.py`.
- `backend/rfm/concordanze.py`, `backend/apps/sources/concordanze.py`, modello `Concordanza` (migrazione
  `sources.0006`), comandi `importa_concordanze` e `proponi_concordanze`, API `concordanze/`;
  test in `tests/unit/test_concordanze.py` e `tests/integration/test_concordanze.py`.
- Nel registro dei plugin: `abbinamento-persone` e `concordanze-documenti`, con i riferimenti.

## Da fare

- Campione di coppie vere marcato a mano, per misurare la copertura; revisione con uno storico.
- Doppioni dentro la stessa fonte tra nomi nudi: restano fuori per scelta (REQ-ARR-28).
- Schermata di revisione per i duplicati tra fonti, oggi visibili nelle anomalie e nell'API (le concordanze sono
  nella casella delle proposte).
