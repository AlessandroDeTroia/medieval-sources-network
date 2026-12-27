# Medieval Sources Network

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25577766.svg)](https://doi.org/10.5281/zenodo.25577766)

**Ideazione, progettazione e sviluppo: Alessandro De Troia**
alessandrodetroia@gmail.com · ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)

Sito implementato da Alessandro De Troia e da
[Fulvio Delle Donne](https://www.fulviodelledonne.it) nel contesto del progetto [CESURA](https://www.cesura.info).

Portale e suite di strumenti per l'analisi delle reti sociali nelle fonti medievali, narrative e documentarie: connettori verso le edizioni digitali in TEI, modello prosopografico a factoid, validazione e qualità dei dati, reti strutturali, multistrato, spaziali e temporali.

*A portal and toolkit for social network analysis of medieval narrative and documentary sources: TEI connectors, factoid prosopography, data validation and quality management, structural, multilayer, spatial and temporal networks.*

## Stato

Il portale è su **https://network.cesura.info**.

Versione 0.5.0, il primo rilascio ufficiale: che cosa contiene è in [CHANGELOG.md](CHANGELOG.md). La prima area di lavoro è il Mezzogiorno medievale; l'architettura è pensata per accogliere fonti di ogni area (Comuni, Impero, Penisola iberica, Francia, Inghilterra, Europa orientale).

Fonti della prima fase:

- [Textor (CESURA)](https://www.cesura.info/textor/) – cronache e testi in TEI
- [Mezzogiorno medievale](https://mezzogiornomedievale.unina.it/) – documentazione VIII–XVI secolo in TEI e RDF
- [openMGH](https://mgh.de/en/digital-mgh/openmgh) – edizioni MGH in TEI
- [Regesta Imperii Online](http://www.regesta-imperii.de/) – regesti in CEI

## Architettura

| Componente | Tecnologia |
| --- | --- |
| API web e amministrazione | Django, Django REST Framework |
| Lavori in coda e pianificazione | Celery con Valkey |
| Archivio di lavoro | PostgreSQL con PostGIS |
| Copia analitica | Parquet e DuckDB |
| Calcolo delle reti | NetworkX nello scheletro; igraph, graph-tool, NetworKit per le reti grandi |
| Frontend | Vue 3 con TypeScript, Sigma.js con graphology, Leaflet |
| Distribuzione | Docker Compose |

Connettori, moduli di arricchimento, regole di validazione e misure sono plugin con configurazione dichiarativa.
Connettori presenti: `textor` (cronache TEI di Textor), `mezzogiorno-medievale` (documenti TEI P5 di Mezzogiorno
medievale, con date come intervalli, luoghi georiferiti dal gazetteer, tipologia e tradizione) e `openmgh` (opere e
diplomi dei Monumenta Germaniae Historica, senza nomi marcati: [docs/connettore-openmgh.md](docs/connettore-openmgh.md)).

## Avvio

Con Docker:

```sh
cp .env.example .env        # cambiare password e chiave segreta: con una chiave debole il portale non parte
docker compose up -d --build
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py carica_dati_di_prova   # facoltativo: due edizioni sintetiche
```

L'interfaccia è su http://localhost:8080, il pannello di amministrazione su http://localhost:8080/admin/, la verifica di salute su `/api/salute/`. Per un'installazione di prova riservata ai tester: `MSN_ACCESSO_RISERVATO=True` in `.env` e un account per ciascuno con `manage.py crea_tester <nome>`. Pubblicazione con HTTPS, importazione delle fonti, copia e ripristino, aggiornamento: [docs/installazione.md](docs/installazione.md).

Importare una fonte e calcolarne la rete:

```sh
docker compose cp iamsilla.xml web:/tmp/iamsilla.xml
docker compose exec web python manage.py importa_fonte pseudo-iamsilla /tmp/iamsilla.xml \
    --titolo "Pseudo-Iamsilla, Historia" --portale Textor --connettore textor --tipo narrativa --corpus mezzogiorno
docker compose exec web python manage.py calcola_rete "Persone – Iamsilla" 1
docker compose exec web python manage.py verifica_rete 1      # robustezza e modello nullo
docker compose exec web python manage.py esegui_controlli     # rieseguire i controlli (anche ogni notte, con beat)
```

Importare un'edizione di Mezzogiorno medievale (un archivio zip del portale, una cartella di file TEI o un file):

```sh
python scripts/campione_mezzogiorno.py      # scarica in data/mezzogiorno/ un campione casuale con seme dichiarato
docker compose cp data/mezzogiorno web:/data/mezzogiorno
docker compose exec -e MSN_MEZZOGIORNO_AUTORITA=/data/mezzogiorno/download web python manage.py importa_fonte \
    mm-ra38 /data/mezzogiorno/download/tei_ra38.zip --titolo "Registri angioini XXXVIII" \
    --portale "Mezzogiorno medievale" --connettore mezzogiorno-medievale --tipo documentaria
docker compose exec web python manage.py calcola_rete "Luoghi per documento" 1 --unita document --tipi place --inferenze
```

Mappatura, scelte metodologiche e risultati sul primo campione: [docs/connettore-mezzogiorno.md](docs/connettore-mezzogiorno.md).

Sviluppo senza Docker: `backend/` (Python 3.12, `pip install -r requirements.txt -r requirements-dev.txt`, `pytest`) e `frontend/` (Node 22, `npm ci`, `npm run dev`, con il backend su `localhost:8000`).

## Interfaccia

| Vista | Contenuto |
| --- | --- |
| Fonti e corpus | Edizioni importate, esito del corpus, indicatori di qualità con le soglie, validità rispetto allo schema dichiarato e cambiamenti rispetto alla versione precedente: [docs/versioni-e-schema.md](docs/versioni-e-schema.md) |
| Lettore del testo | Testo segmentato con le menzioni evidenziate e la loro provenienza |
| Qualità dei dati | Indicatori di portale, raccolte e gruppi e schede di qualità di corpus e reti, da leggere e scaricare: [docs/qualita.md](docs/qualita.md) |
| Schede | Elenco a carte con ricerca nelle forme e filtri a faccette; ogni scheda come profilo con numeri, attività negli anni, persone e luoghi citati negli stessi passi, menzioni nel contesto e relazioni: [docs/schede.md](docs/schede.md) |
| Esplora | Ambito (edizione, tipo di fonte, portale di provenienza, raccolta o tutto il portale) e filtri che ne dipendono (periodo con peso aoristico, una o più persone cercate per nome con l'unione delle loro reti ego, tipi di nodo); rete (Sigma.js, ForceAtlas2), misure, linea del tempo e mappa aggiornate insieme; ogni combinazione si cita dall'indirizzo e si esporta (citazione, scheda, nodi e legami in CSV). Comandi per muovere la rete (zoom, schermo intero, ricerca, trascinamento), disposizioni (forze fermabili, cerchio e dischi per comunità, distanziamento), filtri della vista per le reti grandi e riquadro «In evidenza» calcolato nel browser: [docs/esplora.md](docs/esplora.md) |
| Bibliografia | Gli studi, le edizioni e le norme usati dal portale, per temi, con ricerca e rimando alle note che li citano: [docs/interfaccia.md](docs/interfaccia.md#bibliografia) |
| Il progetto | Presentazione del portale: motivi, fonti, autori, collegamenti a CESURA, Textor e Mezzogiorno medievale; aperta anche ai visitatori: [docs/interfaccia.md](docs/interfaccia.md#il-progetto) |
| Informativa sulla privacy | Dati personali trattati, cookie, servizi esterni, conservazione e diritti; dal piè di pagina, sempre leggibile senza accesso: [docs/privacy.md](docs/privacy.md) |
| Lingue | La parte pubblica in italiano, inglese, tedesco e francese, con un indirizzo per lingua; glossario e come aggiungerne altre: [docs/lingue.md](docs/lingue.md) |
| Suggerimenti | Chiunque scrive a chi cura il portale, senza account; protezione antispam senza servizi esterni; si leggono in Amministrazione: [docs/suggerimenti.md](docs/suggerimenti.md) |
| Note legali, Come citare | Crediti, licenze e citazione del portale, dal piè di pagina: [docs/privacy.md](docs/privacy.md) |
| Coda di revisione | Anomalie della validazione e decisioni con motivazione obbligatoria |
| Amministrazione | A schede (panoramica, edizioni con le loro versioni, arricchimenti, proposte, notifiche, progetto); catalogo con panoramica, filtri a faccette e pagine; notifiche con la campanella; navigazione con icone: [docs/interfaccia.md](docs/interfaccia.md) |

L'interfaccia ha quattro temi tipografici, scelti dalla testata e ricordati nel browser: **Rubrica** (Alegreya Sans, titoli in maiuscoletto rubricati), **Leggibile** (Atkinson Hyperlegible Next, corpo grande), **Notturno** (fondo scuro, Source Sans 3) e **Classico**. I caratteri sono liberi (SIL Open Font License) e inclusi nel portale, senza servizi esterni. L'impaginazione si adatta fino a 320 px di larghezza: su telefono i filtri di Esplora si chiudono per lasciare spazio al grafo e le tabelle larghe scorrono al loro interno.

Le schede si leggono anche da programma, con una chiave rilasciata dagli amministratori: [docs/api-pubblica.md](docs/api-pubblica.md).

Ogni utente può unire, separare ed escludere le schede nella propria vista, senza cambiare la base comune, e proporre le sue decisioni a un amministratore: [docs/decisioni-personali.md](docs/decisioni-personali.md).

Il progetto delle modalità base e avanzata per capire dinamiche di potere, luoghi centrali e date di rottura è in [docs/comprensione-delle-reti.md](docs/comprensione-delle-reti.md). Come Esplora distingue un cambiamento della rete da uno della documentazione è in [docs/rete-o-documentazione.md](docs/rete-o-documentazione.md). Che cosa la letteratura sulle reti medievali chiede al portale è in [docs/bibliografia-medievalsna.md](docs/bibliografia-medievalsna.md); che cosa si può prendere dagli studi su criminalità, corruzione e controllo delle società di oggi, e che cosa no, è in [docs/bibliografia-centri-di-potere.md](docs/bibliografia-centri-di-potere.md). Lo studio sulla battaglia di Benevento (1266) e le opere che cita sono in [docs/bibliografia-benevento.md](docs/bibliografia-benevento.md).

## Collaudo

Ogni requisito del [catalogo](docs/requisiti.yml) che è presente nel codice è verificato da almeno un test, e ogni test dichiara i requisiti che verifica. Il collaudo su GitHub esegue test unitari e di integrazione del backend, test dei componenti dell'interfaccia e l'avvio dello stack Docker, poi produce il rapporto di tracciabilità requisiti → test. La copertura del codice ha una soglia minima del 70% e un traguardo del 95%. Dettagli in [docs/collaudo.md](docs/collaudo.md).

## Licenze

- **Codice**: GNU Affero General Public License v3.0 o successiva (vedi [LICENSE](LICENSE)). Chi offre in rete una versione modificata del portale deve renderne disponibile il codice.
- **Dati derivati dalle fonti**: seguono la licenza delle fonti da cui provengono (per Textor e Mezzogiorno medievale CC BY-NC-SA 4.0). Le fonti restano attribuite ai loro curatori.

## Come citare

Usa il pulsante *Cite this repository* di GitHub o il file [CITATION.cff](CITATION.cff).

De Troia, A., & Delle Donne, F. (2026). *Medieval Sources Network* (versione 0.5.0). CESURA. https://doi.org/10.5281/zenodo.25577767

Il DOI qui sopra è della versione 0.5.0; [10.5281/zenodo.25577766](https://doi.org/10.5281/zenodo.25577766) vale per tutte le versioni e porta alla più recente. Il portale si consulta su https://network.cesura.info.

Copyright © 2026 Alessandro De Troia.
