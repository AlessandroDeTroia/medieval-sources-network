# Connettore Textor (CESURA)

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Il connettore legge l'esportazione TEI di un'edizione di [Textor](https://www.cesura.info/textor/): un `teiCorpus` per edizione, scaricabile da `sito.php?e=<edizione>&data=tei`. La mappatura dichiarativa è in `backend/rfm/config/textor.json`; il catalogo delle edizioni e lo scaricamento sono descritti in `docs/installazione.md` («Importare una fonte»).

## L'elenco delle edizioni

Il catalogo si legge da `/textor/api/v1/editions`, un'API pubblica e senza chiave, i cui indirizzi e risposte secondo Textor «restano gli stessi quando cambia l'interfaccia del sito». Per ogni edizione dà codice, titolo, autore, curatori, genere, secoli, DOI e data di aggiornamento; `count` dice quante sono, e il connettore rifiuta un elenco che ne contiene un numero diverso.

Fino al 24 dicembre 2026 il connettore leggeva le schede della pagina `/textor/biblioteca`. Textor, arrivato a 7.398 edizioni, vi mette solo le prime 60 e carica le altre a scorrimento: tutte le altre risultavano «non più elencate», non si potevano aggiornare e il controllo notturno le saltava. Le 7.396 schede lette quel giorno dalle pagine coincidono con l'API in titolo, curatori, periodo, DOI, sottotitolo e tipo. L'API non dice quanti testi ha un'edizione: nel catalogo resta la consistenza già nota.

## Come sono fatte le esportazioni (dicembre 2026)

Sono state esaminate cinque esportazioni: Pseudo Iamsilla, Saba Malaspina, Pier della Vigna, Studium di Napoli e Annales Cavenses.

- **Che cosa contiene un `teiCorpus`:**
  - un `standOff` con persone, luoghi e, in Saba Malaspina, gruppi (`listOrg`);
  - le pagine dell'editore (introduzione, nota al testo, statistiche del cursus), con `text/@type="pagina"`;
  - i testi dell'edizione, con `text/@type="testo"`: uno per la Pseudo Iamsilla, dieci libri per Saba Malaspina, 33 documenti per lo Studium.
- **Dove stanno i nomi:** non sempre sono figli diretti del paragrafo. Si trovano anche dentro le clausole del cursus (`seg type="cursus"`), dentro il lemma dell'apparato (`app/lem`) e dentro un altro nome («Fridericus … et Sicilie rex» con «Sicilie» annidato).
- **Che cosa non è testo della fonte:**
  - l'apparato: varianti (`rdg`) e note (`note`);
  - i numeri di pagina;
  - il grassetto e il corsivo (`hi`), che contengono numeri di capitolo o sunti dell'editore.
- **Le lettere di Pier della Vigna:** sono `div type="epistola"`. Il regesto dell'editore sta in `ab rend="regesto"` (sunto, manoscritti, edizione, «Reg.: RI …», «Dat.: …»).
- **Provenienza e certezza:** i nomi non hanno `@cert`, `@resp` o `@ana`, perché tutta la marcatura è del curatore dell'edizione (provenienza «prov-editorial»). Se compaiono, il connettore li importa (REQ-CON-03):
  - `@cert` sul nome dà la certezza della menzione; `unknown` vale «bassa», il livello più prudente. Un nome senza `@cert` vale «alta», come marcatura del curatore;
  - `@resp` diventa il nome di chi è descritto nell'intestazione con quell'`xml:id`. Senza `@resp` il responsabile è il curatore dell'edizione;
  - `@cert` su un `idno` dello `standOff` dà la certezza di quell'identificativo;
  - un valore fuori da TEI o un puntatore a nessuno aprono un'anomalia (`certezza_non_riconosciuta`, `responsabile_non_descritto`).

  Le statistiche della versione contano i nomi con `@cert` e con `@resp`: il giorno in cui Textor li esporterà, si vedrà da lì.

  Controllo del 23 dicembre 2026 sulle esportazioni di Textor 3.0.0: 16 edizioni, 11.690 nomi nei testi e nelle pagine dell'editore, nessuno con `@cert`, `@resp` o `@ana`. Textor scrive ora `@cert` su altri elementi: brani (`seg`), numeri di pagina (`pb`) e date nel testo (`date`, per esempio 22 negli Annales breves Terrae Sanctae), che non riguardano la certezza dei nomi e il connettore non importa.

## Che cosa legge il connettore

| | Prima (fino a dicembre 2026) | Ora |
| --- | --- | --- |
| Testi | il primo corpo con nomi (per lo Studium e Saba Malaspina era una pagina dell'introduzione o un solo libro) | tutti i testi di tipo «testo», nessuna pagina dell'editore |
| Nomi | solo figli diretti del paragrafo | anche annidati in `seg`, `lem`, `quote` o in un altro nome |
| Apparato | il testo delle varianti finiva nel testo | si tiene il lemma, varianti e note restano fuori |
| Gruppi | non letti | `orgName` → gruppo, dal `listOrg` con il suo `@role` |
| Relazioni | non lette | `relation` e `affiliation`, se l'edizione le marca (REQ-ARR-17, [relazioni-dalle-fonti.md](relazioni-dalle-fonti.md)); al 25 dicembre 2026 nessuna lo fa |
| Lettere | non distinte | ogni `div` con paragrafi è un'unità; le lettere con regesto diventano documenti con titolo, tipo, regesto e datazione dell'editore |
| Date | nessuna | «Dat.: …» del regesto: giorno, mese o anno, «ante» e «post» (un solo estremo), «?» e «ca.» (certezza bassa), «estate/autunno 1251» (certezza media) |

Menzioni lette dalle esportazioni del 6 dicembre 2026, prima e dopo il cambiamento. «Attese» sono i nomi nei testi, fuori da note, varianti e rilievi.

| Edizione | Prima | Ora | Attese | Unità | Documenti datati |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pseudo Iamsilla | 2391 | 2966 | 2966 | 8 | – |
| Saba Malaspina | 173 | 2329 | 2329 | 181 | – |
| Pier della Vigna | 368 | 473 | 473 | 134 lettere | 94 su 134 |
| Studium di Napoli | 7 | 219 | 219 | 33 | – |
| Annales Cavenses | 441 | 693 | 693 | 2 | – |

Le etichette delle sezioni delle edizioni con un solo testo restano quelle di prima («book 3», «chapter 2»), quindi la regola di coreferenza della Pseudo Iamsilla vale ancora. Nelle edizioni con più testi l'etichetta comincia con il nome del testo: «liber01 3», «doc04bis 1».

Una data con un solo estremo («ante 26 aprile 1247») si colloca, nella linea del tempo di Esplora, all'estremo noto.

## Versioni già importate

I cambiamenti valgono per le versioni importate da ora in poi. Una versione già presente con lo stesso contenuto non viene rielaborata: per applicare la nuova lettura alla Pseudo Iamsilla della copia del 2 dicembre serve rieseguire l'elaborazione su quell'originale (REQ-ARR-05, ancora parziale).

## Riferimenti

- Library of Congress (2019). *Extended Date/Time Format (EDTF) Specification*.
- TEI Consortium. *TEI P5: Guidelines for Electronic Text Encoding and Interchange*, capp. 12 (apparato critico), 13 (nomi) e 16 (`standOff`).

## Proposte verso Textor (analisi del 18 dicembre 2026)

Textor 2.0.26 documenta nella pagina [API](https://www.cesura.info/textor/api) un'interfaccia per **proporre**
correzioni, marcature e suggerimenti ai curatori. Nessuna proposta cambia un'edizione da sola: i curatori la
approvano, anche modificandola, o la rifiutano. Ciò che segue riassume quella pagina e le prove fatte senza chiave.
Non abbiamo inviato proposte.

**Accesso.** Serve una chiave del sistema, chiesta alla redazione di CESURA, inviata come
`Authorization: Bearer txp_…`. Ogni chiave apre solo alcune funzioni (invio e consultazione, o solo
consultazione) e può scadere. Senza chiave sia `GET` sia `POST /textor/api/v1/proposals` rispondono 401 con
`{"error": "Chiave mancante o non valida…", "status": 401}` (verificato). Secondo la documentazione, una chiave
scaduta, sospesa o non abilitata dà 403 con la spiegazione.

**Invio.** `POST /textor/api/v1/proposals`, in JSON:

```json
{"edition": "…", "id": "…", "note": "…",
 "items": [{"type": "correction|markup|suggestion", "document": "edizione/chiave", "ref": "1.2",
            "find": "…", "replace": "…", "occurrence": 1, "note": "…"}]}
```

- `id` è l'identificativo della proposta nel sistema che la invia: la stessa proposta inviata due volte si
  registra una volta sola.
- `ref` è il passo come nell'API DTS: sezione e unità.
- `find` è il testo TEI da sostituire e `replace` il nuovo testo. Per una marcatura, `replace` è lo stesso testo
  con gli elementi TEI: le parole non devono cambiare.
- `occurrence` sceglie tra più occorrenze nel passo.

**Stato.** `GET /textor/api/v1/proposals?id=…`, `?ext=…` o `?since=AAAA-MM-GG` restituisce le proprie proposte con
la decisione su ogni voce: `pending`, `applied`, `accepted`, `rejected`, `duplicate`, `already_applied`,
`already_present`. Le voci uguali a proposte già applicate o in attesa non tornano ai curatori.

### Il riferimento dei passi (REQ-CON-10)

Nell'API DTS il riferimento è la sezione più il numero dell'unità. In Pietro da Eboli, per esempio, `I.1` è il verso
`<l n="1">` della *particula* I, e `dts.php?route=navigation&resource=pietro-da-eboli&down=2` elenca 1747
riferimenti. All'importazione ogni passo (`Segment.riferimento`) conserva:

- `testo`: la chiave del testo, per le edizioni con più testi (`raccolta/epistola-2`);
- `ref`: i primi due `@n` del percorso `div`/`p`/`l`/`ab` fino all'unità, uniti da un punto (`I.1`);
- `p` e `inizio`: il paragrafo dentro l'unità e dove il passo comincia nel suo testo.

Le versioni importate prima si completano senza reimportare, rileggendo l'originale conservato. Finché mancano, le
loro citazioni, nomi e date sono nella scheda **«Verso Textor»** ma non si possono scegliere: Textor non saprebbe
dove applicarli. In cima alla scheda un avviso per ogni fonte dice quanti passi sono senza riferimento. Il pulsante
**«Aggiorna i riferimenti dei passi»** li riempie con un lavoro in coda, che si segue nelle Attività; la scheda si
aggiorna da sola quando il lavoro finisce. Lo stesso lavoro da riga di comando:

```bash
docker compose exec web python manage.py riferimenti_dei_passi   # tutte le versioni di Textor; --fonte <slug> per una sola
```

Un passo il cui testo non è più uguale a quello che il connettore legge oggi resta senza riferimento: il comando li
conta («passi con testo diverso, da rielaborare») e la versione va rielaborata (REQ-ARR-05). L'avviso nella scheda
riporta l'esito dell'ultimo aggiornamento e, se restano passi senza riferimento, il comando di rielaborazione
(`rielabora_versione --fonte <slug>`).

**Limite di Textor.** Le route `navigation` e `document` di DTS espongono solo il **primo testo** di un'edizione con
più testi: gli altri non hanno un indirizzo DTS. Le proposte sugli altri testi indicano comunque `document`
(`edizione/chiave`) e `ref`, ma il portale non può controllarle sul TEI pubblicato.

### La chiave nel portale (REQ-CON-12)

La chiave si inserisce nella pagina **Amministrazione**, scheda «Moduli», aprendo il connettore «textor»: sotto le
opzioni c'è il riquadro «Chiave per le proposte», visibile solo agli amministratori. È **facoltativa**: l'importazione
delle edizioni da Textor non la usa, serve solo per le proposte, che si scelgono e si inviano nella scheda
«Verso Textor» (vedi sotto). La chiave è trattata come una password:

- **Inserita, non si rilegge.** Il campo è di tipo password e si svuota dopo il salvataggio. Nessuna risposta
  dell'API contiene la chiave, nemmeno per gli amministratori. Resta un indizio per riconoscerla: l'inizio fino al
  trattino basso e le ultime quattro cifre (`txp_…f3a9`), con chi l'ha salvata e quando. Per cambiarla se ne inserisce
  una nuova; si può anche togliere.
- **Cifrata nel database** con Fernet, dalla libreria `cryptography`: AES-128 in CBC con autenticazione HMAC-SHA256
  ([specifica](https://github.com/fernet/spec)). La chiave di cifratura sta fuori dal database: è
  `MSN_CHIAVE_CIFRATURA` oppure, se manca, una chiave ricavata dalla `DJANGO_SECRET_KEY` con HKDF-SHA256 (RFC 5869).
  Chi ha solo una copia del database non legge la chiave. Come impostarla e cambiarla: docs/installazione.md.
- **Fuori dall'amministrazione di Django** e dai registri. Le funzioni che la maneggiano sono segnate come
  sensibili, così i rapporti d'errore di Django non la riportano.
- **Va solo a Textor**, all'indirizzo configurato (`MSN_TEXTOR_API`, predefinito
  `https://www.cesura.info/textor/api/v1`), nell'intestazione `Authorization: Bearer`. I reindirizzamenti non si
  seguono, perché porterebbero l'intestazione altrove. Lo User-Agent non contiene recapiti personali.

**Verifica.** «Verifica su Textor» chiede le proprie proposte dal giorno corrente
(`GET /proposals?since=AAAA-MM-GG`), una lettura che non cambia nulla. L'esito si registra con la spiegazione:

| Risposta | Esito | Che cosa fare |
| --- | --- | --- |
| 200 | funziona | nulla: la consultazione è abilitata |
| 401 | rifiutata | chiave mancante o ritirata: ricopiarla intera, o chiederne una nuova |
| 403 | non accettata | scaduta, sospesa o non abilitata: chiedere alla redazione (secondo Textor il rinnovo non cambia la chiave) |
| rete | Textor non risponde | riprovare più tardi |

Il messaggio d'errore di Textor si riporta tra virgolette. La verifica non si ripete da sola. Una nuova chiave va
verificata di nuovo.

L'abilitazione all'invio si vedrà al primo invio vero: una chiave può aprire la sola consultazione, e non si mandano
proposte di prova.

### Che cosa proporre, e che cosa no

| Nel portale | Verso Textor |
| --- | --- |
| menzione inferita convalidata, scheda dello stesso `standOff` | `markup` |
| menzione inferita convalidata, scheda di altra provenienza | `suggestion` |
| data nel testo accettata (REQ-ARR-32) | `suggestion`, con la clausola e l'esito dell'indizione |
| unione di schede accettata, identificazione Wikidata | `suggestion` |
| correzione del testo | nessuna: il portale non modifica il testo delle fonti (REQ-CON-04) |

### Le proposte dal portale (REQ-CON-11)

Nella pagina **Amministrazione**, scheda **«Verso Textor»** (solo amministratori), sono elencate le candidate:
ciò che il portale ha deciso sulle edizioni di Textor in uso e non ha ancora inviato. Sono di dieci tipi.

| Nel portale | Verso Textor |
| --- | --- |
| marcatura proposta su una citazione e accettata (REQ-MOD-11), scheda dello `standOff` | `markup` |
| nome non marcato trovato dall'arricchitore e convalidato, scheda dello `standOff` | `markup` |
| gli stessi, con una scheda che non è nello `standOff` dell'edizione | `suggestion` |
| data nel testo accettata (REQ-ARR-32) | `suggestion`, con l'intervallo, la clausola e l'esito dell'indizione |
| unione accettata di due voci dello `standOff` | `suggestion` sul primo passo della prima, con i due `@xml:id` |
| identificazione con Wikidata di una voce dello `standOff`, se l'edizione non la riporta già | `suggestion` |
| nome che l'edizione marca, ricondotto a un'altra scheda o rifiutato | `suggestion` sul passo |
| voci dell'indice unite in Revisione, senza una proposta; nomi senza voce ricondotti a una voce | `suggestion` su un passo d'esempio |
| voce del tipo sbagliato, per esempio un luogo marcato come persona | `suggestion` su un passo d'esempio |
| relazione marcata dall'edizione, corretta o rifiutata (REQ-ARR-17) | `suggestion` sul passo |
| segnalazione dei controlli, rivista (data di un documento, marcatura sospetta, difetto del file) | `suggestion` sul passo, o sul primo passo del documento |
| correzione del testo | nessuna: il portale non modifica il testo delle fonti (REQ-CON-04) |

Le ultime cinque righe della tabella, prima della correzione del testo, sono le stesse decisioni del file
[per i curatori](correzioni-curatori.md) (REQ-ARR-06): entra ciò che gli altri tipi non propongono già, e ciò che si invia è
segnato nel file con l'esito. Partono sempre come suggerimento con la nota (che cosa dice l'edizione, la proposta, il
motivo), senza `find` né `replace`: decidono i curatori come cambiare il TEI. Ciò che riguarda l'edizione intera, come i
metadati mancanti, non ha un passo; la documentazione di Textor non dice se `ref` si può omettere, quindi la riga resta
nell'elenco ma non si può scegliere, e si manda con il file.

Non si propone ciò che non vale più: un'unione accettata e poi annullata, una marcatura accettata e poi rifiutata, una
decisione in conflitto con la fonte aggiornata (REQ-AGG-05), finché non si scioglie.

Per una marcatura, `find` è il **TEI dell'unità**, non il testo piano del portale: si prende dall'originale importato
e si scrive con le entità XML (`&amp;`). `occurrence` conta le volte che `find` compare nel TEI dell'unità prima del
punto marcato. `replace` è lo stesso testo dentro `persName`, `placeName` o `orgName` con `@ref="#xml:id"`. Un nome
che nell'edizione è già marcato, o che attraversa elementi TEI, non diventa `markup`: la riga lo dice e non si può
scegliere.

**Scegliere.** Si filtra per tipo, per fonte e per testo. Si sceglie una voce, alcune, tutte quelle mostrate o tutte
quelle dei filtri (al più 1000 per invio).

**Anteprima.** Mostra le richieste esatte, una per edizione e al più 100 voci ciascuna, con il JSON che partirebbe
e le voci escluse con il perché. Le marcature del primo testo si controllano sul TEI che Textor pubblica con DTS: se
`find` vi compare un numero diverso di volte che nella versione importata, l'edizione è cambiata, la voce esce e
l'edizione va reimportata. Se DTS non risponde, la voce resta «non verificabile» e parte comunque; i curatori la
vedono prima di applicarla. Il controllo si fa su al più 30 unità per anteprima.

**Conferma, ogni volta.** «Invia a Textor» si abilita solo con la spunta «Ho controllato», e manda l'impronta
dell'anteprima (SHA-256 dei corpi). Se nel frattempo la richiesta è cambiata, il server non invia nulla (409) e
l'anteprima va rifatta. L'invio riusa i controlli DTS dell'anteprima, conservati in cache per mezz'ora, così una
risposta lenta di DTS non cambia ciò che parte.

**Identificativo stabile.** L'`id` della proposta è `msn-` più 20 cifre esadecimali dello SHA-256 dell'edizione
e delle voci scelte. Una voce già inviata non torna tra le candidate. Se Textor non risponde o dà un errore, l'invio
resta «non inviato»: si può **riprovare**, con lo stesso identificativo e con una nuova conferma, oppure
**annullare**, e le voci tornano tra le candidate. Un rifiuto (401, 403, 4xx) si registra con il messaggio di Textor.

**Tempi.** L'elenco delle candidate legge una volta, all'inizio, le chiavi delle voci dello `standOff`, gli
identificativi Wikidata e le unioni tra schede; non una lettura per scheda. Sulla base di sviluppo si passa da 6.634
query e 5,8 s a 12 query e 0,05 s, con le stesse candidate. Su una base di prova con 20 edizioni sintetiche e
24.000 schede si passa da 9.000 query e 31 s a 11 query e 0,25 s. Prima, su una base più grande o su un server più
lento, la pagina poteva superare il tempo massimo di una richiesta (120 secondi) e restare su «Carico…». La
citazione di una riga si cerca solo quando la riga si mostra o si invia. I tipi che vengono dalle correzioni per i curatori
si leggono edizione per edizione: su 20 edizioni sintetiche con 24.000 schede e 120.000 menzioni l'elenco passa da 0,13 a
1,6 s (26 dicembre 2026, base di prova).
Le segnalazioni riviste si leggono insieme e non una alla volta: con 80 edizioni sintetiche, 48.000 schede e 3.200
segnalazioni riviste l'elenco passa da 31 a circa 7 s (27 dicembre 2026, base di prova). Prima bastavano molte segnalazioni
riviste per superare i 120 secondi su un server più lento.

### L'esito delle proposte (REQ-CON-13)

Ogni notte, un'ora prima dell'aggiornamento delle fonti, e a richiesta con «Leggi l'esito da Textor», il portale
chiede le proprie proposte con `GET /proposals?since=` dal giorno del primo invio aperto. Quelle che la risposta
non contiene si chiedono una per una con `?ext=<id>`. L'esito di ogni voce si registra con l'eventuale nota del
curatore, e gli amministratori ricevono un avviso quando almeno una voce è stata decisa. Senza chiave il lavoro notturno non fa nulla.

```bash
docker compose exec web python manage.py stato_textor            # la stessa lettura, da riga di comando
docker compose exec web python manage.py stato_textor --mostra   # com'è fatta la risposta di Textor
```

`--mostra` serve a verificare il formato, che Textor non documenta. Stampa la risposta data all'invio e quelle di
`GET /proposals` con `since`, `ext` e `id`, senza registrare nulla. Restano nomi dei campi, numeri, date, esiti e
identificativi delle proposte; ogni altro testo diventa «testo, N caratteri». La chiave non compare. Il risultato si
può quindi copiare e mandare a chi sviluppa il portale.

Quando una voce è `applied`, la nuova versione dell'edizione si reimporta in coda (REQ-CON-08). La marcatura del
curatore arriva con provenienza editoriale, e l'arricchitore dei nomi non marcati non ripropone ciò che è già
marcato.

**Limiti.**

- **Il formato della risposta non è documentato da Textor** (ricontrollato il 23 dicembre 2026 su Textor 3.0.0:
  pagina API, scheda tecnica, presentazione e risposta di `/api/v1/`). Quello qui sotto viene da risposte vere. Se
  l'elenco `proposals` manca, la lettura si ferma con un errore e non registra nulla.
- **Esiti mai visti in una risposta vera:** `rejected`, `duplicate`, `already_applied` e `already_present`. Sono nella
  documentazione di Textor e si leggono dallo stesso campo degli altri.
- **Le prove automatiche simulano Textor**, con il formato delle risposte vere. Non si mandano proposte di prova.

**Il formato delle risposte.** Letto il 23 dicembre 2026 su dodici proposte vere (55 voci: 29 `applied`, 8 `accepted`,
18 `pending`), con `stato_textor --mostra`:

```json
{"version": 1, "system": "…", "count": 1, "proposals": [
  {"id": 66, "external_id": "msn-…", "status": "open|closed", "received": "2026-12-23 18:03:55", "closed": null,
   "items": [{"index": 0, "id": 2171, "status": "pending", "type": "…", "document": "…", "ref": "…",
              "decided_at": null, "note": "", "modified": false}]}]}
```

- `POST` risponde 201 con la sola proposta, nella stessa forma, più `version` e `already_received`.
- `?ext=` vuole il nostro identificativo, `?id=` il numero di Textor: con il nostro risponde 404.
- `index` conta da 0, nell'ordine della richiesta. Le voci si riconoscono da lì, la proposta da `external_id`.
- `status` della proposta è `closed` quando i curatori hanno finito. Da allora il portale non la chiede più, anche se
  una voce è `accepted` e non `applied`.
- `modified` dice che i curatori hanno cambiato la voce prima di approvarla. La scheda «Verso Textor» lo mostra, con
  il giorno della decisione (`decided_at`, senza fuso orario dichiarato).
