# Connettore openMGH (Monumenta Germaniae Historica)

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Il connettore `openmgh` legge i volumi che i Monumenta Germaniae Historica pubblicano in
[openMGH](https://mgh.de/en/digital-mgh/openmgh): il testo critico delle edizioni in TEI P5, un archivio zip per volume
(REQ-CON-06). La mappatura è in `backend/rfm/config/openmgh.json`.

## Licenza

I file sono sotto [CC BY 4.0](http://creativecommons.org/licenses/by/4.0/). La licenza copre la marcatura aggiunta nel
progetto «digital MGH»; sul testo medievale i MGH non rivendicano diritti. Chi ridistribuisce il file o un'opera
derivata deve indicare come fonte i Monumenta Germaniae Historica (MGH) e la Bayerische Staatsbibliothek (BSB). Il
connettore conserva licenza e attribuzione nei metadati di ogni versione.

Il `robots.txt` di `data.mgh.de` esclude per nome alcuni robot di intelligenza artificiale (GPTBot, ClaudeBot e altri),
non gli altri programmi. Il portale scarica solo i volumi che un amministratore importa o segue.

## Come sono fatti i file

L'[elenco](https://mgh.de/en/digital-mgh/openmgh/mgh-editions-in-openmgh) dava 153 volumi il 23 dicembre 2026. Ne sono
stati esaminati sei: Diplomi di Costanza (`bsb00000461`), Diplomi di Federico II 1212-1217 (`bsb00066349`), Scriptores
rerum Langobardicarum (`bsb00000858`), Otto Morena (`bsb00000687`), Eginardo (`bsb00000728`), Dietrich von Nieheim
(`bsb00000654`). Gli altri potrebbero avere particolarità non viste.

- **Opere:** un `TEI` con divisioni annidate (`volume`, `work`, `part`, `section`).
- **Diplomi:** un `teiCorpus` con un `TEI` per atto; numero, luogo e data dell'editore sono nell'intestazione.
- **Pagine e righe** della stampa sono segnate con `pb` e `lb`.
- **Mancano** l'apparato, le note, i regesti e ogni marcatura di persone, luoghi e gruppi.

## Che cosa legge il connettore

- **Sezioni.** Ogni divisione con testo proprio: «opera Pauli hist. Lang., parte 2, sezione 1».
- **Frasi**, con pagina e riga della stampa in `Segment.riferimento` (`ref`: «p. 3, r. 17»; `id`: l'identificativo della
  riga nel file). Il punto di un'abbreviazione («Dat.», «S.») non chiude la frase.
- **Parole divise a fine riga** (`w` con lo stesso `@corresp`): riunite, anche tra due pagine.
- **Colonne parallele** (`cb type="parallel"`): sono due redazioni stampate affiancate, alternate pagina per pagina. In
  Otto Morena la seconda è la rielaborazione M. Ogni colonna si legge di seguito, e dalla seconda in poi è una sezione a
  sé («…, colonna 2»). Chi conta le citazioni tenga presente che lo stesso racconto compare due volte.
- **Date dei diplomi** (`rfm/date_tedesche.py`): «Palermo, 119(5) Dezember (25-31?)» diventa 25-31 dicembre 1195. La
  certezza è alta; media se l'editore ha ricostruito la data tra parentesi; bassa se la mette in dubbio («?», «um»). Una
  data che non si legge per intero resta come è scritta, con la segnalazione `data_non_normalizzabile`.
- **Luogo dell'editore**: conservato come testo (`luogo_editore`), senza creare una scheda, perché il file non dice quale
  luogo sia.
- **Atti perduti** (*deperdita*): l'edizione ne dà notizia ma non il testo. Non si importano; i loro numeri restano nelle
  statistiche della versione.

## Nessuna menzione all'importazione

Nessun nome è marcato, quindi un volume appena importato **non aggiunge nulla a schede e reti**. Il testo si legge e si
cerca. I nomi arrivano dal modulo dei nomi non marcati ([non-marcati.md](non-marcati.md)), che riconosce le forme già
lette nelle altre fonti e le propone come menzioni inferite, da convalidare, e propone i nomi mai visti.

## Prova sui volumi veri

Importazione dei sei volumi in una base di prova vuota, il 23 dicembre 2026. Tutti risultano «accettato con riserva»,
perché i file non hanno un DOI.

| Volume | Sezioni o atti | Frasi | Parole riunite |
| --- | ---: | ---: | ---: |
| Diplomi di Costanza | 66 | 597 | 707 |
| Diplomi di Federico II, 1212-1217 | 255 | 2.455 | 2.954 |
| Scriptores rerum Langobardicarum | 148 | 11.083 | 2.861 |
| Otto Morena | 2 | 1.903 | 1.477 |
| Eginardo | 10 | 395 | 269 |
| Dietrich von Nieheim | 3 | 2.123 | 1.144 |

- Le parole riunite coincidono con le coppie marcate nei file.
- **Costanza:** 65 atti datati su 66. Il n. 40 ha «April (25-31?)», ma aprile non ha 31 giorni. Altri 71 atti sono
  deperditi, senza testo.
- **Federico II, 1212-1217:** le date nelle intestazioni sono vuote per tutti i 255 atti. Vale solo il periodo del volume,
  dal catalogo.
- **Schema:** i file dichiarano `tei_all`. La validità non è stata controllata, perché la prova non aveva accesso al sito
  della TEI; il portale la controlla all'importazione, e un volume non valido andrebbe in quarantena.

## Come si importa

Dalla scheda **Amministrazione → Edizioni**: «Aggiorna il catalogo», poi il portale «openMGH». Da terminale:

```sh
docker compose exec web python manage.py aggiorna_catalogo --portale openmgh
docker compose exec web python manage.py aggiorna_fonte bsb00000461 --portale openmgh
```

La fonte ha slug `mgh-<codice BSB>`. Una versione nuova nasce solo se cambia il testo: la data di generazione del file e
la compressione non contano.

## Riferimenti

- Monumenta Germaniae Historica, *openMGH – Edition Texts as TEI-XML files*, https://mgh.de/en/digital-mgh/openmgh.
- TEI Consortium, *TEI P5: Guidelines for Electronic Text Encoding and Interchange*, capp. 3 e 15.
- Library of Congress (2019), *Extended Date/Time Format (EDTF) Specification*.
