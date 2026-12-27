# Luoghi da GeoNames

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-ARR-16. Il modulo «Luoghi da GeoNames» (`geo-geonames`) interroga direttamente GeoNames. Si aggiunge alle
coordinate della fonte e a quelle di Wikidata, che non tocca mai.

Le decisioni già prese, le unioni e le divisioni valgono per tutti i moduli: [decisioni-e-moduli.md](decisioni-e-moduli.md).

## Che cosa serve

Un **nome utente di GeoNames**, gratuito:

1. si crea su <https://www.geonames.org/login> e si conferma dal messaggio di posta;
2. dalla pagina dell'account (<https://www.geonames.org/manageaccount>) si abilita ai servizi web gratuiti;
3. si scrive nel file `.env` del server: `MSN_GEONAMES_UTENTE=il_nome`;
4. si riavviano i servizi: `docker compose up -d`.

Il nome utente viaggia in ogni richiesta (in HTTPS) e non compare nei messaggi d'errore. Se manca, o se GeoNames lo rifiuta,
il modulo si ferma e il registro lo dice.

## Come lavora

Si avvia da Amministrazione → Arricchimenti → «Luoghi da GeoNames», oppure con `python manage.py leggi_geonames`
(`--senza-nomi`, `--rileggi`). Conviene avviarlo dopo i due moduli di Wikidata sui luoghi: meno nomi restano da cercare,
meglio è.

**1. Luoghi con un identificativo GeoNames e senza coordinate.** Il luogo è già identificato: si leggono le sue coordinate e
si scrivono nella scheda, come inferenza, con modulo, identificativo, data e certezza media.

**2. Luoghi senza identificativo e senza coordinate.** Si cerca il nome, e **ne viene solo una proposta**:

- Si guarda dove stanno i luoghi con coordinate citati negli stessi passi (o, se non ce ne sono, negli stessi documenti). Il
  centro è la mediana, così un luogo lontano non lo sposta. Senza questi luoghi il nome non si cerca: da solo non basta mai.
- Si cerca il nome esatto, tra i centri abitati e le circoscrizioni, entro 150 km dal centro (opzione). Si provano la
  forma preferita e le due forme più citate; valgono anche i nomi in altre lingue registrati da GeoNames, latino compreso.
- Il comune e il suo centro abitato contano come un luogo solo; province e regioni contano solo se nessun centro abitato o
  comune ha quel nome. Se restano due omonimi, il più vicino si propone solo se
  l'altro è almeno tre volte più lontano. Altrimenti il nome resta **ambiguo** e non si propone nulla.
- La certezza è media con almeno due luoghi accanto, bassa con uno.

L'idea che i luoghi citati insieme siano di solito vicini è la «minimalità geometrica» discussa da Leidner 2006. Qui è
semplificata, e raggio, distanze e rapporto tra gli omonimi sono **convenzioni del portale**, non valori della letteratura.

**Decidere.** Le proposte stanno in Amministrazione → Proposte → «Archivi esterni» e nella scheda del luogo, con nome cercato,
distanza, luoghi accanto e omonimi scartati. Accettando, la scheda riceve l'identificativo e, se non ne ha, le coordinate, come
interpretazione di chi ha deciso. Una proposta rifiutata non torna.

**Limiti di GeoNames.** Ogni nome utente ha 1.000 richieste l'ora e 10.000 al giorno. Il modulo si ferma a 900 per avvio
(opzione), o quando GeoNames dice basta, e conserva ciò che ha fatto. Al nuovo avvio riprende dai luoghi che mancano,
prima i più citati. L'esito dice sotto «fermato» perché si è fermato.

## Leggere l'esito

| Voce | Che cosa conta |
|---|---|
| `con_identificativo`, `con_coordinate` | luoghi con identificativo da leggere; quelli che hanno ricevuto le coordinate |
| `identificativo_non_trovato` | GeoNames non ha più quell'identificativo |
| `senza_identificativo` | luoghi citati, senza coordinate e senza identificativo |
| `nomi_da_cercare` | tra questi, quelli non ancora cercati |
| `proposte`, `nomi_ambigui`, `nomi_senza_risultato` | com'è andata la ricerca |
| `senza_contesto`, `contesto_disperso` | nessun luogo con coordinate accanto, o luoghi troppo lontani tra loro |
| `nome_non_adatto` | nomi comuni con la minuscola o troppo corti |
| `richieste`, `fermato` | richieste fatte; perché si è fermato prima della fine |

## Cautele

- GeoNames è un gazetteer **moderno e collaborativo**, non un repertorio storico: dice dov'è oggi un luogo con quel nome. Per
  un insediamento abbandonato (Fiorentino, Montecorvino) può mancare, o può dare una località moderna diversa. La scelta va
  controllata su un repertorio storico.
- Le forme latine declinate («Lucerie») raramente ci sono: il modulo non le riconduce al nominativo.
- Castelli, monasteri, monti e fiumi non si cercano: tra quei tipi ci sono anche alberghi e stazioni con lo stesso nome.
- **Prova sul servizio vero** (23 dicembre 2026), con Foggia, Lucera e Manfredonia come luoghi accanto. Trovati: Troia (anche
  come «Aecae»), Lucera, Siponto, San Severo, Bovino, Manfredonia, Napoli (anche come «Neapolis»). Nessun risultato: «Luceria»,
  «Sipontum», «Civitate», «Ascoli», e i siti abbandonati Fiorentino e Montecorvino. Ambiguo: San Lorenzo, con dieci voci.
  La prova riguarda la ricerca, non i dati del portale. I test automatici usano risposte simulate.

I dati di GeoNames sono sotto [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) e vanno citati.

## Codice

- `backend/rfm/geonames.py`: richieste, errori, contesto e scelta tra omonimi, senza Django;
- `backend/apps/prosopography/geonames.py`: i due passaggi e ciò che succede accettando;
- `frontend/src/components/ProveLuogo.vue`: le prove di una proposta;
- test: `backend/tests/unit/test_geonames.py`, `backend/tests/integration/test_geonames.py`, `frontend/tests/geonames.test.ts`.

## Riferimenti

- GeoNames, documentazione dei servizi web: <https://www.geonames.org/export/web-services.html>, ricerca
  <https://www.geonames.org/export/geonames-search.html>, errori <https://www.geonames.org/export/webservice-exception.html>,
  licenza e limiti <https://www.geonames.org/export/>.
- Grossner, K., Janowicz, K., Keßler, C. (2016). Place, Period, and Setting for Linked Data Gazetteers. In M. L. Berman, R.
  Mostern, H. Southall (a cura di), *Placing Names*, Bloomington, Indiana University Press, 80-96.
- Leidner, J. L. (2006). *Toponym Resolution: A First Large-Scale Comparative Evaluation*. Informatics Research Report
  EDI-INF-RR-0839, University of Edinburgh. <https://www.inf.ed.ac.uk/publications/report/0839.html>.
