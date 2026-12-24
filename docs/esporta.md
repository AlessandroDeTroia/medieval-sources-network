# Esportare ciò che si vede

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota di progetto per REQ-ESP-01 e REQ-ESP-06…09. La rete si scarica con un account (REQ-ESP-01); la citazione
(REQ-ESP-09) è attiva e aperta a tutti; la scheda (REQ-ESP-07) per ora è un file di testo, anch'essa aperta a tutti;
immagine e pacchetto (REQ-ESP-06, 08) sono previsti.

## Perché

Chi usa una rete in un articolo, una tesi o una lezione deve poter dire esattamente che cosa ha visto: quali fonti, in
quale versione, con quali scelte, in quale giorno. Un'immagine senza questi dati non si può verificare né rifare. I
principi FAIR chiedono che i dati siano reperibili, accessibili, interoperabili e riutilizzabili, con metadati ricchi e
identificativi persistenti ([Wilkinson et al. 2016](https://doi.org/10.1038/sdata.2016.18)). I principi per la
citazione del software chiedono che lo strumento usato sia citato con la sua versione
([Smith, Katz, Niemeyer 2016](https://doi.org/10.7717/peerj-cs.86)).

## Che cosa si esporta

Un pulsante **Esporta** in ogni vista di Esplora (grafo, mappa, linea del tempo), in modalità base e avanzata. Citazione,
indirizzo e scheda si hanno anche senza account e nella versione statica; la rete vuole un account. Il progetto completo
prevede anche tre cose.

1. **Immagine** (REQ-ESP-06): la vista com'è disegnata, con posizioni, colori, dimensioni, livelli accesi, legenda ed
   evidenziazioni. PNG ad alta risoluzione per le diapositive, SVG per la stampa e per chi vuole ritoccare.
2. **Scheda** (REQ-ESP-07): un PDF, o un PNG composto, con l'immagine e accanto:
   - la domanda (modalità base) o un titolo;
   - data e ora dell'esportazione;
   - nome del portale, versione del software (rilascio e commit) e indirizzo citabile della vista;
   - fonti ed edizioni usate, ciascuna con portale d'origine, versione importata e impronta;
   - filtri attivi: periodo, persone, livelli e pesi, soglie, modalità, vista comune o personale;
   - numero di nodi e legami, letture in parole, misure principali;
   - avvertenze: rete «secondo l'autore», menzioni inferite, co-presenza accesa, rete ridotta per il disegno;
   - licenze: dati derivati CC BY-NC-SA, software AGPL-3.0-or-later;
   - attribuzione: «Medieval Sources Network, opera di Alessandro De Troia (ORCID 0009-0004-0661-6516)»;
   - citazione suggerita.
3. **Pacchetto** (REQ-ESP-08): uno ZIP con immagini, scheda, dati della rete visibile (nodi, legami e misure in CSV,
   GraphML e GEXF), descrizione in JSON (combinazione, impronta, versioni) e un LEGGIMI con la citazione.

## La rete (REQ-ESP-01)

In «Esporta ciò che vedi» si sceglie il formato e si scarica la rete com'è disegnata: gli stessi nodi e legami, con i
filtri della vista (peso minimo, nodi più forti, componente principale, «senza…»). Le misure sono quelle della rete
intera, come nel pannello.

| Formato | Che cosa contiene | Per |
| --- | --- | --- |
| GraphML | nodi con le misure, legami con il peso; con i livelli accesi anche il peso di ogni livello, tipi, origini e certezze | Gephi, Cytoscape, igraph, NetworkX |
| GEXF | come GraphML | Gephi |
| Nodi (CSV), Legami (CSV) | una riga per nodo con le misure, una per legame con il peso | fogli di calcolo, R, Python |
| GraphML, un legame per livello | archi paralleli, uno per livello, nell'attributo `livello` | igraph, NetworkX |
| Legami per livello (CSV) | una riga per legame e livello | fogli di calcolo, R, Python |
| muxViz (ZIP) | elenco esteso dei legami, livelli, nodi e configurazione | [muxViz](https://github.com/manlius/muxViz) (De Domenico, Porter, Arenas 2014, [doi:10.1093/comnet/cnu038](https://doi.org/10.1093/comnet/cnu038)) |
| multinet, uunet (ZIP) | il file `.mpx` e la corrispondenza con le schede | [multinet](https://cran.r-project.org/package=multinet) per R, [uunet](https://pypi.org/project/uunet/) per Python |

**A più livelli.** Gli ultimi quattro si aprono con almeno un livello delle relazioni acceso (REQ-ANA-15). Ogni legame porta
il peso di ciascun livello prima dei coefficienti scelti nell'avanzata, che stanno in `pesi_dei_livelli`. I livelli non sono
orientati, come nel disegno, e tra l'uno e l'altro non ci sono archi: gli stessi nodi stanno in tutti (rete *multiplex*,
Kivelä et al. 2014, [doi:10.1093/comnet/cnu016](https://doi.org/10.1093/comnet/cnu016)). Le reti salvate non conservano i pesi per
livello: per averli si passa ai dati attuali.

**Attribuzione.** Impronta, parametri, autore, crediti e licenza sono dentro GraphML e GEXF, e nel LEGGIMI dei due ZIP. I CSV
hanno solo i dati: accanto va la citazione.

**Chi può.** Per ora chi ha un account (richiesta di Alessandro De Troia, 24 dicembre 2026). Decide il server, per
`POST /api/esplora/esporta/` e per `GET /api/reti/<id>/esporta/`; senza account il pulsante resta, con il lucchetto, il motivo e
il collegamento per entrare. Nella versione dimostrativa, che non ha account, la rete non si scarica. La restrizione riguarda
i file: chi guarda Esplora riceve comunque dal server, in JSON, i nodi e i legami che il browser disegna, e dove il portale non
è riservato la risposta dell'API si legge senza account. Per aprire a tutti si cambiano `PuoEsportareReti` in
`backend/config/accesso.py` e `ESPORTARE_RETI` in `frontend/src/permessi.ts`; con il portale riservato serve anche ammettere
l'indirizzo tra quelli pubblici.

**Se i dati cambiano.** La richiesta porta l'impronta della rete disegnata. Se intanto una fonte è stata aggiornata o una
decisione è cambiata, il server lo dice e non dà un'altra rete.

**multinet.** uunet 2.2.1 non legge accenti, virgole e commenti e toglie gli spazi dai nomi: nel file «Carlo d'Angiò» diventa
`Carlo_d_Angio`, agli omonimi si aggiunge il numero della scheda, e i nomi veri stanno in `corrispondenza.csv`. Ogni nodo è dichiarato in ogni
livello, anche se lì non ha legami.

Codice: `backend/rfm/esporta.py` (formati), `backend/apps/networks/esporta.py` (la rete della vista),
`frontend/src/components/EsportaRete.vue`.

## La citazione

In «Esporta ciò che vedi» si sceglie il formato, si legge la citazione, la si copia o la si scarica (REQ-ESP-09). Il
codice è in `frontend/src/citazione.ts`; tutto avviene nel browser, anche senza account e nella versione statica.
Esempio in testo:

> Alessandro De Troia e Fulvio Delle Donne, Medieval Sources Network (versione X.Y.Z), rete «Chi sta al centro», Pseudo-Iamsilla, Historia ·
> 1250–1266 · modalità base, fonti: Pseudo-Iamsilla, Historia (Textor), versione 7, impronta 0123456789abcdef,
> <indirizzo della vista>, consultata il 7 dicembre 2026.

| Dato | BibTeX | RIS | CSL-JSON |
| --- | --- | --- | --- |
| Tipo | `@misc` | `ELEC` | `webpage` |
| Autori | `author` | `AU`, una riga ciascuno | `author` |
| Domanda e scelte | `title` | `TI` | `title` |
| Portale | `howpublished` | `T2` | `container-title` |
| Versione del portale | `howpublished` | `T2` | `version` |
| DOI della versione | `note` | `N1` | `note` |
| Data del rilascio | `year` | `PY`, `DA` | `issued` |
| Indirizzo della vista | `url` | `UR` | `URL` |
| Data di consultazione | `urldate` | `Y2` | `accessed` |
| Fonti con versione importata, impronta | `note` | `N1` | `note` |

- **Fonti.** Il testo nomina le prime tre e conta le altre; gli altri formati le elencano tutte nella nota.
- **BibTeX.** `url` e `urldate` sono stampati da biblatex; gli stili BibTeX classici come `plain` li ignorano. Il file è
  in UTF-8.
- **Autori.** Alessandro De Troia e Fulvio Delle Donne, come nella pagina «Come citare» e in `CITATION.cff`
  (`AUTORI` in `frontend/src/crediti.ts`).
- **Versione.** Versione e data del rilascio stanno in `frontend/src/crediti.ts` e devono coincidere con `CITATION.cff` e
  `package.json`: un test lo verifica. Il commit non c'è ancora.
- **DOI.** È quello del portale, non della vista: per questo sta nella nota e non nel campo `doi`. Zenodo lo assegna dopo
  la pubblicazione del rilascio: `DOI` in `crediti.ts` resta vuoto finché non c'è, come `doi` in `CITATION.cff`.

## Principi

- **Ciò che si vede è ciò che si esporta.** Nessun ricalcolo: la stessa disposizione, gli stessi colori, gli stessi
  numeri del pannello.
- **Riproducibile.** L'indirizzo citabile e l'impronta nella scheda riaprono la stessa vista; se nel frattempo le
  edizioni sono state aggiornate, il portale lo dice e offre la versione di allora o quella attuale.
- **Calcolato nel browser** quando possibile, così funziona anche nella versione statica senza server.
- **Onesto.** Le avvertenze della vista finiscono nella scheda; una rete ridotta per il disegno lo dichiara.

Il numero di versione cambia a ogni rilascio (dal 0.5.0, con le novità in [CHANGELOG.md](../CHANGELOG.md)); resta da
legare al commit.
