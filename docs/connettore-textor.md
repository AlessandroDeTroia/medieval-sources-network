# Connettore Textor (CESURA)

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Il connettore legge l'esportazione TEI di un'edizione di [Textor](https://www.cesura.info/textor/): un `teiCorpus` per edizione, scaricabile da `sito.php?e=<edizione>&data=tei`. La mappatura dichiarativa è in `backend/rfm/config/textor.json`; il catalogo delle edizioni e lo scaricamento sono descritti in `docs/installazione.md` («Importare una fonte»).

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
- **Provenienza e certezza:** i nomi non hanno `@cert`, `@resp` o `@ana`, perché tutta la marcatura è del curatore dell'edizione (provenienza «prov-editorial»). Se in futuro `@cert` e `@resp` comparissero, il connettore li importa.

## Che cosa legge il connettore

| | Prima (fino a dicembre 2026) | Ora |
| --- | --- | --- |
| Testi | il primo corpo con nomi (per lo Studium e Saba Malaspina era una pagina dell'introduzione o un solo libro) | tutti i testi di tipo «testo», nessuna pagina dell'editore |
| Nomi | solo figli diretti del paragrafo | anche annidati in `seg`, `lem`, `quote` o in un altro nome |
| Apparato | il testo delle varianti finiva nel testo | si tiene il lemma, varianti e note restano fuori |
| Gruppi | non letti | `orgName` → gruppo, dal `listOrg` con il suo `@role` |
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

### Che cosa manca al portale

1. **Il riferimento del passo (REQ-CON-10).** Nell'API DTS il riferimento è la sezione più il numero dell'unità.
   In Pietro da Eboli, per esempio, `I.1` è il verso `<l n="1">` della *particula* I, e
   `dts.php?route=navigation&resource=pietro-da-eboli&down=2` elenca 1747 riferimenti, da `Guardia` a `I.1` e
   oltre. Il connettore oggi divide il testo in frasi (`Segment`) e conserva solo un'etichetta di sezione
   («book 3», «liber01 3»). Non conserva il numero dell'unità né la chiave del testo nelle edizioni con più
   testi. Senza questi dati non si può indicare a Textor dove sta la parola.
2. **Il testo TEI del passo.** `find` deve essere il TEI dell'unità, non il testo piano del portale. Per esempio
   il verso I.1 contiene `<lb …/>` e i nomi già marcati. Il connettore dovrà prendere il frammento da
   `dts.php?route=document&resource=…&ref=…` subito prima dell'invio e controllare che `find` vi compaia.
3. **Il bersaglio della marcatura.** Le schede importate da Textor conservano già l'identificativo dello
   `standOff` dell'edizione (`<fonte>#Rug2`). Una menzione inferita (docs/non-marcati.md) e convalidata si può
   quindi proporre come `markup` con `<persName ref="#Rug2">…</persName>`. Per una scheda che non viene da
   quell'edizione non c'è un `@ref` da usare: in quel caso si invia un `suggestion` con la nota e l'eventuale
   Wikidata.
4. **La chiave (REQ-CON-12).** Fatto: si inserisce nelle opzioni del connettore «textor» ed è conservata cifrata (vedi sotto).

### La chiave nel portale (REQ-CON-12)

La chiave si inserisce nella pagina **Amministrazione**, scheda «Moduli», aprendo il connettore «textor»: sotto le
opzioni c'è il riquadro «Chiave per le proposte», visibile solo agli amministratori. È **facoltativa**: l'importazione
delle edizioni da Textor non la usa, serve solo per le proposte. Non c'è una scheda a parte: ne servirà una solo
quando il portale invierà davvero proposte, e allora si dovrà poter scegliere che cosa inviare (tutto, una parte, una
sola modifica, una fonte) con una conferma a ogni invio. Il vecchio indirizzo `?scheda=textor` apre il connettore.
La chiave è trattata come una password:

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

Limiti noti:

- **L'invio.** Una chiave può essere abilitata alla sola consultazione. L'abilitazione all'invio si vedrà al primo
  invio vero (REQ-CON-11): non si mandano proposte di prova.
- **Lo stato delle proposte (REQ-CON-13).** La pagina di Textor non descrive il formato della risposta di
  `GET /proposals`. La lettura dello stato si scriverà sulla prima risposta vera, con la chiave.

### Che cosa proporre, e che cosa no

| Nel portale | Verso Textor |
| --- | --- |
| menzione inferita convalidata, scheda dello stesso `standOff` | `markup` |
| menzione inferita convalidata, scheda di altra provenienza | `suggestion` |
| data nel testo accettata (REQ-ARR-32) | `suggestion`, con la clausola e l'esito dell'indizione |
| unione di schede accettata, identificazione Wikidata | `suggestion` |
| correzione del testo | nessuna: il portale non modifica il testo delle fonti (REQ-CON-04) |

Si invia solo ciò che un amministratore ha deciso, dopo l'anteprima della richiesta (REQ-CON-11). Lo stato si
legge periodicamente (REQ-CON-13). Quando Textor applica una voce, la nuova versione dell'edizione si reimporta:
la marcatura del curatore, con provenienza editoriale, prende il posto della menzione inferita.
