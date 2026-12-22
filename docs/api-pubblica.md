# API pubblica delle schede

Requisito: REQ-NF-15. Richiesta del 22 dicembre 2026: leggere le schede da programma, in sola lettura e solo con una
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

Parametri di `/schede/`:
- `q`: nome o forma, da 2 a 100 caratteri;
- `tipo`: `persona`, `luogo`, `gruppo`, `istituzione`;
- `fonte`: il numero di una fonte (anche per le menzioni);
- `identificata`: `si` o `no`;
- `ordine`: `menzioni` (predefinito) o `nome`;
- `pagina` e `per_pagina` (50, al più 100; anche per le menzioni).

Gli elenchi rispondono con `totale`, `pagina`, `per_pagina`, `pagine` e `risultati`.

**Come leggere i dati.** `menzioni` conta passi, non importanza. `citata_con` dice che due schede sono nominate negli
stessi passi, non che si conoscessero. `provenienza` distingue il testo dell'edizione dalle inferenze automatiche
(`prov-inference`), `stato` dice se una relazione è stata verificata da uno studioso. Una scheda con `ricondotta_a` è una
variante: i conteggi completi sono nella scheda principale. Le relazioni sono al più 200, e `relazioni_totale` dice quante
sono in tutto.

**Licenza e citazione.** I dati derivati da una fonte seguono la licenza della fonte: va rispettata e citata, con il
curatore.

**Che cosa non c'è.** Il testo dei passi, che appartiene alle edizioni; i nomi di chi ha corretto, note e decisioni della
redazione; le relazioni rifiutate; le fonti disattivate.

| Risposta | Significato |
|---|---|
| 400 | parametro sbagliato; la risposta dice quale |
| 401 | chiave mancante, non valida, scaduta o revocata |
| 404 | la scheda non c'è, o è citata solo in fonti disattivate |
| 429 | troppe richieste: riprovare dopo i secondi scritti in `Retry-After` |

Le intestazioni `X-RateLimit-Remaining` e `X-RateLimit-Remaining-Day` dicono quante richieste restano. Conviene fare una
richiesta alla volta e tenere le risposte: restano valide cinque minuti (`Cache-Control`).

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

Ogni prova dura dieci secondi: i numeri dicono l'ordine di grandezza. Un attacco distribuito che satura la rete o la
macchina non si ferma qui: servirebbe una protezione davanti al server.

## Codice

- `backend/apps/publicapi/`: `pubblica.py` (le viste), `chiavi.py` (rilascio, riconoscimento, limiti), `gestione.py`
  (rilascio e revoca per gli amministratori, `/api/chiavi-api/`);
- `frontend/src/components/ChiaviApi.vue`.

Aggiungere un campo non cambia la versione. Togliere o rinominare un campo richiede `/v2/`.
