# Gerarchia dei tipi di relazione

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-MOD-05. Le fonti attestano relazioni precise («filius», «iustitiarius»); chi cerca vuole spesso una
relazione più larga: i parenti di sangue, chi ha autorità su un luogo. La gerarchia collega le due cose. Scegliere un
tipo generale comprende tutti i più specifici, a ogni profondità. Nessuna asserzione cambia: ogni relazione resta con il
tipo letto nel passo.

## I tipi

| Tipo generale | Comprende |
|---|---|
| **parente di** | parente di sangue di; legato per matrimonio a |
| · **parente di sangue di** | figlio o figlia di; fratello o sorella di; nipote di |
| · **legato per matrimonio a** | coniuge di; vedova di; affine di |
| **dipende da (fedeltà o servizio)** | è fedele o vassallo di; è cavaliere di (REQ-ARR-17); giura fedeltà o si sottomette a (REQ-ARR-22) |
| **si oppone a** | agisce contro; si ribella a, o rompe con; rifiuta la fedeltà a (REQ-ARR-22) |
| **ha un posto nel gruppo** | appartiene a; è re, duca o capo di (REQ-ARR-17) |
| **è legato al luogo** | ha autorità sul luogo; possiede o riceve, è presente in (REQ-ARR-23); è detto «de» |
| · **ha autorità sul luogo** | ha un ufficio in; è signore, conte o marchese di |

«Erede di» sta da sé: «heres» dice chi succede, non che sia un parente. Stanno da sé anche «aiuta o favorisce»,
«si accorda con», «consiglia, chiede o ordina a» e «si rivolge a» ([relazioni-dalle-cronache.md](relazioni-dalle-cronache.md)).

I raggruppamenti sono scelte editoriali del portale, non categorie delle fonti, e vanno discussi con gli storici. Due sono
da leggere con cautela:

- **nipote di** sta tra i parenti di sangue, ma «nepos» da solo non dice di quale ramo, e può essere il nipote del coniuge;
- **ha autorità sul luogo** mette insieme un ufficio, che si riceve e si toglie, e una signoria. Serve a trovare chi
  comandava in un luogo, non a dire che i due poteri fossero uguali.

## Generali e livelli

Un livello (`livelli-semantici.md`) dice di che natura è una relazione e dà il colore nel grafo; un tipo generale è più
stretto. Il livello «parentela e matrimonio» comprende anche gli eredi, «parente di» no. Un tipo generale sta solo nei
livelli che ha in comune con tutti quelli che comprende.

## Dove si usa

- **Reti (Esplora).** Un livello acceso si restringe a un tipo dalla legenda «Legami». Rete, misure e impronta seguono la
  scelta, che sta nell'indirizzo (`relazioni=parentela:consanguineo-di`), nelle reti salvate e nei file scaricati. La rete
  salvata registra anche i tipi compresi: resta uguale se un giorno la gerarchia cambia.
- **Conteggi.** Accanto a ogni tipo ci sono le coppie di schede che comprende, nella legenda e, in modalità avanzata, nel
  riquadro «Livelli». Un tipo generale conta coppie **distinte**: due persone legate da due relazioni contano una volta,
  quindi il totale può essere minore della somma.
- **Filtri.** In Amministrazione → Proposte il filtro «Relazione» (`tipo_relazione`) e in `GET /api/relazioni/` il filtro
  `tipo` comprendono i più specifici, anche i tipi aggiunti dagli amministratori sotto uno del vocabolario.
- **Revisione.** «Parente di» e «parente di sangue di» si possono anche dare a una relazione, quando il passo dice solo
  «consanguineus» o «propinquus». Gli altri generali servono a raggruppare e il server li rifiuta.

Le deduzioni di parentela (`relazioni-multilivello.md`) si calcolano prima della restrizione: scelti i soli fratelli,
restano quelli dedotti da un genitore comune.

## Dati e codice

La gerarchia è in `rfm/config/gerarchia_relazioni.json`: i tipi generali e il padre di ogni tipo di `relazioni.json`. Un
tipo nuovo va scritto anche lì, con `null` se sta da sé: una prova lo controlla. Se dura più di un'interazione va anche in
`rfm/config/durata.json` ([durata-legami.md](durata-legami.md)). Un generale senza tipi sotto non si mostra.
`GET /api/livelli/` dà per ogni tipo `padre`, `generale` e `assegnabile`.

Nel modello il padre è `RelationType.parent`, scritto quando gira «Relazioni dalle formule». Filtri, conteggi e reti
leggono la gerarchia dal file, quindi valgono subito dopo l'aggiornamento, senza migrazioni.

La forma segue SKOS (W3C 2009): si dichiara solo il legame diretto con il tipo più generale (`skos:broader`), e la
discendenza intera si ricava per ampliare la ricerca (`skos:broaderTransitive`).

## Limiti

- Per ogni livello si sceglie un tipo alla volta: due tipi di rami diversi si vedono insieme solo dal generale che li comprende.
- Sulla mappa i legami tra persone e luoghi si accendono ancora tipo per tipo.
- L'etichetta «coppie» conta schede, non fonti indipendenti (REQ-RET-04).

## Prove

`tests/unit/test_tipi_relazione.py`, `tests/integration/test_gerarchia_relazioni.py`, `frontend/tests/relazioni.test.ts`,
`frontend/tests/viste.test.ts`, `frontend/tests/api.test.ts`, `frontend/tests/proposte-coda.test.ts`.

## Riferimenti

- Miles A., Bechhofer S. (a cura di, 2009), *SKOS Simple Knowledge Organization System Reference*, W3C Recommendation,
  sezione 8, [w3.org/TR/skos-reference](https://www.w3.org/TR/skos-reference/).
