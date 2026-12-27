# Esplora: muovere la rete e leggerla

Questa pagina descrive i comandi del grafo in Esplora (REQ-ANA-13), il riquadro «In evidenza» (REQ-ANA-14) e
l'inclusione automatica delle menzioni inferite (REQ-RET-09). Per ogni scelta di metodo c'è il riferimento.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

## Principio

Lo schema seguito è quello di Shneiderman (1996): prima si vede l'insieme, poi si avvicina e si filtra, e infine si
guardano i dettagli a richiesta. Herman, Melançon e Marshall (2000) indicano gli stessi strumenti per le reti grandi:
filtrare, mettere a fuoco una parte e navigare la vista.

Il server calcola la rete e le misure per nodo. Il browser si occupa solo di ciò che serve a guardarla: disposizione,
filtri della vista e riquadro «In evidenza». Così questi calcoli non pesano sul server.

Seguendo i «dettagli a richiesta» di Shneiderman, la tabella «Misure per nodo» è chiusa all'apertura della pagina:
si apre con un clic sul titolo, e solo allora viene ordinata e disegnata (i primi 100 nodi per la misura scelta).

## Fonti: cercare e aggiungere

Le edizioni sono ormai troppe per un elenco di caselle (richiesta del 14 dicembre 2026, REQ-UI-26). Le fonti si
scelgono come le persone:
- un solo campo cerca tra le edizioni dell'ambito, per titolo, portale o tipo;
- Invio o un clic aggiungono una fonte, che compare come etichetta con la ×;
- se non c'è nessuna scelta, la rete usa tutte le fonti dell'ambito.

Nella modalità avanzata portale, tipo e raccolta restringono le edizioni che il campo propone.

Allo stesso modo, menzioni inferite e date ereditate sono etichette con la × quando sono accese e «+ menzioni inferite»
o «+ date ereditate» quando sono spente. Si tolgono anche da «Stai guardando», senza riaprire i filtri.

## Persone e reti ego

In un ambito grande le persone sono migliaia: non c'è un elenco da scorrere. Si scrive un nome (almeno due lettere)
e compaiono le persone dell'ambito che lo contengono, anche tra le varianti ricondotte, le più citate prima. Una
persona scelta compare sopra la casella con una × per toglierla, e la rete si riduce alla sua rete ego: la persona,
chi le sta accanto e i legami tra loro (Crossley et al. 2015). Si possono aggiungere altre persone (fino a 20): la rete
diventa l'unione delle loro reti ego, con i legami tra una cerchia e l'altra, così si vede se le cerchie si toccano e
attraverso chi. Anche dal nodo scelto nel grafo si può aggiungere una persona alla rete ego.

Nell'indirizzo le persone sono `persona=11,12`, in ordine. Una sola persona resta registrata come prima nelle reti
salvate, quindi la stessa combinazione mantiene la stessa impronta. La versione dimostrativa, senza server, cerca tra
le persone più citate che conosce.

## Comandi del grafo

| Comando | Cosa fa |
|---|---|
| **+ / −**, rotella, pizzico | avvicina e allontana |
| **Adatta** (tasto `0`) | riporta tutta la rete nella cornice |
| frecce da tastiera | spostano la vista, con il grafo selezionato |
| trascinare lo sfondo | sposta la vista |
| trascinare un nodo | sposta il nodo; la cornice resta ferma finché lo si tiene |
| passare sopra un nodo | restano in vista i suoi vicini e i suoi legami, il resto si spegne |
| **Trova** | cerca un nodo per nome, lo sceglie e lo porta al centro |
| **Schermo intero** | il grafo occupa lo schermo |

Un nodo scelto dalla tabella delle misure o dal riquadro «In evidenza» si porta al centro del grafo. Un nodo scelto
cliccandolo sul grafo resta dov'è.

## Disposizioni

- **Forze**: ForceAtlas2 (Jacomy et al. 2014), con il peso dei legami. Riparte dalle posizioni attuali. Oltre 300 nodi
  il calcolo gira in un Web Worker, fuori dal filo principale della pagina, su una copia del grafo: il disegno riceve
  le posizioni ogni 150 ms, invece che a ogni iterazione. Oltre 1000 nodi usa l'approssimazione di Barnes e Hut
  (1986), che costa n log n invece di n² per iterazione. Con più di 3000 legami, mentre le forze girano si disegnano
  solo i nodi, come durante lo spostamento della vista, e i legami ricompaiono quando la disposizione si ferma: rifare
  il disegno di decine di migliaia di legami a ogni passo occupava la pagina e rallentava anche il calcolo. Dove il
  browser non ha i Web Worker si torna alle fette di circa 12 ms tra un disegno e l'altro. Si ferma con **Ferma**
  quando la figura basta.
- **Da capo**: ricomincia la disposizione a forze da un cerchio; oltre 300 nodi dalle comunità raccolte in dischi
  (come **Comunità**), da cui le forze arrivano prima a una figura leggibile.
- **Cerchio**: tutti i nodi su un cerchio. Quelli della stessa comunità (Louvain, calcolata dal server) stanno vicini e,
  dentro ogni comunità, i più grandi vengono per primi. Così si vedono i legami tra una comunità e l'altra.
- **Comunità**: ogni comunità in un disco, con il metodo del circle packing (Wang et al. 2006). Il generatore casuale è
  fissato: la stessa rete dà sempre la stessa figura.
- **Distanzia**: allarga i nodi che si sovrappongono sullo schermo e li sposta il meno possibile. È l'algoritmo
  Noverlap di Gephi, nella versione di graphology.

Dimensione, colore, tema e nodo scelto cambiano solo l'aspetto dei nodi, non la loro posizione. Le posizioni si
ricordano nodo per nodo. Quando un filtro toglie o aggiunge nodi, quelli rimasti restano al loro posto e quelli nuovi
nascono accanto ai loro vicini. Chi guarda conserva così la sua «mappa mentale» della rete (Misue et al. 1995).

Chi ha chiesto al sistema di ridurre il movimento vede le disposizioni comparire subito, senza animazione.

## Reti grandi

- Una rete fino a 300 nodi si dispone prima di essere disegnata. Una più grande si dispone sotto gli occhi di chi
  guarda, per al massimo 300 iterazioni o 8 secondi, e si può fermare prima. La prima volta parte dalle comunità
  raccolte in dischi e non da un solo cerchio: le forze hanno meno da sciogliere e non c'è la fase «a cono».
- Con più di 3000 legami, i legami si nascondono mentre si sposta la vista e mentre girano le forze.
- Misura su una rete sintetica di 1500 persone e 19.955 legami (Chromium senza scheda grafica, 18 dicembre 2026):
  disposizione conclusa in circa 2,5 secondi invece di interrotta a 8; pagina bloccata per 0,26 secondi in tutto
  invece di 3,1.
- Ci sono tre filtri della sola vista: **peso minimo** dei legami, **solo la componente principale** e
  **nodi disegnati**, cioè i primi per forza. Con più di 1500 nodi la vista parte dai 1000 più forti e lo dice, con
  l'invito a disegnare tutto.

I filtri della vista non ricalcolano la rete: statistiche e misure restano quelle della rete intera, e le note sulla rete
lo ricordano, con il numero di nodi e legami della rete intera.

### Rete ridotta ai nodi più legati (REQ-NF-06)

Con decine di edizioni la rete del portale arriva a decine di migliaia di persone: troppe per un browser e per una
lettura. Il server allora manda **i nodi più legati** (per forza, cioè la somma dei pesi dei legami, calcolata sulla
rete intera) fino a un limite, **1.500** se non si sceglie altro, e sempre le persone scelte per la rete ego. Sopra
il grafo l'avviso «Rete ridotta» dice quanti nodi e legami si vedono su quanti, e permette di mostrarne 500, 1.500,
3.000 o 5.000; la scelta va nell'indirizzo («limite=3000») solo se è diversa da quella solita. Per il resto della
rete si restringe l'ambito: fonti, periodo, persone. È la strada di van Ham e Perer (2009): partire da una parte
rilevante e allargare a richiesta, invece di disegnare tutto.

Sulla rete mostrata le misure sono calcolate e dichiarate così:

- **betweenness** e **closeness** stimate da pochi pivot (24 in Esplora; per le reti salvate da 32 a 100 secondo la
  dimensione), con seme fisso, e la scheda esportata dice quanti. La closeness stimata segue Eppstein e Wang (2004):
  le distanze da un campione di nodi bastano a stimarla con errore piccolo; le componenti piccole si calcolano esatte;
- comunità di Louvain e modularità come sempre;
- il coefficiente di aggregazione medio si omette nella rete ridotta.

La **rete salvata** si calcola sempre intera, in un lavoro in coda. Dal 23 dicembre 2026 Esplora non ha più la sezione
«Reti salvate»: le reti già salvate restano nella base di dati e si riaprono dal loro indirizzo (`/esplora?rete=N`), con
impronta, verifiche e, per chi ha un account, esportazione (`docs/esporta.md`). Nuove reti si salvano dall'API (`POST /api/esplora/salva/`) o con `manage.py calcola_rete`.

Il risultato di una combinazione resta in cache per sei ore e vale finché i dati non cambiano: ogni modifica a schede,
fonti, versioni o menzioni lo invalida. Dopo ogni importazione il server prepara l'esplorazione di partenza (tutto il
portale, persone, frase), che compare tra le **Attività in corso**, così chi apre Esplora la trova pronta.

## Riquadro «In evidenza»

È calcolato nel browser sulla rete disegnata e si aggiorna a ogni filtro:

- **La rete**: densità, grado medio, centralizzazione del grado (Freeman 1978), transitività, cioè la
  quota di triadi connesse chiuse in triangolo (Wasserman e Faust 1994), componenti, e quota di nodi con menzioni
  inferite. Sopra i 5 milioni di passi di calcolo la transitività non si calcola.
- **Primi per misura**: i tre nodi con il valore più alto di grado, forza, betweenness, closeness ed eigenvector. I
  valori sono quelli del server; a parità di valore, i nodi seguono l'ordine alfabetico.
- **Ponti tra gruppi** e **A un passo dal centro**: tolti i nodi centrali, chi mette in contatto gruppi diversi e chi
  porta al centro chi non vi è legato (Burt 1992; Gould e Fernandez 1989; REQ-ANA-36, `docs/ponti-tra-gruppi.md`).
- **Legami più forti** e **comunità maggiori**, ognuna con il suo nodo più forte.
- **Spiegazioni in parole**, in quattro paragrafi:
  - **Coesione**: densità, grado medio, componenti, e che cosa vogliono dire per l'unità di co-presenza scelta;
  - **Chi sta al centro**: centralizzazione, il nodo con più legami, chi emerge per forza e per prestigio (eigenvector);
  - **Chi fa da ponte**: l'intermediario principale, il primo ponte tra gruppi e la prima porta verso il centro;
  - **Gruppi e cerchie**: comunità e modularità, transitività, peso delle menzioni inferite.

Le spiegazioni sono frasi fisse in cui entrano i valori della rete: le soglie scelgono la formulazione (per esempio
densità da 0,3 «molto densa», da 0,1 «abbastanza densa», da 0,03 «rada»; centralizzazione da 0,5 «accentrata»;
modularità da 0,4 «ben separate», da 0,3 «riconoscibili»). Non c'è testo generato: la stessa rete dà sempre le stesse
frasi. Le soglie sono indicative, non test statistici (Newman 2006 indica 0,3 come soglia pratica per la modularità).
Per dire se una struttura è più marcata del caso serve il modello nullo, che si calcola
sulle reti salvate con `manage.py verifica_rete`.

Ogni parola sottolineata delle spiegazioni, e ogni nome di statistica nelle schede, mostra al passaggio del puntatore,
al tocco o con il tasto Tab il valore e una definizione breve; un lettore di schermo la legge come descrizione.

Con la co-presenza la transitività è alta per costruzione: chi compare nella stessa unità è legato a tutti gli altri.
Le spiegazioni lo dicono.

## Menzioni inferite incluse da sé

Nei registri della cancelleria angioina, su Mezzogiorno medievale, le persone sono identificate dalla conversione in TEI
della fonte. Il portale le registra quindi come inferenze dichiarate, e di norma le inferenze sono escluse. Senza di
esse, però, la rete delle sole persone sarebbe vuota.

La regola è questa. Se senza inferenze la rete è vuota, o le inferenze sono almeno il 90% delle menzioni dell'ambito,
Esplora le include da sé e lo dice; si tolgono con la × dell'etichetta «con menzioni inferite». Chi le esclude mantiene la sua scelta finché non
cambia ambito. L'indirizzo registra `inferenze=1`, quindi la combinazione citata si riapre uguale.

## Solo persone in vita

Accanto al periodo, «+ solo persone in vita» toglie chi, secondo le date di Wikidata, non era in vita negli anni scelti.
È spenta all'inizio e chi non ha date resta (`docs/persone-in-vita.md`, REQ-ANA-35).

## Senza presenze d'ufficio

«+ senza presenze d'ufficio» toglie sovrani, notai, giudici e cancellieri che compaiono negli atti per la loro funzione. È
spento all'inizio; chi esce è nominato e la modalità avanzata dà i motivi, permette di tenerlo e confronta la rete con e senza
(`docs/presenze-ufficio.md`, REQ-RET-13).

## Mappa dei luoghi

I luoghi georeferenziati stanno su una mappa Leaflet. L'area di ogni cerchio è proporzionale al peso del luogo rispetto
al più citato, così i luoghi grandi non coprono quelli vicini. Lo sfondo sono le tessere di OpenStreetMap. Se non si
possono caricare, la mappa passa da sé a uno sfondo semplice con le sole terre emerse, senza confini moderni, che nel
Medioevo non c'erano: succede nella versione dimostrativa, che blocca le immagini esterne, e in un'installazione senza
accesso a internet (bastano quattro tessere non arrivate). Le terre emerse sono quelle di Natural Earth alla scala
1:50 milioni, in pubblico dominio, prese dal pacchetto `world-atlas` e ritagliate attorno a Europa e Mediterraneo da
`frontend/scripts/sfondo-mappa.mjs` (circa 260 kB, caricati solo quando servono).

## Riferimenti

- Crossley, N., Bellotti, E., Edwards, G., Everett, M. G., Koskinen, J., Tranmer, M. (2015). *Social Network Analysis
  for Ego-Nets*. London, SAGE. [doi:10.4135/9781473911871](https://doi.org/10.4135/9781473911871)
- Barnes, J., Hut, P. (1986). A hierarchical O(N log N) force-calculation algorithm. *Nature* 324, 446–449.
  [doi:10.1038/324446a0](https://doi.org/10.1038/324446a0)
- Bonacich, P. (1987). Power and centrality: a family of measures. *American Journal of Sociology* 92(5), 1170–1182.
  [doi:10.1086/228631](https://doi.org/10.1086/228631)
- Burt, R. S. (1992). *Structural Holes: The Social Structure of Competition*. Cambridge (MA), Harvard University Press.
- Eppstein, D., Wang, J. (2004). Fast approximation of centrality. *Journal of Graph Algorithms and Applications* 8(1),
  39–45. [doi:10.7155/jgaa.00081](https://doi.org/10.7155/jgaa.00081)
- Freeman, L. C. (1978). Centrality in social networks conceptual clarification. *Social Networks* 1(3), 215–239.
  [doi:10.1016/0378-8733(78)90021-7](https://doi.org/10.1016/0378-8733(78)90021-7)
- Gould, R. V., Fernandez, R. M. (1989). Structures of mediation: a formal approach to brokerage in transaction
  networks. *Sociological Methodology* 19, 89–126. [doi:10.2307/270949](https://doi.org/10.2307/270949)
- Herman, I., Melançon, G., Marshall, M. S. (2000). Graph visualization and navigation in information visualization: a
  survey. *IEEE Transactions on Visualization and Computer Graphics* 6(1), 24–43.
  [doi:10.1109/2945.841119](https://doi.org/10.1109/2945.841119)
- Jacomy, M., Venturini, T., Heymann, S., Bastian, M. (2014). ForceAtlas2, a continuous graph layout algorithm for
  handy network visualization designed for the Gephi software. *PLoS ONE* 9(6), e98679.
  [doi:10.1371/journal.pone.0098679](https://doi.org/10.1371/journal.pone.0098679)
- Misue, K., Eades, P., Lai, W., Sugiyama, K. (1995). Layout adjustment and the mental map. *Journal of Visual
  Languages and Computing* 6(2), 183–210. [doi:10.1006/jvlc.1995.1010](https://doi.org/10.1006/jvlc.1995.1010)
- Newman, M. E. J. (2006). Modularity and community structure in networks. *PNAS* 103(23), 8577–8582.
  [doi:10.1073/pnas.0601602103](https://doi.org/10.1073/pnas.0601602103)
- Shneiderman, B. (1996). The eyes have it: a task by data type taxonomy for information visualizations. *Proceedings
  1996 IEEE Symposium on Visual Languages*, 336–343. [doi:10.1109/VL.1996.545307](https://doi.org/10.1109/VL.1996.545307)
- van Ham, F., Perer, A. (2009). «Search, show context, expand on demand»: supporting large graph exploration with
  degree-of-interest. *IEEE Transactions on Visualization and Computer Graphics* 15(6), 953–960.
  [doi:10.1109/TVCG.2009.108](https://doi.org/10.1109/TVCG.2009.108)
- Wang, W., Wang, H., Dai, G., Wang, H. (2006). Visualization of large hierarchical data by circle packing. *CHI '06*,
  517–520. [doi:10.1145/1124772.1124851](https://doi.org/10.1145/1124772.1124851)
- Wasserman, S., Faust, K. (1994). *Social Network Analysis: Methods and Applications*. Cambridge University Press.
  [doi:10.1017/CBO9780511815478](https://doi.org/10.1017/CBO9780511815478)

## Banco di lavoro e modalità (previsto)

Decisioni del 7 dicembre 2026 (REQ-UI-12…14, REQ-CMP-01, REQ-ESP-06…09):

- **Modalità base, guidata, pubblica e predefinita.** Si parte da una domanda («Chi sta al centro», «Chi fa da ponte»,
  «Quali gruppi», «Che cosa cambia nel tempo», «Dove», «Racconto e documenti») che imposta rete, misure, colori e
  lettura in parole. Filtri: fonti, periodo e «Intorno a chi» (persone cercate per nome); il tipo di nodi lo decide la
  domanda. *Aggiornamento del 19 dicembre 2026:* le persone si scelgono dal grafo e non più dai filtri; alle domande si
  è aggiunta «Relazioni» (`docs/esplora-interfaccia.md`).
- **Modalità avanzata, libera per tutti** con un interruttore e senza account, perché è visualizzazione sui dati. Ha
  tutti i parametri di oggi; la scelta del tipo di nodi diventa «Che cosa collegare». L'accesso serve solo per le decisioni
  personali e le segnalazioni.
- **Banco a tre zone** invece della pagina lunga: barra della domanda con le scelte attive come etichette; filtri in
  una colonna che si apre a richiesta; grafo a tutta altezza con comandi e livelli sul disegno; grafo, mappa e matrice
  come viste della stessa selezione; pannello di lettura con le schede «Lettura», «Nodo», «Misure»; linea del tempo
  come striscia sempre visibile su cui si sceglie il periodo.
- **Grafo e mappa collegati nei due sensi** (REQ-ANA-22…24, REQ-UI-15): la domanda «Dove» li affianca; una persona
  scelta accende i suoi luoghi, un luogo scelto accende le persone legate; il significato del legame è sempre scritto.
  Le persone non stanno sulla mappa, che porta solo i luoghi (`docs/persone-e-luoghi.md`).
- **Fondamenti dell'interfaccia** (strati, grado di guida, domande come compiti, grafo o matrice, cronologia, letture in
  parole): `docs/esplora-interfaccia.md` (REQ-UI-16, 17, REQ-ANA-25).
- **Esporta** in ogni vista: immagine, scheda con fonti, versioni, filtri, avvertenze e citazione, pacchetto con i dati
  (`docs/esporta.md`).
- **Date ereditate** (12 dicembre, REQ-ARR-26, REQ-ANA-26): i documenti senza data propria prendono il periodo coperto
  dalla fonte o dalla raccolta. Nella linea del tempo stanno sopra i datati, più chiari e tratteggiati. Nel periodo
  entrano solo con «usa anche le date ereditate», che elenca i problemi (spalmatura uniforme, legami fuori dal tempo,
  tempo del racconto, peso delle date larghe, nessun uso per datare). Accanto alla rete si legge la quota del peso
  ereditato (`docs/date-ereditate.md`).

