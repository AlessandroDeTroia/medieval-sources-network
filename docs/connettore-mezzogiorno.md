# Connettore «Mezzogiorno medievale»

**Medieval Sources Network – ideazione, progettazione e sviluppo: Alessandro De Troia**
(ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)). Codice AGPL-3.0-or-later.

Le fonti restano dei loro curatori: R. Delle Donne (a cura di), *Mezzogiorno medievale. Un sistema
informativo digitale per la gestione e l'analisi della documentazione superstite*, FedOAPress 2026,
[doi:10.6093/978-88-6887-470-4](https://doi.org/10.6093/978-88-6887-470-4); codifica CC BY-NC-SA 4.0.

## Come il portale espone i TEI

La pagina [download](https://mezzogiornomedievale.unina.it/download/) elenca 176 edizioni (Registri
della Cancelleria angioina ricostruiti, Fascicoli, Fonti aragonesi, codici diplomatici, Caetani,
Del Giudice, Sthamer, MGH, Huillard-Bréholles…). Ogni edizione è un archivio `tei_<sigla>.zip` con
**un file TEI P5 per documento** (`<sigla>/<sigla>-<…>.xml`), accompagnato da un Turtle LOD. Gli
authority file sono a parte: `luoghi.xml` (660 luoghi in `standOff`, allineati a Wikidata, GeoNames
e Pleiades, con coordinate) e `persone.xml` (29 persone). I documenti puntano ai luoghi con
`@ref="../luoghi.xml#pl_…"`, cioè relativamente alla cartella del download.

Zenodo è raggiungibile; il portale cita il deposito [10.5281/zenodo.18047504](https://doi.org/10.5281/zenodo.18047504)
(Studium di Napoli in età sveva, edizione `st90`), che il connettore non usa per ora.

## Uso

Dal catalogo: `manage.py aggiorna_catalogo`, poi `manage.py aggiorna_fonte <sigla> [--segui]` (vedi
`docs/installazione.md`, «Importare una fonte»). Archivio e authority file si scaricano insieme.

Da file già scaricati:

```sh
python scripts/campione_mezzogiorno.py            # campione casuale con seme dichiarato in data/mezzogiorno/
cd backend
python manage.py importa_fonte mm-ra38 ../data/mezzogiorno/download/tei_ra38.zip \
    --titolo "Registri angioini XXXVIII" --portale "Mezzogiorno medievale" \
    --connettore mezzogiorno-medievale --tipo documentaria
python manage.py calcola_rete "Luoghi per documento" 1 --unita document --tipi place --inferenze
```

Il connettore accetta un archivio zip così come distribuito (impronta SHA-256 dello zip), una cartella
di file TEI (impronta dell'elenco ordinato dei file con le loro impronte) o un singolo file. Gli
authority file si cercano in `MSN_MEZZOGIORNO_AUTORITA` (predefinito `data/mezzogiorno/download/`) o
accanto alla fonte; le loro impronte sono registrate con la versione. I file scaricati restano in
`data/`, fuori da git.

## Mappatura dichiarativa

Tutto è in [`backend/rfm/config/mezzogiorno-medievale.json`](../backend/rfm/config/mezzogiorno-medievale.json):
cambiando la configurazione, senza toccare il codice, cambiano le regole di lettura.

| Elemento | Dove nella fonte | Nel portale |
| --- | --- | --- |
| Documento | un file TEI, `div[@type='document']` | `Document` con titolo, numero, tipologia, date, attributi |
| Testo | `head`, `dateline`, `p` del documento | `Segment` di livello paragrafo, testo mai modificato |
| Provenienza | `@ana` (`#prov-*`), ereditato dagli antenati | `Mention.provenance`; con più categorie si registra la più debole (inference > normalization > external > tradition > editorial > edition) |
| Responsabile | `@resp` risolto nei `respStmt` del documento | `Mention.resp` (es. «Mezzogiorno medievale – procedura di conversione») |
| Certezza | `@cert` (`unknown` vale `low`); se manca, `medium` per la marcatura automatica e `high` per il resto | `Mention.cert` |
| Certezza degli identificativi | `idno/@cert` in `luoghi.xml` e `persone.xml` | `ExternalId.cert`, solo dove la fonte la dichiara |
| Persone | `persName/@key`, o `@ref` verso `persone.xml` | entità *persona nel documento* (vedi sotto) |
| Persone e luoghi collegati dal curatore | `persName/@ref` e `placeName/@ref` diretti a Wikidata | un'entità per identificativo, con il nome dato dal curatore in `@key` (vedi «Collegamenti a Wikidata dei curatori») |
| Luoghi | `placeName/@ref` verso `luoghi.xml` | un'entità per voce del gazetteer, comune a tutte le edizioni, con Wikidata, GeoNames, Pleiades, coordinate |
| Data | `creation/date` (`@when`, `@notBefore`, `@notAfter`, `@from`, `@to`, `@cert`) | `date_not_before`/`date_not_after`/`date_cert`, precisione e provenienza negli attributi |
| Clausola | `seg[@type='datatio']`, `note[@type='dating'][@subtype='clausola']` | `attrs.clausola` con testo, data e intervallo |
| Luogo di redazione | `creation/placeName` | `attrs.luogo` → entità luogo |
| Tipologia | `textClass/keywords[@scheme='#tipologia']/term` e `div/@subtype` | `doc_type` (charta, notitia, tenor, regestum, item, inquisitio, computum) |
| Tradizione | `bibl[@type='originalRegister'|'lostRegister'|'tradition']`, `msDesc`, `listBibl[@type='resolution']`, `note[@type='tradition']` | `attrs.tradizione` |

### Scelte e loro fondamento

- **Le persone non si fondono per `@key`.** Le chiavi sono lessicali (`ioan`, `carl`, `ricard rugier de salern`):
  la stessa fonte dichiara che la marcatura delle persone viene «dal lessico dei nomi di battesimo ricavato dal
  corpus, senza identificazione». Una stessa chiave vale quindi come la stessa persona solo dentro lo stesso
  documento (record linkage nominale prudente: Winchester 1970; modello a factoid: Bradley e Short 2005,
  Pasin e Bradley 2015). L'opzione è dichiarata (`persons.identity`: `mention`, `document_key`, `corpus_key`).
- **I luoghi sono comuni al portale.** Una voce di `luoghi.xml` è la stessa entità in tutte le edizioni, e i QID
  Wikidata sono ricondotti alla forma `https://www.wikidata.org/wiki/Q…` usata da Textor, così lo stesso luogo si
  riconcilia anche tra portali (Grossner, Janowicz e Keßler 2016; Simon et al. 2016).
- **Le date sono intervalli.** «1292-01» diventa 1292-01-01/1292-01-31, «1041» l'anno intero; la precisione e la
  certezza della fonte restano registrate (TEI P5 §13.4 e cap. 21; ISO 8601-1:2019; EDTF 2019), base per
  l'assegnazione aoristica nelle analisi temporali (Ratcliffe 2000). I valori sono quelli della fonte (anno in
  stile moderno, calendario giuliano), senza conversioni.
- **Indizione.** Se la clausola cita l'indizione («quinte indictionis», «V ind.»), il connettore la confronta con
  quella della data normalizzata, nello stile dichiarato dall'edizione (bizantina dal 1° settembre, bedana dal
  24 settembre, romana: Cappelli 1930; Pratesi 1979).
- **Tipologia e tradizione** seguono le categorie della diplomatica (Brunner 1880 per charta e notitia;
  Bresslau 1912-1931; Pratesi 1979) così come le dichiara la fonte, senza riclassificare.
- **Controllo dei tipi.** Una `persName` che coincide con un nome o una forma attestata del gazetteer, con le
  varianti grafiche del latino medievale ricondotte (h, y/i, j/i, v/u, ae/e, ph/f, doppie: Stotz 1996-2004,
  vol. 3), diventa un'anomalia «marcatura di tipo sospetto» e resta fuori dalle reti finché non è rivista.
- **Rete per documento.** Nelle fonti documentarie l'unità di co-presenza è l'atto: la rete è la proiezione a
  una modalità della rete di affiliazione attori–documenti (Breiger 1974; Wasserman e Faust 1994, cap. 8).

Tutte le segnalazioni passano dalla politica delle decisioni (`rfm/config/policy.json`): l'importazione non si
blocca mai e ogni decisione predefinita è marcata «automatica, non rivista».

## Il campione del 1° dicembre 2026

Campionamento casuale semplice senza ripetizione con seme 20261201 (`scripts/campione_mezzogiorno.py`,
manifesto con URL e impronte in `data/mezzogiorno/campione.json`; Cochran 1977):

| Edizione | Documenti |
| --- | ---: |
| *I registri della Cancelleria angioina ricostruiti*, XXXVIII (1291-1292), ed. S. Palmieri — **intera** | 961 |
| *I registri…*, XL (1291-1292) | 5 |
| *Fonti aragonesi*, VIII (1440-1459) | 5 |
| *Fonti aragonesi*, XII (1367-1480) | 5 |

Il sorteggio non ha incluso codici diplomatici: la tipologia *charta* è coperta solo dai test.

### Date

- Registri XXXVIII: 538 documenti su 961 hanno una data normalizzata (56%): 504 al giorno, 34 al mese. Le date
  sono tutte proposte della procedura di conversione (`#prov-normalization #prov-inference`), certezza `high`
  412, `medium` 125, `low` 1. Senza data restano soprattutto notitiae (208 su 214) e regesti (81 su 104).
- Le date cadono tutte nell'arco del volume (settembre 1291 – agosto 1292, cioè la V indizione), con un solo
  documento fuori: **ra38-0-p2-477**, normalizzato a dicembre 1292 dalla clausola «anno Domini MCCLXXXXII, die
  decembris *sic* quinte indictionis, regnorum nostrorum anno septimo». L'indizione V e il 7° anno di regno di
  Carlo II indicano dicembre 1291; il «sic» dell'editore segnalava già l'incongruenza. Il controllo
  dell'indizione lo trova da solo: 412 documenti controllabili, una sola discordanza.
- Distribuzione: picco a luglio-agosto 1292 (246 documenti), con Brignoles (221) e Aix-en-Provence (210) come
  luoghi di redazione principali, poi Napoli (61): la cancelleria segue Carlo II in Provenza.

### Luoghi

- 112 luoghi del gazetteer, 110 con Wikidata, 98 con coordinate; i 14 senza coordinate sono regioni e
  circoscrizioni (Principato, Capitanata, Provenza, Terra di Bari…) e un «Aquis (non identificato)».
  Le coordinate sono plausibili (fuori dall'Europa solo Atene e Gerusalemme).
- 123 toponimi sono marcati senza `@ref` («Nucerie», «Misoni», «Brinhonie»…), e alcuni non sono toponimi:
  «Salvatoris» in «castri Salvatoris ad Mare», «Sanctum» in «Datum apud Sanctum Genesium», dove la
  `date` ha inglobato «Genesium».
- `luoghi.xml` assegna lo stesso QID (Q3650028) a «Valle di Crati» e «Terra Giordana»; tutte le 660 voci hanno un
  URI su un dominio segnaposto (`cancelleria-angioina.example`), che il connettore non importa.

### Errori di marcatura

- **Persone che sono luoghi**: 88 entità segnalate. Verificate a mano nel contesto: 85 errori veri
  («Provincie et Forchalquerii comes» 59 volte, «Napoli» 12, «mercatori de Luca» 7 e varianti, «de Gayeta»,
  «civitate Boyani», «Ottaviano», «la terra di Lucera») e 3 falsi positivi («Marino» due volte e il notaio
  «Lucam»): precisione 96,6%. Il richiamo non è misurato: sfuggono, per esempio, «Aquensis» (aggettivo, 48
  menzioni) e «Castri Ovi».
- 458 menzioni (10%) non hanno `@ana` né `@resp` propri: per lo più i luoghi dentro la clausola di datazione.
  La provenienza è ereditata dal documento (`prov-edition`), ma il collegamento al gazetteer è della
  conversione.
- Nelle *Fonti aragonesi* VIII i 5 documenti puntano ai luoghi con `@ref="#pl_…"` senza il file, risolti sul
  gazetteer.
- Tutte le 2659 menzioni di persona del volume XXXVIII sono `prov-inference`: nessuna persona marcata
  dall'editore, nessuna con `@ref` a `persone.xml`.

### Reti (Registri XXXVIII più i tre campioni, co-occorrenza per documento)

| Rete | Nodi | Archi | Componenti | Osservazioni |
| --- | ---: | ---: | ---: | --- |
| Luoghi, con inferenze | 112 | 773 | 7 | densità 0,12; modularità 0,30 |
| Luoghi, solo fonte | 16 | 1 | 15 | solo i luoghi non inferiti delle clausole |
| Persone, con inferenze | 2044 | 3889 | 802 | componente principale di 33 nodi = un solo documento |
| Persone, solo fonte | 0 | 0 | 0 | tutta la marcatura delle persone è inferita |
| Persone e luoghi, con inferenze | 2156 | 9192 | — | i luoghi collegano i documenti |

- La **rete dei luoghi** è dominata dalla formula d'intitolazione di Carlo II («rex Ierusalem et Sicilie,
  ducatus Apulie, principatus Capue, Provincie et Forcalquerii comes»): gli archi più pesanti sono Regno di
  Sicilia–Gerusalemme (58), Regno di Sicilia–Brignoles (58), Aix–Provenza (46), Capua–Ducato di Puglia (29).
  La comunità che li raccoglie è un artefatto del formulario, non una relazione spaziale; un'altra comunità
  raccoglie Napoli, Salerno, Terra di Lavoro, Principato, Nocera, Eboli, Cava. Servirà separare i luoghi del
  formulario (intitulatio, datatio) da quelli del dispositivo, come strato a parte.
- La **rete delle persone** è un insieme di cricche documentarie: senza identificazioni non ci sono legami tra
  documenti. Fondere per `@key` sarebbe peggio: con `corpus_key` il nodo più centrale diventa `ioan` (ogni
  Iohannes), seguito da `forcalquer` e `aquens`, cioè proprio due luoghi marcati come persone.
- Esito della qualità: tutti e quattro i corpus «in quarantena» per `persone_identificate` = 0 (soglia critica
  0,30). Il volume XXXVIII ha anche `luoghi_identificati` = 0,46 per i 123 toponimi senza `@ref`.
  Tracciabilità e integrità valgono 1.

### Che cosa fare dopo

1. Identificazione delle persone (REQ-ARR-11): almeno i sovrani e i grandi ufficiali, a partire da
   `persone.xml`, con certezza dichiarata. *Fatto; per le schede omonime di ogni fonte: `disambiguazione.md`.*
2. Strato «formulario» per i luoghi dell'intitolazione e della datazione.
3. Conversione degli stili dell'anno e controllo dell'anno di regno accanto all'indizione (REQ-ARR-15).
4. Esportazione delle anomalie per i curatori del portale (REQ-ARR-06): le persone-luogo e l'indizione di
   ra38-0-p2-477 sono correzioni utili alla fonte. *Fatto, per le anomalie riviste: `correzioni-curatori.md`.*

## L'edizione IV, importata intera il 2 dicembre 2026

*I registri della Cancelleria angioina ricostruiti*, IV (1266-1270), a cura di J. Mazzoleni (Napoli, Accademia
Pontaniana 1952), nella conversione TEI del 28 novembre 2026: `tei_ra04.zip`, 1261 documenti, SHA-256
`0498f56b59c2e9eac26a38df5a450129d899a2371bdc94e8d87634e0e31f9c4d`; `luoghi.xml` `27aaf430…`, `persone.xml`
`6f17cc84…`. Scelta dell'utente, non sorteggiata. Comandi:

```sh
python manage.py importa_fonte mm-ra04 ../data/mezzogiorno/download/tei_ra04.zip \
    --titolo "Registri angioini IV" --portale "Mezzogiorno medievale" \
    --connettore mezzogiorno-medievale --tipo documentaria
python manage.py esegui_controlli
python manage.py calcola_rete "RA04 place con inferenze" 1 --unita document --tipi place --inferenze
python manage.py verifica_rete 1 --seme 20261202
```

### Indicatori ed esito

Esito **in quarantena**, come per il volume XXXVIII. Integrità, tracciabilità e metadati FAIR valgono 1;
`persone_identificate` = 0 e `luoghi_identificati` = 0,48 sono critici; copertura del profilo 0,82; duplicati
sospetti 0,0007; nessuna anomalia alta; ritardo sulla fonte 4 giorni. Tipologie: 979 notitiae (78%), 205 tenores,
60 regesti, 17 item. 4140 menzioni: 2607 di persona (1647 chiavi `@key`), 1533 di luogo; 3968 `prov-inference`,
172 senza `@ana` propria (provenienza ereditata, `prov-edition`).

### Date e linea del tempo

- Solo **189 documenti datati su 1261 (15%)**, contro il 56% del XXXVIII: 177 al giorno, 12 al mese; certezza
  `high` 163, `medium` 26. Restano senza data 940 notitiae su 979: il volume ricostruito è fatto soprattutto di
  notizie di atti senza clausola.
- Arco: 25 aprile 1266 (ra04-20-p3-1) – 31 agosto 1270 (ra04-0-p9-1103), tutto dentro l'arco dichiarato. La
  distribuzione è sbilanciata: 148 documenti datati su 189 cadono tra aprile e agosto 1270.
- **Indizione**: 159 documenti controllabili, nessuna discordanza.
- 38 documenti hanno una clausola ma non una data. Per lo più la clausola è troncata («Datum», «Datum per manus
  mag. …»), ma cinque sono datati nel testo e non sono stati normalizzati: ra04-0-p9-469 («Datum Neapoli, XV
  aprelis XIII ind.»), p9-486 (XXVI aprelis XIII ind.), p9-488 (ultimo aprelis XIII ind.), p9-839 («Datum Capue,
  V aprelis») e p9-848 («Datum Neapoli, VIII aprelis etc.»). Con l'indizione XIII l'anno è il 1270; per gli ultimi
  due lo suggerisce solo il contesto. Sono correzioni da proporre alla conversione.
- **Itinerario della cancelleria** dai luoghi di redazione dei documenti datati: 1266 Capua, Salerno, Nocera,
  Lagopesole; 1267 Viterbo (maggio-giugno); 1268 Napoli, poi Trani (novembre-dicembre); 1269 Foggia, Lucera
  (maggio-luglio), Melfi, Napoli; 1270 Capua e Napoli (gennaio-luglio, 111 documenti a Napoli in tutto),
  Roma (luglio), Palermo (luglio-agosto, 33) e Trapani (agosto). È coerente con l'itinerario noto di Carlo I
  (Durrieu 1886-1887, vol. II; Herde 1979): la curia papale a Viterbo nel 1267, le nozze a Trani nel novembre
  1268, l'assedio di Lucera nel 1269, l'imbarco per Tunisi dalla Sicilia nell'estate 1270. Il confronto è
  qualitativo e non sostituisce un controllo documento per documento.

### Anomalie (172)

| Regola | N. | Note |
| --- | ---: | --- |
| `luogo_senza_riferimento` | 148 | toponimi marcati senza `@ref` («Moline», «Alifami», «Campulandemare», «Petrecupe»…) |
| `marcatura_tipo_sospetto` | 20 | persone che corrispondono a voci del gazetteer |
| `identificativo_condiviso_luoghi` | 1 | Castellammare di Stabia e Castellammare con lo stesso QID (Q6737) |
| `uri_segnaposto` | 1 | ancora 660 URI su `cancelleria-angioina.example` |
| `provenienza_non_dichiarata` | 1 | 172 menzioni senza `@ana` propria |
| `documenti_senza_data` | 1 | 1072 documenti |

- **Persone che sono luoghi**: le 20 segnalazioni, verificate a mano nel contesto, danno 15 errori veri
  («studio di Napoli» e altre 5 «Napoli», «de Gayeta» due volte, «Castel di Sangro», «assedio di Lucera»,
  «in pertin. Boyani», «Comes Provincie et Forchalquerii», le «Luce»/«Luca» di Lucca in ra04-0-p9-853, 854 e
  1047) e 5 falsi positivi («Marino» tre volte, nome o cognome; «Luce» Porcis, mercante di Salerno, in
  p9-1028; «Sire Luca» in p9-819): **precisione 75%**, contro il 96,6% del XXXVIII. Il richiamo resta non
  misurato e sfuggono forme assenti dal gazetteer: in ra04-0-p9-1143, il documento con più persone (114),
  «hominibus Cupersani», «Gravine», «Aquevive», «Minerbini» e «Albe» sono marcati come persone.
- `luoghi.xml` contiene in tutto **8 QID condivisi**: Napoli con Summa Platea e Castel Capuano (Q2634),
  Reggio (Q8471), Castellammare (Q6737), Francavilla al Mare (Q51225), Loreto Aprutino con Poggio Ragone
  (Q51369), Scafati (Q42446), Valle di Crati con Terra Giordana (Q3650028), Principato (Q3921990). Il
  controllo li segnala solo quando entrambe le voci compaiono nell'edizione importata.
- Luoghi: 144 voci del gazetteer, 141 con Wikidata, 129 con coordinate; i 15 senza coordinate sono regioni,
  giustizierati e contee (Principato, Capitanata, Terra d'Otranto, Provenza, Forcalquier, Angiò, Acaia…) e
  Gaudiano.

### Reti (solo il volume IV, co-occorrenza per documento)

| Rete | Nodi | Archi | Componenti | Osservazioni |
| --- | ---: | ---: | ---: | --- |
| Luoghi, con inferenze | 144 | 671 | 35 | componente principale 110; densità 0,065; modularità 0,30 |
| Luoghi, solo fonte | 0 | 0 | 0 | nessun luogo marcato dall'editore (nel XXXVIII erano 16) |
| Persone, con inferenze | 2422 | 15398 | 981 | una componente per documento; la maggiore (95 nodi) è ra04-0-p9-1143 |
| Persone, solo fonte | 0 | 0 | 0 | tutta la marcatura è inferita |
| Persone e luoghi, con inferenze | 2566 | 22308 | 527 | componente principale 1603, tenuta insieme dai luoghi |

- **Rete dei luoghi.** La modularità osservata (0,304) supera quella del modello nullo a gradi fissi
  (0,213 ± 0,022, 100 campioni, p ≈ 0,01; Strona et al. 2014; Newman 2006): le comunità non sono un effetto
  della sola frequenza dei luoghi. Si leggono cinque gruppi: Puglia e Capitanata (Lucera, Bari, Trani,
  Barletta, Foggia), Sicilia con la costiera amalfitana (Palermo, Messina, Trapani, Salerno, Amalfi, Sorrento),
  corte e formulario (Napoli, Regno di Sicilia, Provenza, Forcalquier, Roma, Angiò, Regno di Francia), i
  giustizierati (Terra di Lavoro, Abruzzo, Principato, Molise), Terra d'Otranto. Come nel XXXVIII, il gruppo
  «corte e formulario» viene in parte dall'intitolazione del re. Napoli è il ponte (betweenness 0,38, poi Regno
  di Sicilia 0,16); gli archi più pesanti sono Napoli–Terra di Lavoro e Napoli–Regno di Sicilia (18),
  Napoli–Provenza (17), Abruzzo–Terra di Lavoro (16).
- **Robustezza.** Passando dall'unità documento al paragrafo, la classifica per forza resta stabile
  (τ di Kendall 0,73, 7 dei primi 10 in comune; betweenness τ 0,86: Kendall 1938; Borgatti, Carley e
  Krackhardt 2006).
- **Rete delle persone.** Come nel XXXVIII, è un insieme di cricche documentarie senza legami tra atti.
  Il confronto col modello nullo non è stato completato (interrotto per il tempo di calcolo su 2422 nodi) e
  su cricche isolate direbbe poco.

### Confronto con il volume XXXVIII

Rispetto al volume del 1291-1292, il IV ha meno date (15% contro 56%), meno persone-luogo segnalate (20 contro
88) ma con precisione più bassa, più toponimi senza `@ref` (148 contro 123) e nessun luogo marcato
dall'editore. Restano uguali i due punti critici: nessuna persona identificata e un gazetteer con URI
segnaposto e QID condivisi. Le proposte del paragrafo precedente valgono anche qui; in più, le cinque clausole
non normalizzate e le persone-luogo di ra04-0-p9-1143 sono correzioni utili ai curatori (REQ-ARR-06). Il
portale ora pubblica anche `date_corrette.tsv`, `toponimi_revisioni.tsv` e `note_curatore.tsv`, che il
connettore non legge ancora.

## Identificazione delle persone e date dalla clausola (dicembre 2026)

### Persone da `persone.xml`

Nel volume IV nessun nome di persona porta un `@ref` verso `persone.xml`, che è ancora una bozza: 29 persone, per lo più mercanti senesi di un solo documento, più Carlo I e Manfredi. Il connettore prova allora a identificare i nomi non collegati. Le regole sono dichiarate in `persons.identification` della mappatura:

1. **Forma.** Il nome marcato deve coincidere con un nome o una forma attestata dell'authority file, nella forma di confronto del latino medievale (Stotz 1996-2004). Ai nomi di una parola si aggiungono le desinenze (Karolus → Karoli, Karolo, Karolum, Karole).
2. **Nomi di una sola parola.** Valgono solo con una regola di contesto. Per Carlo I serve un titolo regio entro 60 caratteri («rex», «regis», «regnante»…). Il nome si scarta se vicino compaiono primogenito, figli o principe di Salerno, che indicano Carlo II (P. Herde, *Carlo I d'Angiò*, DBI 20, 1977). Gli altri nomi di una parola (Orlando…) non si identificano.
3. **Nomi ambigui.** Un nome che porta a più persone non si identifica.
4. **Date.** Se il documento è datato fuori dagli anni della nota («re di Sicilia (1266-1285)», «(m. 1266)»), la persona non si identifica.

L'identificazione è un'inferenza del portale. La scheda della persona riporta modulo, metodo, regola, documenti e numero di menzioni. Gli identificativi esterni (Wikidata, VIAF, GND) entrano con certezza media, e la persona si collega così alla stessa persona delle altre fonti.

Esito sul volume IV, verificato a mano nel contesto:
- **5 nomi candidati**, tutti forme di Karolus.
- **3 identificati come Carlo I**, tutti corretti:
  - ra04-0-p9-546, «ante adventum Regis Caroli»;
  - ra04-0-p9-798, «Regnante domino Karolo rege Sicilie a. IV»;
  - ra04-15-46, la legenda del sigillo «Carolus Dei gratia Sicilie rex».
- **2 esclusi dal contesto**, ed è giusto: sono Carlo II, in p9-1050 («Carolo primogenito… filiis nostris») e p2-1202 («liberorum nostrorum Karoli»).

Il resto delle 2607 menzioni di persona resta identificato solo entro il documento, come prima. Il guadagno crescerà quando `persone.xml` sarà più ricco o i documenti porteranno `@ref`.

### Data dalla clausola

Un documento senza data normalizzata può avere una clausola con giorno, mese e indizione ma senza anno. In quel caso il connettore cerca, tra gli anni dell'arco dichiarato dall'edizione, quelli in cui quel giorno cade nell'indizione citata, con lo stile dell'edizione. La data si deduce solo se l'anno possibile è uno solo.

- **Computo del giorno:** progressivo («XV aprelis», «ultimo aprelis») o romano (calende, none, idi, «pridie»), secondo Cappelli 1930.
- **Come viene registrata:** la data dedotta ha provenienza «prov-inference» e certezza media, e porta con sé la clausola, l'indizione e l'arco usati. Le statistiche della versione elencano i documenti datati così.

Nel volume IV la regola data i tre documenti segnalati sopra:
- p9-469: 15 aprile 1270;
- p9-486: 26 aprile 1270;
- p9-488: 30 aprile 1270.

Lascia senza anno p9-839 e p9-848, che non citano l'indizione. Con l'arco 1266-1270 l'indizione XIII indica un solo anno; con archi più lunghi di quindici anni la data resta assente.

### Anni di regno

L'anno di regno citato nella clausola («R. n. a. II», «Regni nostri anno primo», «rege Sicilie a. IV») si confronta con la data normalizzata del documento. L'anno di regno cambia ogni anno nel giorno e nel mese dell'epoca del sovrano. Le epoche sono dichiarate nella mappatura (`date.regnal_years`), ognuna con il suo riferimento. Se le date non concordano, il controllo segnala `anno_di_regno_discordante` (gravità media, «rinviare»), e la data resta fuori dalle analisi temporali finché non viene rivista.

**Carlo I.** L'epoca è l'investitura del 28 giugno 1265: da lì comincia il vol. I della ricostruzione (Filangieri 1950, Prefazione, p. XIII). La confermano le date dello stesso volume, nel PDF dell'Accademia Pontaniana:

| Documento | Clausola | Anno di regno |
| --- | --- | --- |
| n. 55 | «XIII junii, IX ind., R. n. a. I» (1266) | ancora I |
| n. 56 | «primo iulii, IX ind., R. n. a. II» (1266) | già II |
| n. 116 | «XXIII decembris, X ind., R. n. a. II» (1266) | II |
| n. 324 | «XXVII iunii, XI ind., R. n. a. III» (1268) | ancora III |

Il n. 116 esclude come epoca l'incoronazione del 6 gennaio 1266, che darebbe ancora l'anno I. Il n. 324 mostra che il 27 giugno l'anno non è ancora cambiato.

Gli altri sovrani non hanno ancora un'epoca dichiarata: per loro il controllo non si fa (`senza_sovrano` nelle statistiche).

Esito:
- **Volume I** (scaricato per la prova, non importato): 130 clausole citano l'anno di regno.
  - 14 hanno il numero e sono tutte concordi.
  - 116 hanno «R. n. a.» senza numero. Il numero si è perso nella conversione del portale: per esempio n. 116, che nell'edizione a stampa ha «R. n. a. II». Il connettore lo segnala con `anno_di_regno_senza_numero` (gravità bassa) e conta queste clausole.
- **Volume IV**: nessuna clausola con l'anno di regno. Le due occorrenze (p9-798, p9-822) stanno nel testo, fuori dalla clausola di datazione.

## Collegamenti a Wikidata dei curatori (REQ-CON-14, 22 dicembre 2026)

In alcune edizioni i curatori hanno identificato a mano persone e luoghi, con un `@ref` diretto a Wikidata invece che
agli authority file. Fino alla versione 0.3 il connettore li ignorava: le persone restavano senza identificativo e i
luoghi senza scheda.

**Dove sono.** Un controllo dei 271 archivi TEI del portale (22 dicembre 2026) li trova solo in due edizioni:
- `st90`, F. Delle Donne, *Storia dello «Studium» di Napoli in età sveva*;
- `st91`, *Documenti per la storia dello «Studium» di Napoli in età angioina*, a cura di C. Amendola.

**Come si leggono** (`curated_refs` nella mappatura):
- una voce per identificativo, la stessa in tutte le edizioni; il nome è quello del curatore (`@key`: «Federico II»);
- se una sola voce di `persone.xml` o di `luoghi.xml` ha quell'identificativo, vale quella voce;
- all'importazione la voce si abbina alla scheda del portale con lo stesso Wikidata, come per le altre fonti;
- non è un'inferenza del portale: niente certezza «media», e la menzione conserva `@resp` e provenienza della fonte;
- una persona collegata dal curatore non si segnala come «marcatura di tipo sospetto»;
- lo stesso nome senza collegamento, in un altro punto, non diventa la stessa persona.

**Esito** (menzioni nel testo importato; quelle fuori, per esempio nelle note, non si contano):

| | `st90` prima | `st90` ora | `st91` prima | `st91` ora |
|---|---:|---:|---:|---:|
| menzioni di persona identificate | 0 | 82 | 0 | 11 |
| menzioni di luogo senza scheda | 48 | 0 | 2 | 0 |
| schede di persona con Wikidata | 0 | 31 | 0 | 5 |
| schede di luogo con Wikidata | 16 | 39 | 36 | 38 |

**Figure solo citate.** Tra le persone identificate in `st90` ce ne sono 19 bibliche, mitologiche o dell'antichità
(Mosè, Aristotele, Cicerone…), citate ma non attori dei documenti. La politica dei controlli (`non_historical`) le
esclude dalle reti, in tutte le fonti; schede, menzioni e testo restano, e un amministratore può rimetterle dalla
Revisione. Il criterio è l'epoca: le persone del medioevo restano, anche quando sono soltanto citate (Dante, Carlo IV
di Boemia, Guglielmo di Conches). La segnalazione `figura_non_storica` ha gravità bassa: con quella alta di prima, 19
figure sarebbero bastate a mettere l'edizione in quarantena. `st90` ci finisce comunque per un altro motivo: tolte
queste figure, le persone identificate sono 12 su 54 (0,22, sotto la soglia critica di 0,30).

**Edizioni già importate.** Vanno rielaborate (`manage.py rielabora_versione --fonte <slug>`): il file non è cambiato,
quindi una nuova importazione non creerebbe una versione.
Prova su una base temporanea con le due edizioni: 36 persone hanno ora Wikidata (prima nessuna) e 63 schede di persona,
sostituite da quelle identificate, restano senza menzioni e finiscono dietro il filtro omonimo dell'elenco; la pulizia notturna toglie quelle che nessuna versione cita (REQ-AGG-11).

**L'indice delle persone del sito** (`data/indici.json`) non si importa: su 105.698 voci solo 31 sono collegate a
un'identità. Le altre sono nomi riconosciuti in automatico, con gli omonimi riuniti in una voce.

## Provenienza, responsabile e certezza (REQ-CON-03, 23 dicembre 2026)

Misura su 14 edizioni scaricate il 23 dicembre 2026 (ar08, ca08, cd36, cd71, dg12, dg55, ra01, ra20, ra30, ra38, st11,
st41, st90, st91), non su tutte le 287: 46.029 nomi marcati nel testo, note comprese.

- `@ana` e `@resp` propri su 44.411 nomi (96%); gli altri 1.618 sono tutti nei Registri della Cancelleria angioina
  (ra) ed ereditano la provenienza. Ogni `@resp` porta a un `respStmt` del suo file.
- `@cert` su 229 nomi (0,5%), sempre `medium`; 217 sono nel volume XXXVIII. Per gli altri la certezza **non è della
  fonte**: la assegna il portale secondo la provenienza. Le statistiche dell'edizione, in Revisione, dicono per quante
  menzioni la fonte la dichiara.
- `luoghi.xml` dichiara `cert="medium"` su 37 identificativi, 22 dei quali corrispondenze approssimate
  (`subtype="closeMatch"`). Prima entravano con certezza alta; ora conservano quella della fonte, visibile nella
  scheda, sotto «Archivi esterni». Se due fonti dichiarano una certezza diversa sullo stesso identificativo, vale
  quella dell'ultima letta.

Le regole sono comuni ai connettori (`backend/rfm/attribuzione.py`). Un `@cert` che TEI non prevede apre l'anomalia
`certezza_non_riconosciuta`; un `@resp` verso un `xml:id` non descritto apre `responsabile_non_descritto`.
Per le versioni già importate: `python manage.py rielabora_versione --tutte`.

## Relazioni marcate (REQ-ARR-17, 25 dicembre 2026)

Il connettore importa le `relation` e le `affiliation` dei documenti e di `persone.xml` tra persone e luoghi degli indici o
collegati a Wikidata; un nome senza rimando non si può citare in una relazione. Al 25 dicembre 2026 i file non ne contengono.
Regole e segnalazioni in [relazioni-dalle-fonti.md](relazioni-dalle-fonti.md).

## Opzioni del connettore (REQ-UI-30, 15 dicembre 2026)

Si tarano in Amministrazione → Moduli e valgono dalla prossima importazione o rielaborazione. La mappatura JSON resta il riferimento; le opzioni la cambiano solo nei punti dichiarati.

| Opzione | Predefinito | Che cosa fa |
|---|---|---|
| Persone con cognome, origine o titolo | una scheda per edizione | `identity: qualified_name`: stesso nome di battesimo e stesse aggiunte (o, senza aggiunte, stessi titoli) = stessa persona in tutta l'edizione. Altrimenti una scheda per documento (`document_key`). |
| Persone con il solo nome di battesimo | una scheda per documento | `bare_names`: `document_key`, oppure `mention` (ogni occorrenza a sé). Mai oltre il documento. |
| Identificare un nome di una sola parola | sì | Solo con una regola di contesto («Karolus» accanto a «rex»); spento, mai. |
| Ampiezza del contesto delle regole | 60 caratteri | Quanti caratteri prima e dopo il nome guardano le regole. |
| Persone marcate con un nome di luogo | nome italiano e forme attestate | `type_check_forms`: `all` oppure `label`. |

Le opzioni usate restano nei metadati della versione (`opzioni_connettore`) e nel registro delle rielaborazioni.

## Riferimenti

- Borgatti, S. P., Carley, K. M., Krackhardt, D. (2006). On the robustness of centrality measures under conditions of imperfect data. *Social Networks* 28(2), 124-136.
- Bradley, J., Short, H. (2005). Texts into databases: the evolving field of new-style prosopography. *Literary and Linguistic Computing* 20 (suppl.), 3-24.
- Breiger, R. L. (1974). The duality of persons and groups. *Social Forces* 53(2), 181-190.
- Bresslau, H. (1912-1931). *Handbuch der Urkundenlehre für Deutschland und Italien*. 2ª ed., Leipzig-Berlin.
- Brunner, H. (1880). *Zur Rechtsgeschichte der römischen und germanischen Urkunde*. Berlin.
- Cappelli, A. (1930). *Cronologia, cronografia e calendario perpetuo*. 2ª ed., Milano, Hoepli.
- Cochran, W. G. (1977). *Sampling Techniques*. 3ª ed., New York, Wiley.
- Durrieu, P. (1886-1887). *Les archives angevines de Naples. Étude sur les registres du roi Charles Ier (1265-1285)*. 2 voll., Paris, Thorin (vol. II, itinerario di Carlo I).
- Filangieri, R. (a cura di) (1950). *I registri della Cancelleria angioina*, I (1265-1269). Napoli, Accademia Pontaniana (Testi e documenti di storia napoletana). PDF: https://www.accademiapontaniana.it/wp-content/uploads/2017/06/01-1265-1269-Cancelleria-Angioina.pdf
- Grossner, K., Janowicz, K., Keßler, C. (2016). Place, Period, and Setting for Linked Data Gazetteers. In M. L. Berman, R. Mostern, H. Southall (a cura di), *Placing Names*, Bloomington, Indiana University Press, 80-96.
- Herde, P. (1977). Carlo I d'Angiò, re di Sicilia. In *Dizionario biografico degli italiani* 20, Roma, Istituto della Enciclopedia italiana, 199-226.
- Herde, P. (1979). *Karl I. von Anjou*. Stuttgart, Kohlhammer.
- ISO 8601-1:2019. *Date and time — Representations for information interchange — Part 1*.
- Kiesewetter, A. (1998). La cancelleria angioina. In *L'État angevin. Pouvoir, culture et société entre XIIIe et XIVe siècle*, Roma, École française de Rome (Collection de l'École française de Rome 245).
- Kendall, M. G. (1938). A new measure of rank correlation. *Biometrika* 30(1-2), 81-93.
- Library of Congress (2019). *Extended Date/Time Format (EDTF) Specification*.
- Mazzoleni, J. (a cura di) (1952). *I registri della Cancelleria angioina ricostruiti da Riccardo Filangieri con la collaborazione degli archivisti napoletani*, IV (1266-1270). Napoli, Accademia Pontaniana.
- Newman, M. E. J. (2006). Modularity and community structure in networks. *PNAS* 103(23), 8577-8582.
- Pasin, M., Bradley, J. (2015). Factoid-based prosopography and computer ontologies. *Digital Scholarship in the Humanities* 30(1), 86-97.
- Pratesi, A. (1979). *Genesi e forme del documento medievale*. Roma, Jouvence.
- Ratcliffe, J. H. (2000). Aoristic analysis: the spatial interpretation of unspecific temporal events. *International Journal of Geographical Information Science* 14(7), 669-679.
- Simon, R., Isaksen, L., Barker, E., de Soto Cañamares, P. (2016). The Pleiades Gazetteer and the Pelagios Project. In *Placing Names* (cit.), 97-109.
- Stotz, P. (1996-2004). *Handbuch zur lateinischen Sprache des Mittelalters*. München, Beck (vol. 3, *Lautlehre*, 1996).
- Strona, G., Nappo, D., Boccacci, F., Fattorini, S., San-Miguel-Ayanz, J. (2014). A fast and unbiased procedure to randomize ecological binary matrices with fixed row and column totals. *Nature Communications* 5, 4114.
- TEI Consortium. *TEI P5: Guidelines for Electronic Text Encoding and Interchange*, capp. 13 e 21.
- Wasserman, S., Faust, K. (1994). *Social Network Analysis: Methods and Applications*. Cambridge University Press.
- Winchester, I. (1970). The linkage of historical records by man and computer. *Journal of Interdisciplinary History* 1(1), 107-124.
