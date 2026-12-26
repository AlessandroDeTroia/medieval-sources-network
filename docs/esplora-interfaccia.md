# Esplora: fondamenti dell'interfaccia

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota di progetto per REQ-UI-12, REQ-UI-16, REQ-UI-17, REQ-ANA-25 e REQ-CMP-10. Le scelte sull'analisi delle reti
restano in `docs/domande-reti-storiche.md`; qui si fondano sulla letteratura di interazione uomo-macchina e di
visualizzazione dell'informazione le scelte su come l'interfaccia si presenta e si usa. Grafo e mappa sono trattati
in `docs/persone-e-luoghi.md`.

## Due modalità come strati

L'interfaccia a **strati** di [Shneiderman (2003)](https://doi.org/10.1145/957205.957206) fa partire chi arriva da
uno strato con poche funzioni, sicuro da esplorare e veloce da imparare, e gli lascia salire quando gli serve. Lo
strato è visibile con un comando sempre presente, il passaggio è spiegato, e aiuto e messaggi usano solo i termini di
quello strato. Lo stesso autore riconosce gli argomenti contrari: il passaggio può confondere, e un ordine unico delle
funzioni è difficile da trovare per utenti diversi. L'idea è sostenuta da prove d'uso ma non da confronti controllati,
quindi va verificata con gli storici (REQ-CMP-11).

Per il portale:

- **Base** è lo strato 1: domande, rete intorno a una persona scelta nel grafo, linea del tempo, letture in parole,
  nessun termine tecnico.
- **Avanzata** aggiunge misure a scelta, peso dei legami, «Che cosa collegare», matrice e tabella delle misure.
- L'interruttore è sempre visibile. Il passaggio **conserva** ciò che si sta guardando e **dice** che cosa si è
  aggiunto o tolto (REQ-UI-16).

## Quanto guidare

[Ceneda et al. (2017)](https://doi.org/10.1109/TVCG.2016.2598468) distinguono tre gradi di guida: **orientare**
(indizi visivi, chi guarda resta in pieno controllo), **indirizzare** (alternative già pronte, che si possono
accettare o ignorare) e **prescrivere** (il sistema sceglie i passi, come in una procedura guidata). Più guida vuol
dire più aiuto e meno libertà. Il grado dovrebbe crescere quando ci si perde e calare quando ci si sente stretti.
[Heer e Shneiderman (2012)](https://doi.org/10.1145/2133806.2133821) chiedono una guida «sistematica ma flessibile»:
passi proposti che si possono saltare.

Per il portale:

- la base **indirizza**: le domande sono proposte pronte, ma si può sempre toccare un nodo, togliere un filtro o
  cambiare domanda; nessuna procedura obbligata;
- l'avanzata **orienta**: evidenziazioni e riquadro «In evidenza», nessuna scelta imposta;
- dentro la base, le viste meno immediate compaiono solo con la domanda a cui servono (la matrice con «Quali gruppi»).

## Le domande come compiti sulla rete

La tassonomia di [Lee et al. (2006)](https://doi.org/10.1145/1168149.1168168) riduce i compiti sui grafi a
categorie: adiacenza (chi è vicino a chi), accessibilità (vicini dei vicini), **connessione comune** (chi è legato a
tutti i nodi di un insieme), connettività (percorsi, gruppi, componenti, nodi la cui rimozione spezza la rete), compiti
sugli attributi, di navigazione e di visione d'insieme. Ogni domanda della base corrisponde a uno di questi compiti:

| Domanda della base | Compito (Lee et al. 2006) |
|---|---|
| Chi sta al centro | trovare il massimo (grado) |
| Chi fa da ponte; Che cosa succede senza… | connettività (punti di articolazione, intermediazione) |
| Quali gruppi | connettività (gruppi, componenti) |
| Intorno a… (dal nodo scelto) | adiacenza e accessibilità |
| Chi compare con entrambi | connessione comune |
| Che cosa cambia nel tempo | compito di alto livello: seguire il cambiamento del grafo |
| Quali luoghi contano (prima «Dove») | compiti sugli attributi (luogo), con la mappa e la rete tra luoghi |
| Che relazioni dichiarano le fonti | compiti sugli attributi dei legami (tipo di relazione) |

Mancava la **connessione comune**: con due o più persone scelte, la base ora mostra chi compare con tutte
(REQ-ANA-25).

## Grafo o matrice

Gli esperimenti non danno un vincitore assoluto. [Okoe, Jianu e Kobourov (2019)](https://doi.org/10.1109/TVCG.2018.2865940),
con 864 partecipanti su due reti reali di 258 e 332 nodi, trovano il grafo nodi-legami migliore per topologia,
connettività e memoria della rete, la matrice migliore per i compiti sui gruppi. [Ren et al. (2019)](https://doi.org/10.1017/nws.2019.6),
con 600 partecipanti senza competenze specifiche su reti sociali di 20 e 50 nodi, trovano il grafo più accurato e più
rapido; la matrice aiuta solo quando il compito dipende dall'ordine delle righe, e l'ordine per grado fa sottostimare
la grandezza della rete. Ghoniem, Fekete e Castagliola (2005) trovano invece la matrice migliore sulle reti grandi e
dense ([doi](https://doi.org/10.1057/palgrave.ivs.9500092), non letto per intero; risultato riferito da Okoe et al.).

Per il portale:

- **grafo e mappa affiancati** sono la vista predefinita, per ogni domanda e in entrambe le modalità (REQ-UI-56, richiesta
  del 23 dicembre 2026; prima era il solo grafo). Chi sceglie un'altra vista la ritrova nell'indirizzo (`mostra=grafo`);
- nella base la **matrice** compare solo con «Quali gruppi», ordinata per gruppo; nell'avanzata è sempre disponibile,
  con l'ordine a scelta (gruppo, grado, nome);
- la matrice dice sempre quante persone mostra rispetto al totale, perché l'ordine non faccia sbagliare la grandezza
  della rete.

## Il banco di lavoro

[Heer e Shneiderman (2012)](https://doi.org/10.1145/2133806.2133821) raccolgono in dodici tipi le interazioni che
sostengono l'analisi visiva. Alcuni corrispondono a scelte già prese, altri mancavano:

- **organizzare:** una vista principale grande con pannelli di comandi e di dettaglio accanto, cioè il banco a tre
  zone (REQ-UI-12);
- **navigare:** prima l'insieme, poi zoom e filtri, poi i dettagli a richiesta; per i dati grandi «cerca, mostra il
  contesto, espandi a richiesta», cioè «trova un nodo» e «Intorno a…» dal nodo scelto;
- **coordinare:** viste collegate (`docs/persone-e-luoghi.md`);
- **registrare:** almeno annullare e ripetere, con una cronologia dei passi di significato (domanda, filtri, scelte),
  non dei clic. Mancava: la base ora ha «Indietro» e «Avanti» (REQ-UI-17);
- **condividere:** esportare immagini e dati, condividere lo stato della vista con un indirizzo, e decidere se una
  vista condivisa mostra i dati di allora o quelli di oggi. Il portale sceglie i dati di allora: versione e impronta
  restano nell'indirizzo e nella scheda esportata (REQ-ESP-06…09);
- **rendere visibili i comandi nascosti:** le scelte attive come etichette sotto il grafo.

## Le letture in parole

[Lundgard e Satyanarayan (2022)](https://doi.org/10.1109/TVCG.2021.3114770) distinguono quattro livelli di contenuto
nelle descrizioni di un grafico: elementi della codifica (1), statistiche e confronti (2), andamenti e schemi
percepiti (3), contesto e interpretazione del dominio (4). In uno studio con 30 lettori ciechi e 90 vedenti, i lettori
preferiscono in genere i livelli intermedi; i lettori ciechi mettono in fondo il livello 4, e il 63% di loro non vuole
l'interpretazione dell'autore. Gli autori chiedono un livello 3 ancorato alle statistiche, senza speculazione, e di
lasciare al lettore la scelta della profondità.

Per il portale (REQ-CMP-10):

- le letture automatiche stanno ai livelli 2 e 3: numeri della rete e schemi che ne seguono;
- **niente livello 4 automatico**: il portale non dice perché la rete è così né che cosa pensava l'autore della
  fonte; l'interpretazione storica spetta allo studioso. Una frase della prima bozza («è anche il punto di vista della
  cronaca») è stata tolta per questo;
- sotto la lettura, l'elenco con i numeri permette di scendere di livello.

## Il selettore delle domande

Le domande sono il primo passo della base, quindi restano tutte in vista: un menu a tendina le nasconderebbe e
toglierebbe l'invito a cambiarle (Ceneda et al. 2017, «indirizzare»). Prima erano sei pulsanti con la domanda intera,
che occupavano mezza testata e si leggevano come sei azioni separate. Ora sono un solo controllo a segmenti
(`frontend/src/components/SceltaDomanda.vue`):

- ogni segmento ha un'icona e un nome breve (Centro, Ponti, Gruppi, Relazioni, Tempo, Luoghi); la domanda intera sta
  nel suggerimento, nel nome accessibile e nel titolo della lettura a destra;
- è un gruppo di scelte esclusive anche per la tastiera e i lettori di schermo (`radiogroup`): Tab entra sulla domanda
  scelta, le frecce cambiano domanda, Inizio e Fine vanno alla prima e all'ultima;
- sotto il titolo della lettura una riga dice come leggere il disegno che la domanda sceglie (dimensione e colore dei
  nodi, archi colorati). Nell'avanzata la riga parla solo dei legami, con «Relazioni» e «Luoghi», perché
  dimensione e colore dei nodi li sceglie chi guarda.

### Che cosa aggiunge ogni domanda (REQ-UI-63)

Da quando rete e mappa sono affiancate, i livelli si accendono dal pannello «Legami» e la linea del tempo sta sotto il
grafo, tre domande ripetevano ciò che si vedeva già. Riviste una per una (richiesta del 24 dicembre 2026), nessuna è stata
tolta: ognuna corrisponde a un compito diverso, ma tre sono cambiate.

| Domanda | Che cosa mancava | Ora |
|---|---|---|
| Centro, Ponti, Gruppi | nulla: ognuna cambia colori, grandezza e lettura | come prima |
| Relazioni | accendeva i livelli, ma grandezza dei nodi e lettura parlavano di cose diverse; i livelli restavano accesi anche nelle altre domande | grandezza e rosso a chi ha più relazioni dichiarate; lasciandola, i livelli si spengono |
| Tempo | lo stesso elenco di «Centro», e non diceva che cosa cambia | chi sta al centro in ogni periodo e chi vi entra; un clic sul periodo ne mostra la rete; in rosso chi è al centro in almeno un periodo |
| Luoghi | apriva la mappa, che c'è già, ed elencava i luoghi più citati, che i cerchi mostrano già | rete tra luoghi accesa; quali luoghi legano più persone, quali sono più uniti, chi è legato a più luoghi |

- **I periodi** e i primi dieci di ciascuno vengono dal riquadro della documentazione (`docs/rete-o-documentazione.md`):
  «entra» chi non era tra i primi dieci del periodo prima. Si contano i legami della sola co-presenza. Gli avvisi su quanto è
  cambiata la documentazione restano sopra l'elenco. Le date di rottura (REQ-CMP-07) sono un'altra cosa e restano previste.
- **Ciò che una domanda accende da sé** si spegne passando a un'altra; se lo si è cambiato a mano resta, perché è una scelta.
- **Gli indirizzi** non cambiano: `domanda=dove`, `legami` e `tempo` si aprono come prima. Un indirizzo salvato senza
  `reteluoghi` apre «Luoghi» con la rete tra luoghi spenta, com'era.

## Tutto nello schermo, senza scorrere

Le domande stavano nella testata e il riquadro «In evidenza», le misure per nodo e le verifiche stavano sotto il
grafo: per cambiare domanda e guardarne l'effetto, o per passare dal grafo alle misure, bisognava scorrere la pagina
ogni volta. Ora il banco di lavoro (filtri, grafo, pannello di lettura) occupa l'altezza dello schermo che resta sotto
la testata, e ogni colonna scorre da sé (REQ-UI-33):

- **le domande stanno sopra il grafo**, accanto alla scelta della vista, così domanda e risposta restano nello stesso
  sguardo; quando lo spazio è poco i segmenti tengono l'icona e la domanda resta nel suggerimento e nel nome
  accessibile;
- il grafo e la mappa **riempiono lo spazio** che resta nella colonna centrale; la linea del tempo diventa una
  striscia bassa, che si può chiudere, e la sua spiegazione si apre a richiesta; l'aiuto del grafo è un «?» nella barra
  dei comandi;
- **ciò che cresce con i filtri sta sotto il grafo** (REQ-UI-42), in righe di altezza fissa: i filtri attivi su una riga che
  scorre di lato, nell'avanzata i comandi del disegno su un'altra. L'avviso della rete ridotta, i documenti esclusi e le
  altre note sono una voce sola («2 note sulla rete») che si apre sopra il grafo senza spostarlo. Prima queste righe stavano
  sopra il grafo: con quattro filtri, grafo e mappa affiancati e una finestra di 1440×800 il grafo scendeva a 377×161
  punti; ora ne ha 445×322, e 645×451 a tutta pagina;
- **periodo, date ereditate e «solo persone in vita» stanno con la linea del tempo** (REQ-UI-50), non tra i filtri: agiscono
  tutti sugli anni. I due campi restano, piccoli, perché su un arco di secoli un anno preciso non si prende dalle colonne,
  e da tastiera le colonne non si usano. Spiegazioni e avvisi si aprono a richiesta, così la riga resta una; con la colonna
  centrale stretta diventano due;
- **quanti nodi e legami si vedono lo dice solo la testata** (REQ-UI-12): nell'avanzata lo ripetevano le note, «Misure» e
  «Analisi», a volte con numeri diversi, perché alcuni contavano la rete disegnata e altri quella intera. Nell'avanzata la
  testata conta a parte chi è senza legami, cioè citato sempre da solo. Se i filtri del disegno lasciano fuori nodi o legami,
  una nota dice quant'è grande la rete intera, e «Misure» ricorda che i suoi valori sono quelli della rete intera;
- **la legenda dei legami sta dentro la rete** (REQ-UI-43), in alto a destra come quella della mappa: per un periodo è stata
  tra i filtri, dove si notava poco. Mostra quanti tipi di legame si vedono («Legami · 2 di 3») e li accende o li spegne; è
  aperta con la sola rete, chiusa accanto alla mappa e sul telefono;
- **la legenda della mappa sta dentro la mappa**: i tipi di legame persona–luogo, con la guida e il significato di
  ciascuno, sono un pannello in alto a destra sopra la mappa, non una fascia sopra di essa che la schiacciava. Con la
  sola mappa il pannello è aperto; accanto al grafo, dove la mappa è stretta, è chiuso e mostra solo i colori dei tipi
  accesi («Legami · 2 di 4»); aperto o chiuso, la scelta resta per quella vista. Si apre e si chiude con un
  pulsante (non con `<details>`), così lo stato è solo quello della vista in ogni browser. Il significato dei tipi è a
  richiesta, in «Per saperne di più»;
- **le spiegazioni lunghe sono a richiesta**: nei filtri restano le scelte e una riga di stato (per esempio «15
  menzioni inferite escluse»); il perché, la nota della legenda dei livelli, il legame grigio e che cosa cambia con
  le date ereditate compaiono in un riquadro con «Per saperne di più» o «Perché», al passaggio del puntatore, al tocco
  o con il tasto Tab (Esc lo chiude). Il riquadro è posato sulla finestra, così non lo taglia un pannello che scorre,
  e il lettore di schermo lo legge come descrizione del pulsante (Shneiderman 1996, «details on demand»,
  doi:10.1109/VL.1996.545307);
- **edizioni dello stesso atto** (REQ-VAL-32): quando la rete contiene documenti uniti da concordanze accettate,
  una riga sotto i filtri dice quanti documenti sono stati contati come un atto solo, con «Conta ogni edizione da
  sé» per tornare al conteggio separato; la scelta resta nell'indirizzo ed è un'etichetta tra i filtri attivi
  (docs/abbinamento.md);
- **i bordi si trascinano** (REQ-UI-60, richiesta del 24 dicembre 2026): tra filtri e rete, tra rete e mappa, prima della
  lettura e sopra la linea del tempo. Un lato non prende più del 30% della finestra e rete e mappa non scendono sotto i 220
  pixel di altezza; trascinato oltre il minimo, un pannello si chiude. Da tastiera si usano le frecce (con Maiusc a passi
  lunghi) e Invio, o il doppio clic, per tornare alla misura iniziale. Le scelte restano nella memoria del browser
  (`msn-esplora`), non nell'indirizzo: dipendono dallo schermo di chi guarda, non da ciò che cita. Sul telefono filtri e lettura
  sono fogli sopra il disegno, quindi si trascina solo il bordo tra rete e mappa;
- **rete e mappa partono grandi**: su una finestra di 1536×730 la rete era di 481×251 pixel, ora è di 575×418. I filtri partono
  in una colonnina sotto i 1700 pixel di larghezza, e la linea del tempo chiusa sotto gli 800 di altezza, tranne con la domanda
  «Tempo» o con un periodo già scelto. La mappa si apre sul 96% centrale dei luoghi, perché pochi lontanissimi la facevano
  aprire troppo larga: restano disegnati, e si trovano allargando;
- la barra del grafo sta su una riga: zoom e «Adatta» sono sul disegno, come sulla mappa, e le disposizioni in un menu;
- i **pannelli laterali** hanno testo più piccolo, colonne più strette e si chiudono tutti e due; se la lettura è chiusa e
  si sceglie un nodo, il suo pulsante si colora;
- nell'avanzata, «In evidenza» e misure per nodo sono una vista, **«Analisi»**, che
  prende il posto del grafo: un nome scelto lì porta al grafo con quel nodo al centro.

**Tutta pagina** (REQ-UI-42) mostra il solo banco di lavoro sull'intera finestra: spariscono testata e piede del portale, i
pannelli partono chiusi e si riaprono a richiesta. Dove il browser lo permette va a schermo intero e un telefono si gira in
orizzontale; all'uscita (stesso pulsante, o Esc) i pannelli tornano com'erano. Va a schermo intero la pagina e non il solo
riquadro, perché altrimenti suggerimenti e finestre resterebbero nascosti.

Il banco si adatta all'altezza della finestra e della testata, che cambia con le scelte attive. Su schermi più
stretti di 1024 punti o più bassi di 560, come quelli dei telefoni, le colonne tornano una sotto l'altra e la pagina
scorre: lì non c'è spazio per tenerle insieme.

## Sul telefono (REQ-UI-58)

Richiesta di Alessandro De Troia del 23 dicembre 2026. Prove in Chromium con i profili di iPhone 13 (390 punti, in verticale e in
orizzontale) e iPhone SE (320 punti) e con la rete pubblica del portale. Prima il disegno cominciava più di 600 punti sotto il
bordo, la scheda di chi si toccava circa 1000 punti sotto il disegno, e la pagina era più larga dello schermo. Ora, fino a
760 punti di larghezza, o con un telefono in orizzontale:

- le sei domande stanno su una riga, icona e nome; sotto, «Filtri» e le viste; poi subito il disegno;
- rete e mappa insieme stanno una sopra l'altra, abbastanza basse da vedersi nella stessa schermata; in orizzontale affiancate;
- **i filtri** si aprono in un foglio dal basso; **chi si tocca** si legge in un foglio che lascia in vista il disegno, si
  riduce al solo nome e, chiuso, toglie la scelta. Il nodo o il luogo scelto si sposta nella parte non coperta. Scelto un nome
  dalla lettura, alla chiusura si torna dove si leggeva;
- **col dito**: un tocco entro 16 punti da un nodo lo sceglie; un dito che parte da un nodo muove la rete e trascina il nodo solo
  se è già scelto, perché in una rete fitta si parte quasi sempre da sopra un nodo;
- il disegno non riempie mai lo schermo, così resta un bordo da cui far scorrere la pagina;
- i comandi principali sono alti almeno 40 punti; i campi hanno testo di 16 punti, sotto i quali Safari su iPhone ingrandisce la pagina;
- la spiegazione della linea del tempo e le note sulla rete si aprono a richiesta.

Le soglie (16 punti, altezze) sono scelte di disegno, non misure. Resta da provare su telefoni veri, soprattutto con Safari.

## Persone: dal grafo, non dai filtri

La rete grande è ridotta ai nodi più legati, e le persone dell'ambito sono decine di migliaia: un campo di ricerca nei
filtri ripeteva quello del grafo. Ora la rete ego si sceglie dal grafo:

- si tocca una persona e, nel riquadro Selezione, «Intorno a…» stringe la rete a lei; con altre persone già scelte
  «Aggiungi…» unisce le reti (chi compare con tutte resta in evidenza, REQ-ANA-25) e «Allarga» la toglie;
- «trova un nodo» cerca tra i nodi disegnati; se il nome non c'è, cerca tra le persone dell'ambito e le propone sotto
  la barra del grafo, con il numero di menzioni;
- nell'avanzata il numero di passi (1 o 2) sta tra i comandi del grafo, quando c'è almeno una persona scelta;
- le persone scelte restano come etichette rimovibili in alto («intorno a…»);
- un clic sullo sfondo del grafo, o Esc, toglie la scelta e riporta il riquadro alla lettura. Un trascinamento non
  conta come clic.

## Grandezza dei nodi e dei legami (REQ-ANA-32)

La grandezza di un nodo serve a distinguere: se la misura è quasi la stessa per tutti non dice nulla, e nodi tutti grandi
coprono i legami. Prima il nodo con il valore massimo aveva sempre 17 punti di raggio, quindi in una rete dove tutti hanno
lo stesso grado tutti ne avevano 17. Ora (`raggioNodi` e `spessoreLegami` in `frontend/src/rete.ts`):

- l'area segue ancora il valore, oltre un raggio minimo che tiene visibili anche i nodi più deboli;
- il raggio massimo dipende dallo spazio per nodo nel riquadro (tra 8 e 16 punti) e dal **contrasto** dei valori, cioè
  quanto la mediana è lontana dal massimo: con valori tutti uguali si ferma al 30% dell'intervallo;
- lo spessore dei legami segue lo stesso criterio, e il loro grigio resta chiaro, sullo sfondo
  rispetto ai nodi;
- **più legami ci sono, più sono trasparenti e sottili** (REQ-UI-61, richiesta del 24 dicembre 2026; `opacitaLegami`): fino a
  una cinquantina, in un riquadro da portatile, sono a tinta piena; con i mille delle sole persone l'opacità è circa un quarto, con i
  cinquemila di persone, gruppi e luoghi circa un decimo. Dove le linee si sovrappongono il grigio si somma, senza superare quello del
  tema: si vede dove la rete è fitta. I legami ripetuti più volte nelle fonti restano più visibili (fino a tre volte
  l'opacità dei più deboli). Anche le relazioni dichiarate si velano quando sono molte. I legami di chi si sceglie, o si
  indica con il puntatore, tornano più scuri; se resta accesa una parte della rete, l'opacità segue i legami disegnati;
- fino a 300 nodi, i nodi appena disposti si staccano quanto basta perché non si coprano;
- **oltre i 300 nodi il centro si allarga** (REQ-UI-62, richiesta del 24 dicembre 2026; `allargaCentro` e `allarga`): finite le
  forze, il gruppo principale si apre verso l'anello di chi ne è staccato, più al centro che ai margini, e poi i nodi che
  si coprono si scostano. Direzioni e vicinanze restano quelle delle forze, le distanze esatte no: non andavano misurate
  nemmeno prima. Dove lo spazio non basta, come sul telefono, i nodi si scostano solo in parte. Non succede se le forze si fermano a mano;
- grandezze e nomi si ricalcolano quando cambia il riquadro. Le soglie sono scelte di disegno, non misure.

## I nomi sul grafo (REQ-UI-66)

Richiesta del 26 dicembre 2026: i nomi si sovrapponevano tra loro e si confondevano con nodi e legami. Sigma li scrive
sempre a destra del nodo, senza guardare che cosa c'è. Ora li dispone il portale (`disponiNomi` in `frontend/src/nomi.ts`,
disegno in `GraphCanvas.vue`), a ogni movimento della rete:

- **un nome non ne copre mai un altro**, né finisce sotto i comandi o fuori dal riquadro. Si provano dodici posizioni attorno al
  nodo; chi non trova posto non si scrive e compare avvicinandosi;
- **sceglie per primo chi conta di più**: chi si indica o si è scelto (in grassetto), le persone cercate e i ponti, chi la domanda mette in
  risalto, poi i nodi più grandi;
- **un nome non copre i nodi**, salvo sfiorarne il bordo. Fanno eccezione le persone scelte o cercate e pochi nomi importanti (due sul
  telefono, fino a cinque in un riquadro largo), che si leggono anche dove la rete è fitta e prendono il lato che copre meno; e, se i nomi
  in vista sono pochi, i nodi più grandi, che possono coprirne in parte di più piccoli. I nodi in risalto non li copre nessuno. I nodi
  in secondo piano non tolgono posto;
- **dietro il nome c'è un fondo** del colore del riquadro, quasi pieno: i legami vi passano sotto e il testo si legge, anche nel
  tema scuro;
- **il testo cresce avvicinandosi**, da circa 12 a 17 punti; sul telefono si ferma a 14, perché nomi troppo larghi si
  toglierebbero il posto a vicenda. Segue il corpo del testo della pagina;
- un nome resta sul suo lato finché è libero, così non salta da una parte all'altra mentre si muove la rete.

## I livelli sullo stesso grafo (REQ-ANA-15)

Il legame disegnato di partenza è la co-presenza: chi è citato con chi. Le relazioni dichiarate dalle fonti
(parentela, uffici, signorie, rapporti economici…) sono **livelli** che si accendono sopra di essa, sullo stesso
grafo, in entrambe le modalità. La rete diventa così una rete multiplex (Kivelä et al. 2014; riferimenti e scelte in
`docs/livelli-semantici.md`).

- **La legenda è il comando.** Nel riquadro della rete, ogni livello con relazioni nell'ambito ha il suo pulsante, con
  il colore e il numero di coppie legate. La co-presenza si spegne solo se è acceso almeno un livello: la rete non
  resta mai vuota di legami per scelta.
- **Un livello che non si applica** resta spento, con il motivo scritto una volta per gruppo di livelli: vocabolario
  senza tipi per quel livello; relazioni che legano persone e luoghi quando la rete mostra solo persone; relazioni
  tra tipi di nodo non disegnati; nessuna relazione nelle fonti scelte.
- **Misure ricalcolate.** Il server costruisce la rete unita: per ogni coppia il peso è
  w(a,b) = Σₗ pₗ · wₗ(a,b), dove w della co-presenza è il peso della co-presenza (unità in comune) e w di un livello è
  il numero di attestazioni della relazione. I pesi pₗ valgono 1, e nella modalità avanzata si scelgono tra 0,1 e 10.
  Misure, comunità, «In evidenza», colori e dimensioni dei nodi si calcolano su questa rete. Una coppia legata ma mai
  citata insieme entra nella rete con il solo peso delle relazioni.
- **Avvertenza.** Se la co-presenza è accesa insieme ad altri livelli, il portale dice, nelle note sulla rete, quanti legami vengono solo dal
  testo, quanti hanno relazioni e quanta parte del peso porta la co-presenza. Sommare i livelli in un solo peso
  perde l'informazione su quale livello regge un legame: per leggere le relazioni da sole si spegne la co-presenza,
  o se ne abbassa il peso.
- **Linee leggere** (REQ-UI-43). Nella rete intera le relazioni hanno il colore del livello sfumato verso lo sfondo e al
  più 1,3 punti di spessore: prima, spesse e a colore pieno, coprivano i nodi e gli altri legami. Tornano a colore pieno
  quelle del nodo sotto il puntatore, del nodo o del legame scelto.
- **Dichiarata o inferita.** Le relazioni lette dalle formule e non ancora riviste hanno lo stesso colore, più tenue e
  sottile di quelle dichiarate o convalidate, e la legenda lo dice.
- **Indirizzo e reti salvate.** Livelli, co-presenza e pesi stanno nell'indirizzo citabile
  (`livelli=feudale,parentela&copresenza=0&pesi=parentela:2`, e `relazioni=parentela:consanguineo-di` se un livello è
  ristretto a un tipo, `gerarchia-relazioni.md`, sempre in ordine), nei filtri e nell'impronta della
  rete salvata, e si combinano con ambito, periodo, persone e luoghi. La scelta attiva compare tra le etichette
  rimovibili («con parentela e matrimonio, feudale»).
- **La domanda «Relazioni»** accende tutti i livelli con relazioni nell'ambito, se nessuno è acceso, e mette in luce
  le persone legate. La lettura conta le relazioni tra i nodi disegnati per livello, dice quante legano chi non è
  disegnato e quante coppie legate compaiono anche insieme nel testo: quelle che non vi compaiono sono ciò che la sola
  co-presenza non vedrebbe.

## Il profilo per livello e il legame scelto (REQ-ANA-17)

- **Dal nodo.** La Selezione mostra il profilo della scheda per livello (parenti, uffici, rapporti economici): ogni
  relazione con il tipo, l'origine, lo stato di revisione, il passo della fonte e il rimando al lettore. Le inferenze
  sono segnate «inferita»; le parentele di Wikidata dicono che non vengono da un passo. Un livello spento nel grafo
  resta nel profilo, segnato «spento nel grafo»: il profilo è della scheda, il grafo mostra i livelli scelti. «Compare
  con» parla sempre della sola co-presenza.
- **Dal legame.** Un clic su un legame del grafo lo sceglie: titolo con i due nomi, peso nella rete e peso per
  livello (co-presenza e attestazioni), tipi, origine, certezza, l'avviso se i due non sono mai citati insieme, i
  passi delle relazioni (`/api/relazioni/?entita=a&con=b`) e i passi in cui sono citati insieme
  (`/api/esplora/legame/?a=…&b=…` con i parametri dell'ambito, al più 20 passi con il totale). Nelle reti con più di
  30.000 legami il clic sui legami è spento, per non rallentare il disegno.
- **Disposizione ferma.** Quando cambiano solo livelli, co-presenza o pesi, la componente principale resta dov'è. Chi
  stava ai margini si sposta accanto ai suoi parenti, se una relazione appena accesa lo lega a qualcuno (REQ-UI-43): sul
  portale intero, il 23 dicembre 2026, 163 parentele su 282 legavano persone mai citate nella stessa frase, spesso isolate
  sull'anello esterno, e le loro linee attraversavano tutta la rete. Senza relazioni di questo tipo le forze non ripartono; i nodi nuovi (legati solo da una relazione) vanno accanto ai loro vicini, o in un anello
  attorno alla rete. Il confronto tra livelli si legge così sullo stesso disegno.

Le misure per livello e tra livelli (sovrapposizione, partecipazione, contrasti) restano nel riquadro «Livelli»
dell'avanzata (`docs/relazioni-multilivello.md`). La versione dimostrativa non contiene le relazioni e non mostra i
livelli.

## Come è fatta oggi la vista

Le scelte sopra sono in `frontend/src/views/EsploraView.vue`; la logica che non disegna (domande, letture,
connessione comune, «senza…», legami persona–luogo, matrice, cronologia) è in `frontend/src/esplora.ts`, con i test
in `frontend/tests/esplora.test.ts`.

| | Base (predefinita) | Avanzata |
|---|---|---|
| In alto | Base/Avanzata, Tutta pagina, Esporta; Indietro e Avanti | uguale |
| Sopra il grafo | selettore delle domande; scelta della vista | uguale |
| Sotto il grafo | filtri attivi come etichette rimovibili; note sulla rete; periodo, date ereditate, persone in vita e linea del tempo | anche dimensione, colore, peso minimo, nodi, componente principale |
| Filtri | una fonte o tutte | ambito per portale, tipo, raccolta ed edizioni; «Che cosa collegare» (unità e tipi di nodi); inferenze |
| Grafo | misura e colore decisi dalla domanda; comandi di disposizione dei nodi (forze, da capo, cerchio, comunità, distanzia; REQ-UI-56); «trova un nodo» anche fuori dalla rete disegnata; livelli delle relazioni dalla legenda o con «Relazioni»; clic su un legame | misura, colore, peso minimo, nodi disegnati, componente principale, passi della rete ego; peso di ogni livello |
| Viste | grafo, grafo e mappa, mappa; matrice solo con «Quali gruppi» | anche la matrice, con l'ordine a scelta, e «Analisi» |
| Pannello | Lettura, Selezione (con le relazioni della scheda) | anche Misure e Livelli |
| Vista «Analisi» | — | «In evidenza», misure per nodo; un nome scelto riporta al grafo |

- **Indirizzo.** Accanto ai parametri della rete stanno `modo=avanzata`, `domanda=…` e `mostra=…`, solo quando
  diversi dal predefinito. Le scelte fatte nell'avanzata e invisibili nella base (unità, tipi di nodi, ambito per
  portale) restano e compaiono come etichette rimovibili.
- **Grafo e mappa.** I legami persona–luogo vengono dalla rete a due tipi di nodi dello stesso ambito, periodo e
  unità, senza la rete ego, e si chiedono solo quando servono (mappa, «Luoghi», un nodo o un luogo scelto). Nella
  versione dimostrativa sono precalcolati anche per decenni e anni; dove manca il periodo si usano quelli di tutto
  l'ambito, e lo dicono le note della mappa: un pulsante «i» sotto lo zoom, al passaggio o al tocco,
  con un punto quando qualcosa resta fuori. Prima erano un paragrafo sotto la mappa, che le toglieva spazio (richiesta del 24
  dicembre 2026).
- **Zoom della linea del tempo** (REQ-ANA-31). Su un arco come 900–1400 un anno è largo poco più di un pixel. La finestra
  di anni in vista si stringe con la rotellina (dove la pagina scorre, con Ctrl o Cmd), con i pulsanti, anche «ingrandisci
  sul periodo scelto»; un doppio clic sulla striscia d'insieme, sotto le colonne, torna a tutto l'arco. Le date in vista e il periodo sono sempre scritti; le altezze si misurano sugli anni in
  vista. Trascinando sulle colonne si sceglie il periodo, e la rete si calcola una volta sola, al rilascio. La finestra
  non cambia la rete e non sta nell'indirizzo: solo il periodo sì; con la finestra
  stretta, «Usa questi anni» la sceglie come periodo. La logica è in `frontend/src/tempo.ts`.
- **Periodo: due caselle e una linea, la stessa scelta** (REQ-UI-65, richiesta del 26 dicembre 2026). Le maniglie della
  striscia d'insieme sono gli estremi del periodo, non più della finestra: trascinandole le caselle scrivono gli anni,
  scrivendo negli anni le maniglie si spostano. Il centro sposta il periodo intero; fuori se ne traccia uno nuovo.
  - Una casella vuota, o una maniglia al bordo, non mette limiti da quel lato; vuote tutte e due, nessun filtro.
  - Un anno che scavalca l'altro estremo se lo porta dietro; un indirizzo con gli estremi al contrario si raddrizza, come
    sul server. Ciò che non è un anno intero non cambia niente.
  - Se nell'ambito i documenti con data ereditata sono più di quelli con data propria, scegliere un periodo aggiunge le
    ereditate, con un avviso e il comando per toglierle. Senza, sul portale «fino al 1250» lasciava un nodo su 894, perché
    621 dei documenti della rete non hanno data propria. Un indirizzo aperto non le aggiunge da sé, ma dice quanti testi
    restano fuori (`docs/date-ereditate.md`).
- **Fonti scollegate e linea del tempo.** Anni, documenti e menzioni della persona vengono dalle sole versioni in uso
  delle fonti attive (REQ-AGG-09), anche quando la stessa combinazione era in cache o l'indirizzo nomina la fonte
  scollegata: lo verifica `test_la_linea_del_tempo_non_mostra_gli_anni_di_una_fonte_spenta`. La spiegazione sotto la
  linea dice da quante fonti collegate vengono i dati.
- **«Che cosa succede senza…».** Toglie una persona dalla rete disegnata e dice quante parti separate restano e chi
  perde tutti i legami: è un esperimento sulla vista, i dati e le misure non cambiano.
- **Esporta.** Scheda con domanda, indirizzo, fonti e versioni, rete e impronta, scelte, lettura, avvertenze, licenze,
  attribuzione e citazione; la citazione anche in BibTeX, RIS e CSL-JSON (REQ-ESP-09); con un account, la rete disegnata in GraphML, GEXF, CSV e nei formati a più livelli (REQ-ESP-01, `docs/esporta.md`).
- **Ancora da fare.** Immagini PNG e SVG del grafo; l'asse dell'ordine del racconto per le cronache senza date; la domanda «Racconto e documenti», che richiede le
  schede riconciliate tra cronache e registri; la verifica con gli storici (REQ-CMP-11).

## Riferimenti

Letti per intero: Shneiderman 2003, Ceneda et al. 2017 e Heer e Shneiderman 2012 (copie degli autori); Lee et al.
2006 (copia di Microsoft Research); Okoe et al. 2019 e Ren et al. 2019 (manoscritti accettati in NSF-PAR); Lundgard e
Satyanarayan 2022 (preprint arXiv 2110.04406). Ghoniem et al. 2005 non è stato letto per intero. I DOI sono verificati.

- Ceneda D., Gschwandtner T., May T., Miksch S., Schulz H.-J., Streit M., Tominski C. (2017), Characterizing guidance
  in visual analytics, *IEEE Transactions on Visualization and Computer Graphics* 23(1), 111–120,
  [doi:10.1109/TVCG.2016.2598468](https://doi.org/10.1109/TVCG.2016.2598468).
- Ghoniem M., Fekete J.-D., Castagliola P. (2005), On the readability of graphs using node-link and matrix-based
  representations: a controlled experiment and statistical analysis, *Information Visualization* 4(2), 114–135,
  [doi:10.1057/palgrave.ivs.9500092](https://doi.org/10.1057/palgrave.ivs.9500092) (non letto per intero).
- Heer J., Shneiderman B. (2012), Interactive dynamics for visual analysis, *Communications of the ACM* 55(4), 45–54,
  [doi:10.1145/2133806.2133821](https://doi.org/10.1145/2133806.2133821).
- Lee B., Plaisant C., Parr C. S., Fekete J.-D., Henry N. (2006), Task taxonomy for graph visualization, *BELIV '06*,
  1–5, [doi:10.1145/1168149.1168168](https://doi.org/10.1145/1168149.1168168).
- Lundgard A., Satyanarayan A. (2022), Accessible visualization via natural language descriptions: a four-level model
  of semantic content, *IEEE Transactions on Visualization and Computer Graphics* 28(1), 1073–1083,
  [doi:10.1109/TVCG.2021.3114770](https://doi.org/10.1109/TVCG.2021.3114770).
- Okoe M., Jianu R., Kobourov S. (2019), Node-link or adjacency matrices: old question, new insights, *IEEE
  Transactions on Visualization and Computer Graphics* 25(10), 2940–2952,
  [doi:10.1109/TVCG.2018.2865940](https://doi.org/10.1109/TVCG.2018.2865940).
- Ren D., Marusich L. R., O'Donovan J., Bakdash J. Z., Schaffer J. A., Cassenti D. N., Kase S. E., Roy H. E., Lin W.,
  Höllerer T. (2019), Understanding node-link and matrix visualizations of networks: a large-scale online experiment,
  *Network Science* 7, 242–264, [doi:10.1017/nws.2019.6](https://doi.org/10.1017/nws.2019.6).
- Shneiderman B. (2003), Promoting universal usability with multi-layer interface design, *Proceedings of the 2003
  Conference on Universal Usability (CUU '03)*, 1–8, [doi:10.1145/957205.957206](https://doi.org/10.1145/957205.957206).
