# Schede di persone, luoghi e gruppi

Requisiti: REQ-UI-24 (elenco a carte con faccette), REQ-UI-25 (scheda come profilo).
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
- fonte.

**Ordine.** Più citate prima (predefinito) o alfabetico, con due icone.

**Carta.** Ogni carta mostra:
- l'iniziale, colorata per tipo, con l'icona del tipo;
- il nome;
- le menzioni e gli anni;
- le prime due fonti;
- l'identificazione, con il QID di Wikidata;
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
- le altre forme del nome lette nelle fonti: un clic mostra le menzioni con quella forma.

Le azioni sono icone con suggerimento:
- **Rete** in Esplora (solo persone non escluse);
- copia della citazione: nome, scheda, portale, curatore, indirizzo, data di consultazione;
- copia dell'indirizzo;
- apertura in Wikidata.

**Quattro numeri.** Menzioni (con le inferite), fonti, anni (con le menzioni senza data), schede citate con questa.

**Schede della pagina.** Si scelgono con il mouse o con le frecce, Home e Fine; quella aperta sta nell'indirizzo
(`?vista=`).

- **Panoramica.** Contiene:
  - menzioni per anno;
  - menzioni per fonte: un clic filtra le menzioni;
  - persone, luoghi e gruppi «citati con», cioè nominati negli stessi passi, con il numero di passi in comune. Accanto
    si dice che non vuol dire che si conoscessero, come in Esplora;
  - le prime relazioni;
  - gli attributi della scheda, senza i campi interni.
- **Menzioni.** La forma è evidenziata nel suo passo: la parola chiave nel contesto
  ([Luhn 1960](https://doi.org/10.1002/asi.5090110403)). Ogni menzione mostra:
  - la fonte e il documento, con l'anno;
  - la provenienza (testo, curatore, inferenza);
  - il rimando al passo nel Lettore.

  Le menzioni si filtrano per fonte e per forma. Chi ha un account può aggiungere le schede che ha ricondotto a questa.
- **Relazioni.** Sono raggruppate per categoria (parentela, uffici e signorie, origine). Per ciascuna ci sono la lettura
  dal lato della scheda («fratello di», «castellano di», o il loro inverso), lo stato di verifica, la stella delle
  inferenze e il rimando al passo.
- **Archivi esterni.** Identificatori con i collegamenti, chiavi della fonte, dati di Wikidata, presenze dai Regesta
  Imperii.
- **Decisioni.** «Che cosa puoi fare qui» e le decisioni personali sulla scheda (unire, separare, escludere, proporre).

## API

- `GET /api/entita/`, filtri:
  - `q`: nome o forma;
  - `kind`;
  - `stato`: `rivista`, `non-rivista`, `esclusa`, `ricondotta` oppure `tutte`;
  - `identificata`: `si` o `no`;
  - `fonte`;
  - `ordine`: `menzioni` o `nome`;
  - `page`.

  Ogni riga ha in più `mention_count` (versioni in uso), `fonti` e `anni`.
- `GET /api/entita/faccette/`: con gli stessi filtri, dà i conteggi per tipo, stato, identificazione e fonte.
- `GET /api/entita/<id>/profilo/` dà:
  - menzioni (totale e inferite);
  - forme;
  - fonti;
  - anni;
  - persone, luoghi e gruppi negli stessi passi;
  - relazioni.
- `GET /api/entita/<id>/menzioni/`: con `fonte`, `forma`, `vista=personale`. Con `versioni=tutte` dà anche le versioni
  non in uso.

Codice:
- backend: `backend/apps/prosopography/schede.py`;
- interfaccia: `frontend/src/schede.ts`, `SchedeView.vue`, `SchedaView.vue`.

Per la versione dimostrativa l'interfaccia filtra e conta da sé su `entita.json`, con le stesse regole del server.
Ha i profili in `profili/<x>.json`, divisi per l'ultima cifra esadecimale dell'identificativo.

## Che cosa manca

- Un modulo di arricchimento che suggerisca l'unione tra schede di persone e tra schede di luoghi (REQ-ARR-27,
  richiesto il 14 dicembre). Oggi i doppioni candidati sono anomalie della revisione (`docs/abbinamento.md`). Il modulo
  li porterà nel pannello degli arricchimenti e nella scheda, come «possibili doppioni» da proporre e decidere.
- Le relazioni come livelli del grafo e la mappa dei luoghi nella scheda di un luogo.
