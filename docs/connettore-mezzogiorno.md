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
| Certezza | `@cert`; se manca, `medium` per la marcatura automatica | `Mention.cert` |
| Persone | `persName/@key`, o `@ref` verso `persone.xml` | entità *persona nel documento* (vedi sotto) |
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
   `persone.xml`, con certezza dichiarata.
2. Strato «formulario» per i luoghi dell'intitolazione e della datazione.
3. Conversione degli stili dell'anno e controllo dell'anno di regno accanto all'indizione (REQ-ARR-15).
4. Esportazione delle anomalie per i curatori del portale (REQ-ARR-06): le persone-luogo e l'indizione di
   ra38-0-p2-477 sono correzioni utili alla fonte.

## Riferimenti

- Bradley, J., Short, H. (2005). Texts into databases: the evolving field of new-style prosopography. *Literary and Linguistic Computing* 20 (suppl.), 3-24.
- Breiger, R. L. (1974). The duality of persons and groups. *Social Forces* 53(2), 181-190.
- Bresslau, H. (1912-1931). *Handbuch der Urkundenlehre für Deutschland und Italien*. 2ª ed., Leipzig-Berlin.
- Brunner, H. (1880). *Zur Rechtsgeschichte der römischen und germanischen Urkunde*. Berlin.
- Cappelli, A. (1930). *Cronologia, cronografia e calendario perpetuo*. 2ª ed., Milano, Hoepli.
- Cochran, W. G. (1977). *Sampling Techniques*. 3ª ed., New York, Wiley.
- Grossner, K., Janowicz, K., Keßler, C. (2016). Place, Period, and Setting for Linked Data Gazetteers. In M. L. Berman, R. Mostern, H. Southall (a cura di), *Placing Names*, Bloomington, Indiana University Press, 80-96.
- ISO 8601-1:2019. *Date and time — Representations for information interchange — Part 1*.
- Library of Congress (2019). *Extended Date/Time Format (EDTF) Specification*.
- Pasin, M., Bradley, J. (2015). Factoid-based prosopography and computer ontologies. *Digital Scholarship in the Humanities* 30(1), 86-97.
- Pratesi, A. (1979). *Genesi e forme del documento medievale*. Roma, Jouvence.
- Ratcliffe, J. H. (2000). Aoristic analysis: the spatial interpretation of unspecific temporal events. *International Journal of Geographical Information Science* 14(7), 669-679.
- Simon, R., Isaksen, L., Barker, E., de Soto Cañamares, P. (2016). The Pleiades Gazetteer and the Pelagios Project. In *Placing Names* (cit.), 97-109.
- Stotz, P. (1996-2004). *Handbuch zur lateinischen Sprache des Mittelalters*. München, Beck (vol. 3, *Lautlehre*, 1996).
- TEI Consortium. *TEI P5: Guidelines for Electronic Text Encoding and Interchange*, capp. 13 e 21.
- Wasserman, S., Faust, K. (1994). *Social Network Analysis: Methods and Applications*. Cambridge University Press.
- Winchester, I. (1970). The linkage of historical records by man and computer. *Journal of Interdisciplinary History* 1(1), 107-124.
