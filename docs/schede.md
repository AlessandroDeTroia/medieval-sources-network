# Schede di persone, luoghi e gruppi

Requisiti: REQ-AGG-11 (pulizia notturna), REQ-UI-24 (elenco a carte con faccette), REQ-UI-25 (scheda come profilo), REQ-UI-38 (schede senza menzioni a
parte, accesso e caricamento).
Richiesta di Alessandro De Troia del 14 dicembre 2026: ripensare la pagina delle schede e la scheda singola, con
icone, in stile social, per una consultazione rapida ed efficace.

## Che cosa conta

**Solo le versioni delle fonti in uso.** Conta l'ultima versione di ogni fonte, oppure quella fissata da un
amministratore (REQ-AGG-08). Una fonte importata due volte non raddoppia le menzioni.

**Le varianti ricondotte contano nella scheda principale.** Una variante ricondotta a un'altra scheda non compare
nell'elenco. Le sue menzioni e i suoi passi contano nella scheda principale. Si trova con il filtro «varianti
ricondotte», e la sua pagina rimanda alla scheda principale.

**Gli anni vengono dalle date proprie dei documenti.** Le date ereditate dalla fonte o dalla raccolta non entrano,
come nei controlli. Un atto datato a più anni pesa per la sua parte in ciascun anno.

**L'elenco parte dalle schede citate.** Una scheda che nessuna fonte in uso cita non compare: né lei né le sue varianti
hanno menzioni nelle versioni in uso. Restano così schede nella base in questi casi:
- la fonte è stata cancellata dal pannello di amministrazione di Django, che non tocca le schede («Elimina» in Fonti e
  corpus toglie invece quelle rimaste senza menzioni, salvo quelle su cui qualcuno ha lavorato);
- una versione più recente della fonte non le cita più;
- l'edizione le elenca nell'indice dei nomi senza marcarle nel testo.

Il filtro «senza menzioni» le conta e le mostra; la loro pagina dice perché mancano dall'elenco.
Tornano da sé se una versione in uso le cita. Le schede citate solo in fonti scollegate restano del tutto nascoste finché
la fonte non si ricollega (REQ-AGG-09). Una variante senza menzioni proprie resta tra le «varianti ricondotte».

## La pulizia notturna

Richiesta del 23 dicembre 2026 (REQ-AGG-11). Ogni notte alle 5:07, dopo l'aggiornamento delle fonti e i controlli, il
portale elimina le schede che **nessuna versione di nessuna fonte** cita e su cui nessuno ha lavorato: quelle rimaste da
una fonte cancellata e quelle che un'edizione elenca nell'indice senza marcarle nel testo.

**Restano, anche senza menzioni nelle fonti in uso:**

| Scheda | Perché |
|---|---|
| citata in una versione superata, in quarantena o rifiutata | eliminandola sparirebbero quelle menzioni, e non si potrebbe tornare a quella versione com'era |
| citata in una fonte scollegata | torna quando la fonte si ricollega |
| con relazioni o eventi, o luogo di redazione di un documento | un'altra parte della base la indica |
| rivista, corretta, con storia o esclusa con un motivo | lavoro umano |
| con decisioni personali, proposte (anche rifiutate), regole di corrispondenza, appartenenze | lavoro umano |
| con dati esterni (Wikidata, Regesta Imperii) | come per «Elimina» in Fonti e corpus |
| in un'anomalia dell'intera base decisa o segnalata da qualcuno, o al centro di una rete salvata | lavoro umano |
| unita a una scheda che resta, o che ne ha una unita che resta | un gruppo di schede unite resta o si elimina intero |

Per questo il filtro «senza menzioni», che guarda solo le versioni in uso, può contare ancora delle schede dopo la pulizia.

**Sicurezza.**
- Se un'importazione, un arricchimento, i controlli o un altro lavoro sui dati è in corso, la pulizia salta e riprova la
  notte dopo.
- Tutto avviene in una transazione. Se qualcosa è stato eliminato, i controlli dell'intera base si rifanno subito.
- L'esito è nelle Attività; gli amministratori ricevono una notifica solo se qualcosa è stato eliminato.
- Ogni scheda eliminata si conserva con attributi, coordinate, identificativi e forme: `/admin/`, «Schede eliminate».

**Numeri delle schede.** Un numero eliminato non passa mai a un'altra scheda: chi lo chiede, anche dall'API pubblica, riceve
404. Se un'edizione reimportata o rielaborata cita di nuovo quella voce, nasce una scheda con un numero nuovo. Le voci del
solo indice rinascono a ogni nuova versione e la pulizia successiva le toglie di nuovo.

**Effetto sul modulo «Nomi e date non marcati».** Il modulo cerca nel testo i nomi delle schede esistenti: dopo la pulizia
non trova più quelli delle voci del solo indice. Per cercarli va avviato prima della notte, dopo l'importazione: le schede
a cui trova una menzione restano.

```sh
docker compose exec web python manage.py pulisci_schede --prova           # che cosa eliminerebbe, senza toccare nulla
docker compose exec web python manage.py pulisci_schede                   # subito, senza aspettare la notte
docker compose exec web python manage.py pulisci_schede --ripristina 1234 # la rimette con lo stesso numero
```

Una scheda ripristinata non viene più eliminata. L'ora si cambia con `MSN_PULIZIA_SCHEDE_ORA` (5); `MSN_PULIZIA_SCHEDE=False`
spegne la pulizia. Codice: `backend/apps/prosopography/pulizia.py`.

## L'elenco

Il disegno segue due criteri:
- ogni carta deve dire abbastanza per decidere se aprirla, senza aprirla
  ([Pirolli e Card 1999](https://doi.org/10.1037/0033-295X.106.4.643));
- i filtri sono faccette con i conteggi, così non si finisce in un elenco vuoto
  ([Yee et al. 2003](https://doi.org/10.1145/642611.642681)).

**Ricerca.** Trova il nome preferito e anche le forme lette nelle fonti: con «Maynfredus» si trova Manfredi.

**Tipo.** Tutte, persone, luoghi o gruppi, ciascuno con il suo conteggio.

**Faccette.** Ogni faccetta si conta con gli altri filtri attivi:
- da rivedere, riviste, escluse dalle reti, varianti ricondotte;
- identificate o non identificate (un archivio di autorità; le chiavi della fonte non contano);
- senza menzioni (compare solo se ce ne sono);
- fonte.

**Ordine.** Più citate prima (predefinito) o alfabetico, con due icone.

**Carta.** Ogni carta mostra:
- l'iniziale, colorata per tipo, con l'icona del tipo;
- il nome;
- le menzioni e gli anni;
- le prime due fonti;
- l'identificazione, con le sigle degli archivi (WD, NS, GN…): ognuna apre la pagina dell'archivio in una nuova finestra;
- il segno «da rivedere», «esclusa dalle reti» o «variante ricondotta».

Tutta la carta apre la scheda. L'icona della rete apre Esplora intorno alla persona.

**Elenco.** Si allunga con «Mostra altre», 50 alla volta. Ricerca, filtri e ordine stanno nell'indirizzo.

## La scheda

La pagina segue il modello a fattoidi della prosopografia
([Bradley e Short 2005](https://doi.org/10.1093/llc/fqi022);
[Pasin e Bradley 2015](https://doi.org/10.1093/llc/fqt037)). Ogni cosa che si dice della persona è l'affermazione di
un passo di una fonte: la pagina mostra conteggi di passi, non giudizi, e ogni voce porta al testo.

**Testata.** Contiene:
- iniziale, nome e tipo;
- identificata o no, da rivedere o rivista, esclusa dalle reti;
- le sigle degli archivi con il codice (per esempio «WD Q468653»), da cui si apre la pagina dell'archivio;
- le altre forme del nome lette nelle fonti: un clic mostra le menzioni con quella forma.

Le azioni sono icone con suggerimento:
- **Rete** in Esplora (solo persone non escluse);
- copia della citazione: nome, scheda, portale, curatore, indirizzo, data di consultazione;
- copia dell'indirizzo.

**Quattro numeri.** Menzioni (con le inferite), fonti, anni (con le menzioni senza data), schede citate con questa.

**Schede della pagina.** Si scelgono con il mouse o con le frecce, Home e Fine; quella aperta sta nell'indirizzo
(`?vista=`).

- **Panoramica.** Contiene:
  - per una persona la linea del tempo (sotto); per luoghi e gruppi le menzioni per anno;
  - menzioni per fonte: un clic filtra le menzioni;
  - persone, luoghi e gruppi «citati con», cioè nominati negli stessi passi, con il numero di passi in comune. Accanto
    si dice che non vuol dire che si conoscessero, come in Esplora;
  - le prime relazioni;
  - titoli e uffici letti nei passi senza un luogo, con documenti e anni ([titoli-e-ruoli.md](titoli-e-ruoli.md));
  - gli attributi della scheda, senza i campi interni.
- **Menzioni.** La forma è evidenziata nel suo passo: la parola chiave nel contesto
  ([Luhn 1960](https://doi.org/10.1002/asi.5090110403)). Ogni menzione mostra:
  - la fonte e il documento, con l'anno;
  - la provenienza (testo, curatore, inferenza);
  - il rimando al passo nel Lettore.

  Le menzioni si filtrano per fonte e per forma. Chi ha un account può aggiungere le schede che ha ricondotto a questa.
- **Relazioni.** Sono raggruppate per categoria (parentela, uffici e signorie, origine). Per ciascuna ci sono la lettura
  dal lato della scheda («fratello di», «castellano di», o il loro inverso), lo stato di verifica, la stella delle
  inferenze e il rimando al passo. Sotto, gli atti a cui la persona partecipa, con il ruolo.
  In alto, le appartenenze ai gruppi (o i membri, per un gruppo) e gli eventi, scritti da uno studioso
  ([gruppi-ed-eventi.md](gruppi-ed-eventi.md)).
- **Archivi esterni.** In alto tutti gli identificatori con i collegamenti e le chiavi della fonte; sotto, affiancati, i dati di
  Wikidata, del Norman Sicily Project e i luoghi proposti da GeoNames; poi le presenze dai Regesta Imperii.
- **Decisioni.** «Che cosa puoi fare qui» e le decisioni personali sulla scheda (unire, separare, escludere, proporre).

## Linea del tempo di una persona (REQ-UI-11)

In cima alla panoramica, sulla stessa scala di anni: le menzioni datate delle fonti e, sotto, una riga per ogni data, carica
o evento degli archivi esterni.

**Le provenienze restano distinte.**

| Segno | Che cos'è |
|---|---|
| colonna piena | menzione nella fonte: dal testo, dal curatore o da uno studioso |
| colonna più chiara, a trama | menzione inferita da un modulo o dalla fonte |
| barra grigia, con il nome dell'archivio | dato di Wikidata o del Norman Sicily Project, che non viene da un passo |
| fascia dietro alle barre | la vita, secondo l'archivio che vale ([gerarchia-archivi.md](gerarchia-archivi.md)) |

- Le menzioni seguono le date proprie dei documenti, mai quelle ereditate ([date-ereditate.md](date-ereditate.md)). Un atto
  datato a più anni pesa per la sua parte. Le menzioni rifiutate non contano.
- Una data imprecisa occupa tutti i suoi anni con una trama più chiara, che si legge come «meno certo»
  ([MacEachren et al. 2012](https://doi.org/10.1109/TVCG.2012.279)). Dove l'archivio non dice l'inizio o la fine, la barra
  sfuma.
- Cariche ed eventi senza data sono elencati sotto la linea.
- Lo stesso fatto letto da due proprietà di Wikidata compare una volta. Oltre le dieci righe si apre «Mostra tutte».
- Le menzioni si leggono anche in tabella, anno per anno. Se nessuna è in un documento datato, la loro riga non compare e
  lo dice la nota in fondo.
- Ogni voce comincia dagli anni, in colonna, poi il nome, l'archivio e se è una proposta o è stata accettata.
- Dove la scheda è larga almeno 960 px, le voci stanno a sinistra e le barre a destra. In un riquadro più stretto (telefono,
  finestra a metà schermo) ogni voce ha la barra subito sotto, su una corsia sua con la vita e gli anni come sfondo, e gli
  anni si leggono in cima e in fondo. Conta la larghezza della scheda, non quella della finestra.

**Le incoerenze** hanno un triangolo sulla linea e una spiegazione sotto, con i primi cinque documenti da aprire:

| Incoerenza | Regola |
|---|---|
| menzione dopo la morte o prima della nascita | la stessa dei controlli (REQ-VAL-G7): un anno di margine dopo la morte; chi è detto «quondam» o «bone memorie» non conta |
| carica o evento fuori dalla vita | comincia più di un anno dopo la morte o finisce prima della nascita: può essere un fatto postumo |
| date di vita impossibili | nascita dopo la morte, o più di cento anni di vita; se la nascita segue la morte, le altre regole non si applicano |
| archivi discordi | nemmeno un anno in comune su nascita, morte o attività |

La linea segnala e non corregge: può sbagliare l'identificazione, la data del documento o l'archivio.

**Chi vede che cosa.** Con il portale riservato un visitatore vede le date e solo le cariche e gli eventi accettati da un amministratore, come
in «Archivi esterni»; restano visibili quelli fuori dalla vita, che non diventano proposte. Chi ha un account vede anche le
proposte, con il loro segno. I dati rifiutati non compaiono.

Il riquadro «Cariche ed eventi» compare solo se il server non dà la linea: le stesse voci sono già lì.

Codice: `backend/apps/prosopography/linea.py`, `frontend/src/linea.ts`, `frontend/src/components/LineaVita.vue`.

## Identificatori (REQ-UI-47)

| Sigla | Archivio |
|---|---|
| WD | Wikidata |
| NS | Norman Sicily Project |
| GN | GeoNames |
| PL | Pleiades |
| VIAF | VIAF |
| GND | Gemeinsame Normdatei |

- Il codice del Norman Sicily Project non è copiato tra gli identificativi: si ricava dai dati che il modulo ha già letto
  (`norman-sicily.md`). Compare quindi subito, senza rilanciare il modulo, e segue la rilettura.
- Porta la certezza dell'identificativo Wikidata da cui passa il riconoscimento. Se quello è messo da parte, non compare.
- Una persona di cui il progetto non dà nessun dato non lascia traccia e non ha la sigla: 5 su 1.062 nel file del 23
  dicembre 2026.
- Gli identificativi messi da parte dalla validazione non hanno la sigla; si leggono in «Archivi esterni».
- La sigla compare nella scheda che porta l'identificativo: quello di una variante ricondotta resta nella variante.

Codice: `identificativi()` in `frontend/src/etichette.ts` e in `backend/apps/prosopography/normansicily.py`,
`frontend/src/components/SigleArchivi.vue`.

## Cambiare il tipo di una scheda

Capita che l'importazione marchi un toponimo come persona, o un gruppo («milites Lucerie») come luogo. Un
amministratore corregge il tipo dalla testata della scheda, con **Cambia tipo** (REQ-MOD-12): persona, luogo, gruppo, in
ogni verso. Come per la correzione delle unioni, serve il motivo.

- Il cambio passa alle varianti ricondotte alla scheda. Una variante non si cambia da sola: si cambia la principale.
- Resta nella storia della scheda (`attrs.storia`, voce `cambia-tipo`, con tipo di prima, tipo nuovo, motivo, data e
  amministratore). Per tornare indietro si rifà il cambio.
- Le menzioni restano quelle che sono. Cambiano le reti di Esplora (i nodi sono per tipo), le faccette e la mappa.
- Una nuova versione della fonte non rimette il tipo di prima: la scheda si ritrova per chiave, non per tipo.
- Il cambio è rifiutato se la scheda ha appartenenze che col nuovo tipo non avrebbero senso (per esempio una persona
  membro di un gruppo che diventa luogo). Prima si ritirano le appartenenze.
- Dopo il cambio la pagina dice che cosa conviene guardare:
  - decisioni personali di «unisci» e proposte in attesa che metterebbero insieme schede di tipo diverso;
  - un luogo senza coordinate, che compare sulla mappa quando lo si georeferenzia;
  - coordinate rimaste su una scheda che non è più un luogo.

API: `POST /api/entita/<id>/tipo/` con `{tipo, motivo}`, solo amministratori. Risponde con la scheda e `avvisi`.
Codice: `backend/apps/prosopography/tipo.py`, `frontend/src/components/CambiaTipo.vue`.

## Velocità su basi grandi

Ordinare l'elenco per numero di menzioni vuol dire contare le menzioni di tutte le schede, e le faccette contano
tutte le schede per tipo, stato, identificazione e fonte. Su una base grande questo costa. Per questo i conteggi,
l'ordine di ogni combinazione di filtri, le faccette, i riassunti di ogni pagina e la parte del profilo che viene dalle
menzioni stanno nella cache condivisa (REQ-NF-06, la stessa di Esplora, `apps/networks/cache.py`). Valgono finché i
dati non cambiano. Ogni modifica a schede, identificativi, fonti, versioni, documenti o menzioni fa salire la
generazione della cache, che così si rifà. Lo fanno anche le scritture in blocco dell'importazione e delle regole di
coreferenza, che i segnali di Django non vedono. Le relazioni del profilo, che si decidono una per una nella
revisione, si leggono ogni volta.

**Un indice solo (REQ-UI-38).** Per ogni scheda si tengono in cache tipo, stato, identificazione, numero di menzioni e
fonti. Ogni combinazione di filtri, le faccette e l'ordine si ricavano da lì, senza ricontare le menzioni. Se elenco e faccette arrivano insieme a cache vuota, il conto lo fa uno solo
e l'altro lo aspetta. Le schede hanno una generazione della cache loro: decidere una relazione o leggere un dato da
Wikidata non la fa salire.

**Le versioni in uso si scelgono leggendo solo gli id.** Prima ogni richiesta, anche con tutto in cache, rileggeva
diagnosi, indicatori, metadati e confronto di tutte le versioni di tutte le fonti per sapere quali contano.

L'interfaccia chiede elenco e faccette insieme, e mostra ciascuno appena arriva: i conteggi non aspettano l'elenco.
Anche il numero delle schede in alto viene da chi risponde per primo, perché la somma delle faccette per tipo conta le
stesse schede dell'elenco. Finché i conteggi di una nuova ricerca non arrivano, quelli di prima restano attenuati.
Scorrendo le pagine non richiede le faccette. Se una ricerca è superata da un'altra, la sua risposta, se arriva tardi,
non sovrascrive quella nuova.

**Accesso e caricamento (REQ-UI-38).**
- Tornando da una scheda all'elenco si ritrovano ricerca, filtri, schede già aperte con «Mostra altre» e punto della
  pagina. L'elenco si mostra subito e intanto si rilegge («aggiorno»). Vale finché la pagina resta aperta.
- Aprendo una scheda dall'elenco, nome, tipo e segni ci sono subito. Scheda e riassunto si chiedono insieme. Le menzioni
  si chiedono solo quando si apre la loro sezione.
- Ogni attesa si vede dove si aspetta (REQ-UI-37): nel campo di ricerca, nel menu delle fonti, sull'elenco, su «Mostra
  altre», al posto dei numeri della scheda, sulle menzioni.

**Fonti disattivate (REQ-AGG-09).** Le schede citate solo in fonti disattivate non si mostrano. Prima ogni conteggio
delle faccette lo verificava con due sottoquery su tutte le schede: con una sola fonte spenta le faccette passavano da
0,16 a 4,2 s a freddo. Ora l'insieme delle schede da nascondere si calcola una volta, dai conteggi delle menzioni già in
cache, e resta nella cache con loro. Sulla stessa base, con una fonte spenta, l'elenco scende da 0,55 a 0,07 s e le
faccette da 4,2 a 0,2 s; con 10.000 schede da nascondere le faccette costano 0,6 s.

Misure su una base sintetica di 43.000 schede e 497.000 menzioni (PostgreSQL 16, stessa macchina, client di prova di
Django):

| Richiesta | Prima | Dopo, a freddo | Dopo, in cache |
|---|---|---|---|
| elenco, prima pagina | 876 ms | 440–460 ms | 11 ms |
| faccette | 2.821 ms (prima volta), 360 ms | 180–220 ms | 3 ms |
| elenco, pagina 50 | 465 ms | 36–41 ms | 11 ms |
| elenco, solo persone | 539 ms | 55–245 ms | 10 ms |
| profilo della scheda più citata | 447 ms | 320–410 ms | 9 ms |

Misure del 22 dicembre 2026, prima e dopo REQ-UI-38, su una base sintetica di 54.000 schede, 1.575.000 menzioni e 60
fonti con 3 versioni ciascuna, con diagnosi di circa 100 KB per versione (stesso metodo; millisecondi):

| Richiesta | Prima, a freddo | Dopo, a freddo | Prima, in cache | Dopo, in cache |
|---|---|---|---|---|
| elenco, prima pagina (a freddo prepara l'indice) | 1.524 | 2.382 | 476 | 41 |
| faccette | 1.644 | 176 | 454 | 5 |
| elenco, seconda pagina | 682 | 240 | 459 | 42 |
| faccette di una ricerca | 848 | 64 | 440 | 5 |
| elenco, solo persone | 954 | 411 | 447 | 40 |
| scheda più citata: dati | 500 | 153 | 511 | 149 |
| scheda più citata: riassunto | 1.519 | 987 | 444 | 15 |
| scheda più citata: menzioni | 666 | 190 | 649 | 196 |

A freddo vuol dire subito dopo una modifica dei dati: chi apre l'elenco per primo prepara l'indice che serve a tutti.

### Mentre si importa o si rilegge (REQ-NF-20)

Le misure qui sopra valgono a base ferma. Durante un'importazione, una rilettura o i controlli le schede si scrivono di
continuo, e ogni scrittura faceva buttare via l'indice: chi apriva l'elenco o toccava un filtro faceva ricontare ogni volta
tutte le menzioni. Ora:

- **I conti sono per versione.** Quante volte e in che anni una versione cita ogni scheda si conta una volta e resta in
  cache 30 giorni. Si riconta solo la versione di cui cambiano menzioni o documenti. Cambiare una scheda, un identificativo
  o un'altra fonte non tocca i conti.
- **Prepara chi scrive, non chi legge.** Un compito della coda o un comando calcola l'elenco nuovo e solo dopo lo mette al
  posto di quello di prima, al più ogni 30 secondi e quando il compito finisce. Intanto chi legge trova pronto quello di
  prima. Se il lavoro si interrompe, dopo due minuti ci pensa chi apre la pagina. Ciò che si cambia dal portale si vede
  sempre subito.
- **La ricerca è in memoria.** Nomi e forme di tutte le schede stanno in cache e si scorrono lì.

Misure del 23 dicembre 2026 sulla stessa base sintetica (54.000 schede, 1.575.000 menzioni), con Redis, tre processi web e
un programma che intanto salva circa 40 schede al secondo. Ogni apertura chiede insieme elenco e conteggi, cambiando filtro
o ricerca:

| | Prima | Dopo |
|---|---|---|
| tempo mediano | 6.906 ms | 73 ms |
| il più lento | 7.272 ms | 513 ms |
| dopo una modifica fatta dal portale | circa 2.300 ms | circa 700 ms |

La prima apertura in assoluto, a cache vuota, conta ancora tutto: 3,8 s sulla stessa base. Succede dopo
l'installazione di questa modifica o se si svuota la cache.

**Misurare sul server.** Il comando legge soltanto, e dura una decina di secondi più il tempo dei conti:

```bash
docker compose exec web python manage.py misura_schede
```

Dice quanto pesano le tabelle, la memoria data a PostgreSQL, i lavori in corso, se l'indice è pronto, quanto costa ogni passo
da capo e con la cache, e quante volte l'elenco è stato rifatto mentre misurava.

## API

- `GET /api/entita/`, filtri:
  - `q`: nome o forma;
  - `kind`;
  - `stato`: `rivista`, `non-rivista`, `esclusa`, `ricondotta` oppure `tutte`;
  - `identificata`: `si` o `no`;
  - `menzioni`: `con` o `senza` (se manca, tutte);
  - `fonte`;
  - `ordine`: `menzioni` o `nome`;
  - `page`.

  Ogni riga ha in più `mention_count` (versioni in uso), `fonti` e `anni`.
- `GET /api/entita/faccette/`: con gli stessi filtri, dà i conteggi per tipo, stato, identificazione, menzioni e fonte.
- `GET /api/entita/<id>/profilo/` dà:
  - menzioni (totale e inferite);
  - forme;
  - fonti;
  - anni;
  - persone, luoghi e gruppi negli stessi passi;
  - relazioni;
  - `titoli`, `atti` (i primi 50) e `atti_totale`.
- `GET /api/entita/<id>/linea/` dà la linea del tempo di una persona: vita, dati degli archivi esterni, menzioni per anno e
  provenienza, incoerenze.
- `GET /api/entita/<id>/menzioni/`: con `fonte`, `forma`, `vista=personale`. Con `versioni=tutte` dà anche le versioni
  non in uso.

Codice:
- backend: `backend/apps/prosopography/schede.py`;
- interfaccia: `frontend/src/schede.ts`, `SchedeView.vue`, `SchedaView.vue`.

Per la versione dimostrativa l'interfaccia filtra e conta da sé su `entita.json`, con le stesse regole del server.
Ha i profili in `profili/<x>.json` e le linee del tempo in `linee/<x>.json`, divisi per l'ultima cifra esadecimale dell'identificativo.

## Che cosa manca

- Un modulo di arricchimento che suggerisca l'unione tra schede di persone e tra schede di luoghi (REQ-ARR-27,
  richiesto il 14 dicembre). Oggi i doppioni candidati sono anomalie della revisione (`docs/abbinamento.md`). Il modulo
  li porterà nel pannello degli arricchimenti e nella scheda, come «possibili doppioni» da proporre e decidere.
- Le relazioni come livelli del grafo e la mappa dei luoghi nella scheda di un luogo.
