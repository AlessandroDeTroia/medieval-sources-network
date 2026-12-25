# Persone e luoghi: che cosa li lega e come si mostra

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota di progetto per i requisiti REQ-ARR-23, REQ-ANA-22…24 e REQ-UI-15; lo stato di ciascuno è in
`docs/requisiti.yml` e nella sezione «Com'è oggi». Precisa REQ-RET-05,
REQ-ANA-04, REQ-ANA-11 e REQ-CMP-09. Le scelte seguono due letterature: l'analisi delle reti, storica e generale,
per il significato del legame; la visualizzazione dell'informazione per il modo di mostrarlo.

## Il problema

Nella prima bozza di Esplora base grafo e mappa erano due schede quasi indipendenti. L'unico legame era nascosto:
scelta una persona, la mappa accendeva i luoghi citati con lei. Chi guarda non capiva né come passare dall'una
all'altra né che cosa volesse dire il legame. Le domande sono due: che cosa lega una persona a un luogo, e come lo si
rende visibile.

## Che cosa lega una persona a un luogo

Un legame persona–luogo è un'asserzione della fonte, come ogni fattoide (`docs/livelli-semantici.md`), con passo,
provenienza e certezza. I tipi previsti sono:

| Tipo | Esempio | Da dove viene |
|---|---|---|
| **citati insieme** | persona e luogo nella stessa frase o nello stesso atto | co-presenza nel testo |
| **presenza** | luogo di emissione di un atto, battaglia, assedio, soggiorno | modulo delle relazioni (`presenza-in`): «apud», «in obsidione», verbi di soggiorno e arrivo, chi dà l'atto nella datazione; per i sovrani anche i Regesta Imperii, dato esterno |
| **ufficio o giurisdizione** | giustiziere di Capitanata, castellano di Lucera | modulo delle relazioni (`ufficio-in`) |
| **signoria** | conte di Acerra, signore di un castello | modulo delle relazioni (`signore-di`) |
| **possesso** | feudo, casale, beni | modulo delle relazioni (`possesso-di`): concessioni e tenute; inventari e cedole no |
| **origine** | «de Luceria», «natus in» | modulo delle relazioni (`origine-da`) |

Il tipo cambia la lettura. I luoghi di **presenza** di una persona raccontano i suoi spostamenti; i luoghi **citati
insieme** raccontano lo spazio del racconto o dell'atto, e non dicono che la persona sia stata lì. Nelle fonti
narrative il legame vale «secondo l'autore», come la co-presenza tra persone (`docs/domande-reti-storiche.md`). I
tipi diversi dalla co-citazione arrivano dal modulo delle relazioni (REQ-ARR-17, 22) e restano inferenze finché uno
studioso non li convalida.

## Persone e luoghi come rete a due modi

Persone e luoghi sono due insiemi diversi di nodi: la rete che li lega è **a due modi** (bipartita). I luoghi possono
essere nodi a pieno titolo, con la loro centralità: sedi amministrative ed ecclesiastiche, località collegate da
strade ([Preiser-Kapeller 2012](https://doi.org/10.1017/9789048516865.044)).

Dalla rete a due modi si ricavano due reti a un modo: persone legate perché condividono luoghi, luoghi legati perché
condividono persone. [Borgatti e Everett (1997)](https://doi.org/10.1016/S0378-8733(96)00301-2) mostrano che la
proiezione perde informazione: due coppie con lo stesso numero di luoghi in comune possono condividerne di diversi,
e trasformare i conteggi in sì/no per calcolare vicinanza e intermediazione ne perde ancora di più. La rete bipartita
invece conserva tutto, perché si sa sempre chi è legato a quale luogo. Ne seguono tre regole:

- in modalità avanzata si mostra la rete bipartita, e ogni proiezione porta l'avvertenza della perdita;
- la **densità** usa il denominatore a due modi, il prodotto delle due numerosità, non quello della rete a un modo;
- **grado, vicinanza e intermediazione** si normalizzano con le formule a due modi: il grado si divide per la
  numerosità dell'altro insieme, non per n−1. La normalizzazione può cambiare l'ordine dei nodi, quindi la si
  dichiara.

## Come si mostra

La rassegna di [Schöttler et al. (2021)](https://doi.org/10.1111/cgf.14198), su 95 articoli, distingue le reti
disegnate sulla mappa (i nodi stanno nel loro luogo) dalle viste **affiancate**, con mappa e rete una accanto
all'altra. Sulla mappa i nodi nello stesso punto si coprono, i legami lunghi schiacciano quelli brevi e la posizione
non può più dire altro. Le viste affiancate riducono molto l'ingombro e lasciano scegliere per la rete il disegno
migliore. In cambio chi guarda deve collegare a mente le due viste, e servono meccanismi che rendano visibile il
legame tra l'una e l'altra.

Per le persone c'è un problema in più. Gli autori chiamano «problema inverso» il caso di un nodo con più posizioni,
come una persona legata a molti luoghi, e non conoscono tecniche che lo risolvano per le reti geografiche. Anche le
posizioni mancanti, l'incertezza della localizzazione e le reti che cambiano nel tempo vi risultano poco esplorate.
Per questo il portale **non mette le persone sulla mappa**: mette sulla mappa solo i luoghi.

Il modo classico di legare viste diverse è la **selezione collegata** (brushing and linking): ciò che si sceglie in una
vista si illumina nelle altre ([Roberts 2007](https://doi.org/10.1109/CMV.2007.20)). Le linee guida di
[Wang Baldonado, Woodruff e Kuchinsky (2000)](https://doi.org/10.1145/345513.345271), tratte da esperienza di
progetto e non da esperimenti, chiedono che il legame tra le viste sia evidente (evidenziazione, allineamento),
che la risposta arrivi entro circa un decimo di secondo, altrimenti le viste vanno mostrate come scollegate, e che
la selezione a senso unico si eviti perché disorienta. Chiedono anche di usare il minor numero di viste
giustificato dai dati e di tener conto dello spazio: affiancate quando lo schermo lo permette, una per volta sugli
schermi piccoli.

## Scelte per il portale

- **Modalità base: viste collegate nei due sensi** (REQ-ANA-22). Grafo e mappa sono affiancati di norma (REQ-UI-56).
  Una persona scelta nel grafo accende i suoi luoghi sulla mappa; un luogo scelto sulla mappa accende nel grafo le
  persone legate a lui e attenua le altre. Periodo e linea del tempo filtrano le due viste insieme, legami
  persona–luogo compresi. Sul telefono le viste si alternano e la selezione resta.
- **Il significato del legame è sempre scritto** (REQ-UI-15): sulla mappa, nel pannello e nella scheda esportata
  («citati nella stessa frase: non dice che la persona vi sia stata»).
- **Modalità avanzata: rete a due modi e rete dei luoghi** (REQ-ANA-23; la rete dei luoghi sulla mappa è in entrambe le modalità, REQ-ANA-04). «Che cosa collegare: persone e luoghi»
  mostra la rete bipartita con misure a due modi. La rete dei luoghi (luoghi legati da persone in comune) si può
  disegnare anche sulla mappa, perché ogni luogo ha una posizione sola. Le proiezioni portano l'avvertenza della
  perdita.
- **Percorsi** (REQ-ANA-24): i luoghi di una persona uniti nell'ordine delle date o del testo, solo per i legami di
  **presenza**. Un percorso fatto di semplici citazioni sarebbe un itinerario inventato. Le date e i luoghi incerti si
  mostrano come incerti.
- **Tipi di legame persona–luogo** (REQ-ARR-23): il modulo delle relazioni assegna il tipo; ogni vista dice quali
  tipi sono accesi, come i livelli tra persone.

La bozza navigabile della modalità base (7 dicembre 2026) mostra già le viste collegate nei due sensi su
Pseudo-Iamsilla, con i soli legami «citati insieme».

## Com'è oggi

*Stato al 25 dicembre 2026.*

**Gli stessi filtri del grafo** (REQ-ANA-33). Luoghi, legami e conteggi della mappa seguono ciò che il grafo mostra:

- con una **rete ego** la mappa ha i luoghi delle persone scelte; un luogo toccato elenca solo persone di quella rete. Prima
  vi restavano anche i luoghi legati per ufficio, signoria, origine o presenza a chiunque altro dell'ambito;
- con i **filtri del disegno** (peso minimo, numero di nodi, componente principale, «senza…») restano i luoghi legati alle
  persone disegnate, e il cerchio conta quei legami; le note della mappa lo dicono. La riduzione automatica di una rete
  grande non toglie luoghi, perché non è una scelta di chi guarda;
- un **tipo di legame spento** toglie i luoghi che solo quel tipo portava sulla mappa;
- **«citati insieme»** conta solo la citazione nel testo, anche con i livelli delle relazioni accesi nel grafo;
- le **presenze dei Regesta Imperii** valgono solo per chi la rete conta con il periodo e le inferenze scelti: con un periodo,
  un sovrano citato solo in documenti senza data o di altri anni non è nella rete, e non è nemmeno sulla mappa. Anche i
  legami da rivedere si contano nel solo periodo.

**Cerchi secondo lo zoom** (REQ-ANA-34, `frontend/src/mappa.ts`). Prima un cerchio aveva lo stesso raggio, da 3 a 18 pixel, a
ogni zoom: con l'Italia intera i luoghi stanno a pochi pixel l'uno dall'altro e i più citati coprivano tutto. Ora il raggio
massimo va da circa 7 a 18 pixel secondo la distanza mediana tra un luogo e il più vicino a quello zoom, e si riduce se i pesi
sono quasi uguali. L'area segue il peso (tranne nei luoghi con relazioni, più sotto), quindi a uno stesso zoom i luoghi si confrontano; tra zoom diversi no. I
meno citati sono disegnati sopra, con un bordo chiaro, e il clic ha qualche pixel di tolleranza.

**Sulla mappa di Esplora** (accanto al grafo, o nella vista mappa) i legami persona–luogo si mostrano per tipo:

- sopra la mappa una **legenda** elenca i tipi: «citati insieme» (con l'unità scelta: frase, paragrafo, atto) e i
  tipi del vocabolario comune che hanno per oggetto un luogo, più le presenze dei Regesta Imperii. Ogni tipo ha il
  suo colore e il numero di coppie persona–luogo nell'ambito, e si accende o si spegne con un clic. Un tipo senza
  coppie resta visibile ma spento. I tipi accesi stanno nell'indirizzo (`tipiluogo=`), solo se non sono tutti;
- sotto la legenda è **scritto il significato** di ogni tipo acceso (REQ-UI-15). Il significato è dichiarato nel
  vocabolario (`rfm/config/relazioni.json`, campo `significato`), non nel codice dell'interfaccia; la presenza dei
  Regesta è segnata come dato esterno;
- ogni luogo ha **sempre** il colore del legame acceso **che dice di più** (REQ-ANA-37), nell'ordine presenza, ufficio,
  signoria, possesso, origine, poi gli altri tipi dichiarati, infine la co-presenza. Prima i colori comparivano solo dopo aver scelto
  una persona, e senza scelta tutti i luoghi erano blu. «Citati insieme» ha ora il blu dei luoghi, perché sono quasi tutti;
  gli altri tipi, pochi, hanno tinte lontane dal blu e stanno sopra. Li distingue il colore, non la grandezza:
  tra luoghi solo citati restano tutti piccoli, perché un luogo molto citato come la Sicilia, disegnato sopra, copriva i
  vicini; le menzioni si leggono nel suggerimento. Con le sole relazioni accese la grandezza segue il numero dei legami. In grigio i luoghi citati senza persone nella stessa
  unità, contati sotto la legenda. Scelta una persona, si accendono solo i suoi luoghi. Il suggerimento sul luogo e il
  pannello elencano tutti i tipi, con il numero di attestazioni;
- un clic sullo sfondo della mappa toglie la scelta, come nel grafo;
- scelto un luogo, nel grafo restano accese le persone legate con i tipi accesi, e il pannello le elenca con i loro
  tipi, anche quando non sono disegnate nel grafo (il nome arriva con la risposta);
- un luogo legato solo da un ufficio, una signoria, un possesso, un'origine o una presenza entra sulla mappa anche se nessuno lo
  cita insieme a una persona;
- le note della mappa (il pulsante «i» sotto lo zoom) dicono che cosa resta fuori: i luoghi legati senza coordinate, e i legami trovati dal modulo delle
  relazioni che aspettano ancora una revisione, con un pulsante per includere le menzioni inferite;
- la **lettura** della domanda «Luoghi» dice quali tipi ci sono oltre alla citazione, e la **scheda esportata** elenca
  i tipi accesi con il loro significato.

**Rete tra luoghi** (REQ-ANA-04, `frontend/src/rete-luoghi.ts`). Il pulsante «Rete tra luoghi», nel riquadro della mappa,
unisce con una linea i luoghi che hanno persone in comune. All'inizio è spenta; accesa, resta nell'indirizzo
(`reteluoghi=auto`, o il numero scelto).

- Il legame è la proiezione della rete a due modi: due luoghi sono uniti se le **stesse persone** sono legate a entrambi, con i
  tipi di legame accesi e gli stessi filtri della mappa. Non dice che tra i luoghi ci fosse una strada, un viaggio o un
  rapporto, e questo è scritto nel riquadro, nella selezione e nella scheda esportata.
- Il peso conta le **persone diverse**, non i passi: chi è citato spesso non pesa più degli altri.
- La proiezione unisce tra loro tutti i luoghi di una persona. Sul portale intero, il 23 dicembre 2026, 445 luoghi e 407
  persone danno 17.907 coppie, e 13.248 poggiano su una persona sola; Manfredi, legato a 152 luoghi, da solo ne tocca 11.476. Per
  questo si parte da almeno due persone in comune e la **soglia automatica** sale finché restano al massimo 100 legami (sul
  portale intero: 10 persone, 90 legami). Il numero si cambia nel riquadro aperto, dove è scritto anche quanti legami si vedono su
  quanti; a riquadro chiuso resta solo il numero («≥ 10»), perché la mappa sia libera, e un clic lo apre. Oltre 1.500 si disegnano solo i più forti, e lo si dice. I due limiti sono scelte nostre di leggibilità, non
  valori dalla letteratura.
- Una soglia alta favorisce i luoghi molto citati e le regioni. Per un luogo minore si **sceglie il luogo**: restano i suoi
  legami, tutti se sono al massimo 100, e il pannello elenca i più forti. Scelta una persona, restano i legami tra i suoi luoghi.
- Un clic su una **linea** dice chi unisce i due luoghi, da chi è legato a meno luoghi (il cui legame dice di più), e
  accende quelle persone nel grafo.
- Le linee sono grigie e in trasparenza (opacità tra 10 e 25%), sotto i cerchi, più tenui quando sono molte; quella scelta è scura. Una regione è un punto come una città, e due
  luoghi con le stesse coordinate non hanno una linea visibile: il loro legame si legge nel pannello.

**Quanto tarda la risposta** (REQ-ANA-22). Misurata il 23 dicembre 2026 sulla rete intera del portale (785 persone, 1.036 legami,
445 luoghi), dal rilascio del tasto o del dito al fotogramma in cui grafo e mappa sono tutt'e due aggiornati. Mediana, e tra
parentesi il valore sotto cui sta il 95% delle prove, in millisecondi, con 12 prove per riga:

| | prima | ora |
|---|---|---|
| computer, persona scelta nel grafo | 74 (136) | 46 (109) |
| computer, luogo scelto sulla mappa | 54 (81) | 35 (78) |
| telefono simulato, persona scelta nel grafo | 256 (376) | 178 (277) |
| telefono simulato, luogo scelto sulla mappa | 266 (345) | 169 (223) |

Con le menzioni inferite la rete è più grande: la persona scelta passa da 238 a 88 ms sul computer e da 455 a 252 ms sul
telefono, il luogo da 78 a 68 e da 315 a 236 (8 prove per riga).

- Sul **computer** il decimo di secondo è rispettato, tranne qualche prova. Sul **telefono** no: la risposta è più veloce di circa un
  terzo ma resta sopra. Il telefono è simulato, con il processore rallentato di quattro volte e senza scheda grafica: un tocco che
  non fa nulla vi costa già 37 ms, e le tele le disegna il processore. Su un telefono vero, provato da
  chi usa il portale il 24 dicembre 2026, la risposta è risultata molto veloce: è un giudizio d'uso, non una misura.
- Il tempo andava in lavoro ripetuto a ogni clic: il formato dei numeri rifatto per ogni luogo, i 445 cerchi della mappa
  ricostruiti, le distanze tra tutti i luoghi, le coste ridisegnate, la rete rielaborata due volte. Ora i cerchi cambiano colore e
  ordine senza essere rifatti, i suggerimenti si scrivono quando si aprono, e sul telefono prima si accendono le due viste
  e poi si scorre alla scheda.
- **Periodo, fonti e gli altri filtri** chiedono una rete nuova al server, e il decimo di secondo non vale per loro: la vista dice che si
  sta aggiornando. Non sono compresi nella misura.
- Si ripete con `frontend/scripts/misura-collegamento.mjs`, che legge i dati di un portale senza modificarli; `--radice` misura
  un'altra copia dell'interfaccia sugli stessi dati, per il confronto.

**Che cosa entra.** I legami hanno lo stesso ambito di Esplora: fonti, periodo, vista personale, schede escluse,
schede ricondotte. Le relazioni dei passi seguono la regola delle reti: le inferenze del modulo non ancora riviste
restano fuori, se non si chiedono (REQ-RET-03). Le presenze dei Regesta Imperii entrano come nella scheda del
sovrano: non rifiutate, collegate a un luogo del portale, e solo per i sovrani citati nelle fonti scelte; il periodo
le filtra per data. Valgono gli avvisi del modulo sulla licenza dei dati di Müller-Crepon e coautori
(`docs/regesta-imperii.md`).

**Possesso e presenza dalle fonti** (dal 25 dicembre 2026). Il modulo delle relazioni assegna anche `possesso-di` e
`presenza-in`, con regole e misure in `docs/relazioni-dalle-fonti.md`. Sulla mappa la presenza letta nel passo e quella dei
Regesta Imperii restano due voci distinte, perché la seconda è un dato esterno. Il sovrano in nome del quale l'atto è scritto
non riceve una presenza dal luogo di emissione: la riceve chi dà l'atto («per manus»), con certezza media.

**Che cosa manca.** I percorsi sulla mappa (REQ-ANA-24) e la rete a due modi con
le sue misure (REQ-ANA-23) sono previsti.

**API.** `GET /api/esplora/` restituisce `legami_luoghi`: `tipi` (codice, etichetta, significato, origine,
coppie), `legami` (`[persona, luogo, tipo, attestazioni, convalidate, prove]`, al massimo 20.000, con le prove
`f…` fattoidi ed `e…` dati esterni), `luoghi` con coordinate, `persone` (nomi), `senza_coordinate` e `fuori`.
Codice: `backend/apps/networks/luoghi.py`; nell'interfaccia `frontend/src/esplora.ts` (`luoghiPerTipo`,
`personePerTipo`, `tipoPrincipale`) ed `EsploraView.vue`. Test: `backend/tests/integration/test_luoghi_esplora.py`,
`frontend/tests/esplora.test.ts`, `frontend/tests/rete-luoghi.test.ts` e `frontend/tests/viste.test.ts`.

## Riferimenti

Letti per intero: Borgatti e Everett 1997 (copia d'autore), Wang Baldonado et al. 2000 (copia d'autore), Roberts
2007 (copia nel deposito dell'Università del Kent), Schöttler et al. 2021 (preprint arXiv 2101.06322); Preiser-Kapeller
2012 era già stato letto per `docs/domande-reti-storiche.md`. I DOI sono verificati.

- Borgatti S. P., Everett M. G. (1997), Network analysis of 2-mode data, *Social Networks* 19(3), 243–269,
  [doi:10.1016/S0378-8733(96)00301-2](https://doi.org/10.1016/S0378-8733%2896%2900301-2).
- Preiser-Kapeller J. (2012), Networks of border zones: multiplex relations of power, religion and economy in
  South-Eastern Europe, 1250–1453 AD, in *Revive the Past*, 381–393,
  [doi:10.1017/9789048516865.044](https://doi.org/10.1017/9789048516865.044).
- Roberts J. C. (2007), State of the art: coordinated & multiple views in exploratory visualization, *Fifth
  International Conference on Coordinated and Multiple Views in Exploratory Visualization (CMV 2007)*, IEEE, 61–71,
  [doi:10.1109/CMV.2007.20](https://doi.org/10.1109/CMV.2007.20).
- Schöttler S., Yang Y., Pfister H., Bach B. (2021), Visualizing and interacting with geospatial networks: a survey and
  design space, *Computer Graphics Forum* 40(6), 5–33, [doi:10.1111/cgf.14198](https://doi.org/10.1111/cgf.14198).
- Wang Baldonado M. Q., Woodruff A., Kuchinsky A. (2000), Guidelines for using multiple views in information
  visualization, *Proceedings of the Working Conference on Advanced Visual Interfaces (AVI 2000)*, 110–119,
  [doi:10.1145/345513.345271](https://doi.org/10.1145/345513.345271).
