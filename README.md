# Medieval Sources Network

**Ideazione, progettazione e sviluppo: Alessandro De Troia**
alessandrodetroia@gmail.com · ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)

Portale e suite di strumenti per l'analisi delle reti sociali nelle fonti medievali, narrative e documentarie: connettori verso le edizioni digitali in TEI, modello prosopografico a factoid, validazione e qualità dei dati, reti strutturali, multistrato, spaziali e temporali.

*A portal and toolkit for social network analysis of medieval narrative and documentary sources: TEI connectors, factoid prosopography, data validation and quality management, structural, multilayer, spatial and temporal networks.*

## Stato

Progetto in fase iniziale. La prima area di lavoro è il Mezzogiorno medievale; l'architettura è pensata per accogliere fonti di ogni area (Comuni, Impero, Penisola iberica, Francia, Inghilterra, Europa orientale).

Fonti previste nella prima fase:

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
| Calcolo delle reti | igraph, graph-tool, NetworKit |
| Frontend | Vue 3 con TypeScript, sigma.js, MapLibre |
| Distribuzione | Docker Compose |

Connettori, moduli di arricchimento, regole di validazione e misure sono plugin con configurazione dichiarativa.

## Licenze

- **Codice**: GNU Affero General Public License v3.0 o successiva (vedi [LICENSE](LICENSE)). Chi offre in rete una versione modificata del portale deve renderne disponibile il codice.
- **Dati derivati dalle fonti**: seguono la licenza delle fonti da cui provengono (per Textor e Mezzogiorno medievale CC BY-NC-SA 4.0). Le fonti restano attribuite ai loro curatori.

## Come citare

Usa il pulsante *Cite this repository* di GitHub o il file [CITATION.cff](CITATION.cff).

De Troia, A. (2026). *Medieval Sources Network*. https://github.com/AlessandroDeTroia/medieval-sources-network

Copyright © 2026 Alessandro De Troia.
