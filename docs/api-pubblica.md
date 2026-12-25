# API pubblica delle schede

Requisiti: REQ-NF-15 (schede, chiavi, limiti) e REQ-NF-16 (rete, passi comuni, ricerca nei testi: richiesta del 23
dicembre 2026, per il confronto con i passi di Textor). Richiesta del 22 dicembre 2026: leggere le schede da programma, in sola lettura e solo con una
chiave rilasciata dagli amministratori a un responsabile, senza che il traffico in entrata intasi il portale.

## Per chi usa l'API

L'indirizzo è `https://<portale>/api/pubblica/v1/`. Ogni richiesta porta la chiave nell'intestazione:

```sh
curl -H "Authorization: Bearer msn_…" "https://<portale>/api/pubblica/v1/schede/?q=Manfredi&tipo=persona"
```

La chiave è personale. Va tenuta su un server o in un programma proprio, non in una pagina web o in un repository. Una
chiave nell'indirizzo (`?chiave=…`) non è accettata, perché resterebbe nei registri dei server.

| Indirizzo | Che cosa dà |
|---|---|
| `/` | indirizzi, limiti della chiave, crediti |
| `/fonti/` | le fonti in uso, con curatore, portale e **licenza** |
| `/schede/` | elenco delle schede citate nelle fonti in uso |
| `/schede/<id>/` | una scheda: forme, anni, coordinate, identificativi, varianti, fonti, schede citate negli stessi passi, relazioni |
| `/schede/<id>/menzioni/` | dove è citata: forma, fonte, documento, data |
| `/schede/<id>/rete/` | le persone citate nelle stesse frasi con questa, e i legami tra loro |
| `/schede/<id>/insieme/<id>/` | le frasi in cui due schede sono citate insieme, con un estratto |
| `/passi/?q=…` | ricerca per parola nei testi delle fonti, con un estratto |

Parametri di `/schede/`:
- `q`: nome o forma, da 2 a 100 caratteri;
- `tipo`: `persona`, `luogo`, `gruppo`, `istituzione`;
- `fonte`: il numero di una fonte (anche per le menzioni);
- `identificata`: `si` o `no`;
- `ordine`: `menzioni` (predefinito) o `nome`;
- `pagina` e `per_pagina` (50, al più 100; anche per le menzioni).

Gli elenchi rispondono con `totale`, `pagina`, `per_pagina`, `pagine` e `risultati`.

**Rete.** `nodi` (`id`, `nome`, `tipo`, `menzioni`; per prima la persona cercata) e `legami` (`a`, `b`, `peso`: in quante
frasi sono citate insieme). I numeri sono quelli di Esplora con le scelte di partenza e raggio 1. Si mostrano al più 500
persone, le più legate: `nodi_totali` e `legami_totali` dicono quante sono in tutto. È vuota se la persona è esclusa dalle
reti. Parametri: `fonte`, `dal` e `al` (anni; un documento datato a un intervallo pesa per la sua parte).

**Passi comuni.** `totale` e i primi venti `passi`, con gli stessi parametri della rete.

**Ricerca nei testi.** `q` ha da 3 a 100 caratteri e al più otto parole, almeno una di tre lettere:
- `princeps Manfredus`: tutte e due le parole nello stesso passo;
- `manfr*`: ogni parola che comincia così (almeno tre lettere prima dell'asterisco);
- `"rex Sicilie"`: le parole di seguito.

Maiuscole e minuscole sono uguali. Le grafie e le desinenze no: `Manfredus` non trova *Manfredi* né *Maynfredus*; per
le desinenze serve l'asterisco. Parametri: `fonte`, `dal`, `al` (i documenti datati che toccano il periodo), `pagina`,
`per_pagina`. Si ottengono al più 1.000 passi: se `altri` è `true` ce ne sono di più, e la ricerca va ristretta.

Ogni passo ha `estratto` (300 caratteri al più), `fonte`, `documento` e `riferimento`. Per le edizioni di Textor
`riferimento` porta la chiave del testo (`testo`) e il riferimento DTS dell'unità (`unita`, per esempio `I.1`), per
ritrovare il passo senza confrontare i testi. Per le altre fonti è `null`.

**Dalle chiamate di Esplora.** Chi usa gli indirizzi di Esplora senza chiave può passare a questi (gli `id` sono gli stessi):

| Prima | Ora |
|---|---|
| `/api/esplora/persone/?q=…` | `/schede/?q=…&tipo=persona` |
| `/api/esplora/?persona=ID&raggio=1` | `/schede/ID/rete/` |
| `/api/esplora/legame/?a=ID&b=ID` | `/schede/ID/insieme/ID/` |

**Come leggere i dati.** `menzioni` conta passi, non importanza. `citata_con` dice che due schede sono nominate negli
stessi passi, non che si conoscessero. `provenienza` distingue il testo dell'edizione dalle inferenze automatiche
(`prov-inference`), `stato` dice se una relazione è stata verificata da uno studioso. Una scheda con `ricondotta_a` è una
variante: i conteggi completi sono nella scheda principale. Le relazioni sono al più 200, e `relazioni_totale` dice quante
sono in tutto.

**Date delle relazioni.** Ogni relazione ha in `date` tre intervalli, `fatto`, `documento` e `redazione`, con `da`, `a` e `certezza`
(vuota se nessuno la dichiara). Se `fatto.origine` è `documento` il passo non dice quando, e la data è quella del
documento ([tre-date.md](tre-date.md)).

**Licenza e citazione.** I dati derivati da una fonte seguono la licenza della fonte: va rispettata e citata, con il
curatore.

**Che cosa non c'è.** Il testo intero dei passi, che appartiene alle edizioni (solo estratti); i nomi di chi ha corretto, note e decisioni della
redazione; le relazioni rifiutate; le fonti disattivate.

| Risposta | Significato |
|---|---|
| 400 | parametro sbagliato; la risposta dice quale |
| 401 | chiave mancante, non valida, scaduta o revocata |
| 404 | la scheda non c'è (o non c'è più: vedi sotto), o è citata solo in fonti disattivate |
| 503 | la ricerca nei testi ha superato cinque secondi: va ristretta |
| 429 | troppe richieste: riprovare dopo i secondi scritti in `Retry-After` |

Le intestazioni `X-RateLimit-Remaining` e `X-RateLimit-Remaining-Day` dicono quante richieste restano. Conviene fare una
richiesta alla volta e tenere le risposte: restano valide cinque minuti (`Cache-Control`).

**Numeri delle schede.** Una scheda che nessuna fonte cita più può essere eliminata (pulizia notturna, REQ-AGG-11): il suo
numero dà 404 e non passa mai a un'altra scheda. Le schede citate nelle fonti in uso non si eliminano così.

## Per gli amministratori

**Amministrazione → Chiavi API.** Per rilasciare una chiave servono il **nome** e l'**indirizzo email** del responsabile.
Facoltativi: progetto o ente, ultimo giorno valido, limiti diversi da quelli predefiniti. La chiave compare una volta
sola: va copiata e mandata al responsabile per un canale privato. Il database ne conserva solo l'impronta SHA-256.

- **Revoca**: la chiave smette di valere dalla richiesta successiva. Resta scritto a chi era stata data.
- **Cancella**: toglie una chiave revocata o scaduta, con nome e indirizzo del responsabile, che sono dati personali.
- Di ogni chiave si vedono le richieste di oggi e l'ultimo uso (aggiornato al più una volta all'ora).

La chiave non apre altro: né l'API dell'interfaccia né l'amministrazione. Vale anche con il portale ad accesso riservato
(`MSN_ACCESSO_RISERVATO=True`). Se invece il portale è aperto a tutti, le stesse schede si leggono anche dall'API
dell'interfaccia (`/api/entita/`), senza chiave e senza questi limiti.

## Il traffico

Il portale ha pochi processi (tre, se non indicato): se l'API li occupasse tutti, chi usa il sito aspetterebbe. I limiti
sono su due livelli.

**1. nginx, prima di Django** (`frontend/nginx.conf`). Vale per tutte le richieste all'API, anche senza chiave:

| Tetto | Valore | Oltre |
|---|---|---|
| richieste contemporanee, in tutto | 2 (`MSN_API_CONTEMPORANEE`) | 429 |
| richieste al secondo, in tutto | 10, più 20 in fila | attesa, poi 429 |
| richieste al secondo da un indirizzo | 5, più 10 in fila | attesa, poi 429 |

Il primo è quello che protegge il sito: con tre processi e due richieste dell'API al più, uno resta sempre libero.
**`MSN_API_CONTEMPORANEE` deve restare minore di `MSN_WEB_PROCESSI`**: con 2 processi va messo a 1.

**2. Per ogni chiave**, contati nella cache condivisa: 60 richieste al minuto (`MSN_API_LIMITE_MINUTO`) e 5.000 al giorno
(`MSN_API_LIMITE_GIORNO`), modificabili per la singola chiave.

L'elenco usa gli stessi indici in cache delle Schede ([schede.md](schede.md)): una richiesta ripetuta non riconta le
menzioni. Se il traffico dell'API arriva al tetto, ne risente l'API, non il sito.

**Misura** del 22 dicembre 2026, con 30.000 schede e 400.000 menzioni sintetiche, tre processi, macchina con quattro
processori. È il tempo dell'elenco delle Schede per un utente del portale, mentre 40 client chiamano l'API senza pause:

| Situazione | Mediana | 95° percentile |
|---|---|---|
| nessun traffico sull'API | 66 ms | 257 ms |
| 40 client con chiave | 71 ms | 121 ms |
| 40 client senza chiave | 78 ms | 118 ms |
| 40 client con chiave, senza i tetti di nginx | 2.369 ms | 2.451 ms |

Rete, passi comuni e ricerca costano di più la prima volta, poi stanno in cache finché i dati non cambiano. Misure del 23
dicembre 2026 con 200.000 passi e 400.000 menzioni sintetiche:

| Richiesta | A freddo | In cache |
|---|---|---|
| rete di una persona citata poco | 44 ms | 9 ms |
| rete della persona più citata (4.111 persone) | 1.553 ms | 14 ms |
| la stessa persona da `/api/esplora/` | 6.906 ms | |
| passi comuni alle due più citate | 223 ms | 15 ms |
| ricerca di una parola frequente | 158 ms | 12 ms |

La ricerca usa un indice di PostgreSQL (`segmento_parole`, 33 MB su 200.000 passi). La configurazione è `simple`, che non
riduce le parole alla radice: PostgreSQL non ha un dizionario per il latino medievale.

Nella prova sotto carico ogni situazione dura dieci secondi: i numeri dicono l'ordine di grandezza. Un attacco distribuito che satura la rete o la
macchina non si ferma qui: servirebbe una protezione davanti al server.

## Codice

- `backend/apps/publicapi/`: `pubblica.py` (le viste), `passi.py` (rete, passi comuni, ricerca), `chiavi.py` (rilascio, riconoscimento, limiti), `gestione.py`
  (rilascio e revoca per gli amministratori, `/api/chiavi-api/`);
- `frontend/src/components/ChiaviApi.vue`.

Aggiungere un campo non cambia la versione. Togliere o rinominare un campo richiede `/v2/`.
