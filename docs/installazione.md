# Installazione, copia e aggiornamento

Medieval Sources Network si installa con Docker Compose. Lo stack è lo stesso in sviluppo, nel collaudo e in produzione (REQ-NF-07):

| Servizio | Ruolo |
|---|---|
| `db` | PostgreSQL 16 con PostGIS |
| `valkey` | Coda dei lavori (compatibile Redis) |
| `migrate` | Applica le migrazioni a ogni avvio, poi termina |
| `web` | Django e l'API (gunicorn) |
| `worker` | Celery: importazioni, controlli, calcolo delle reti |
| `beat` | Celery beat: controlli notturni pianificati |
| `frontend` | Interfaccia Vue servita da nginx, che inoltra `/api`, `/admin` e `/static` a `web` |

Il repository contiene solo il codice e, per le prove, le edizioni sintetiche dei test. Le fonti reali si importano dopo l'installazione, oppure si ripristinano da una copia (vedi [Copia e ripristino](#copia-e-ripristino)).

## Requisiti

- Docker Engine 24 o successivo, con il plugin Compose v2 (`docker compose`)
- 4 GB di memoria consigliati (2 GB bastano con un solo processo per i lavori in coda, vedi [Memoria](#memoria)) e
  qualche GB di disco: la base di dati e l'archivio degli originali crescono con le fonti
- Per la pubblicazione: un nome di dominio e un proxy che termina HTTPS (Caddy, Traefik, nginx…)

## 1. Configurazione

```sh
git clone https://github.com/AlessandroDeTroia/medieval-sources-network.git
cd medieval-sources-network
cp .env.example .env
```

In `.env` vanno cambiati almeno:

| Variabile | Cosa mettere |
|---|---|
| `DJANGO_SECRET_KEY` | Una stringa casuale di almeno 50 caratteri: `python3 -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `POSTGRES_PASSWORD` | Una password robusta per la base di dati |
| `DJANGO_ALLOWED_HOSTS` | I nomi con cui si raggiunge il portale, più `web` (per i controlli interni): `fonti.example.org,web` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | L'indirizzo completo del portale: `https://fonti.example.org` |
| `MSN_PORT` | La porta dell'interfaccia sull'host (8080 se non indicata). Con un proxy HTTPS sulla stessa macchina: `127.0.0.1:8080`, vedi sotto |

Con `DJANGO_DEBUG=False`, il valore predefinito, gunicorn e i processi Celery **non partono** se la chiave segreta è quella di esempio o è debole. Nei registri compare «Avvio in produzione rifiutato» con il motivo. I criteri sono quelli del controllo di sicurezza di Django (almeno 50 caratteri e almeno 5 caratteri diversi) più i valori di esempio del progetto. La chiave firma sessioni, token CSRF e collegamenti di reimpostazione delle password: chi la conosce può falsificarli.

## 2. Primo avvio

```sh
docker compose up -d --build
docker compose ps                                  # web deve risultare «healthy»
docker compose exec web python manage.py createsuperuser
```

L'interfaccia è su `http://localhost:8080` (o la porta di `MSN_PORT`). L'amministrazione è su `/admin/`. La verifica di salute è su `/api/salute/`: risponde `{"stato": "ok", "database": true}`. Docker la usa per sapere quando `web` è pronto, e la può usare anche un sistema di monitoraggio.

Per provare il portale senza fonti reali:

```sh
docker compose exec web python manage.py carica_dati_di_prova
```

Il comando importa le due edizioni sintetiche dei test, una per connettore (Textor e Mezzogiorno medievale), e calcola una rete di persone. Le fonti si riconoscono dallo slug `prova-…` e dal titolo `[prova]`, e si cancellano dall'amministrazione. Il comando si può ripetere senza creare duplicati.

### Installazione di prova con accesso riservato

Per un'installazione destinata ai soli tester:

```
MSN_ACCESSO_RISERVATO=True
```

in `.env`, poi `docker compose up -d`. Chi apre il portale senza aver fatto l'accesso vede solo la pagina di accesso, e l'API risponde 401 a ogni richiesta. Restano raggiungibili soltanto:

- la verifica di salute (`/api/salute/`);
- l'attribuzione del progetto (`/api/progetto/`);
- le richieste che servono per entrare (`/api/sessione/`).

Un account per ogni tester:

```sh
docker compose exec web python manage.py crea_tester mario --email mario@example.org
```

Il comando stampa una password casuale una sola volta: va comunicata al tester per un canale privato. Rieseguito con lo stesso nome, genera una nuova password. Gli account dei tester non entrano nell'amministrazione e si disattivano da `/admin/` (campo «Attivo»).

#### Esplora, schede e fonti aperte a tutti

Con l'accesso riservato si possono aprire a tutti, in sola lettura, una o più di queste sezioni:

| Sezione | Che cosa apre |
|---|---|
| `esplora` | Esplora (REQ-NF-14) |
| `schede` | l'elenco delle schede e la pagina di ognuna (REQ-NF-23) |
| `fonti` | «Fonti e corpus» e il lettore del testo (REQ-NF-23) |


```
MSN_ACCESSO_RISERVATO=True
MSN_SEZIONI_PUBBLICHE=esplora,schede,fonti
```

poi `docker compose up -d`. Per chiudere una sezione basta toglierla dalla riga e ripetere il comando; con la riga vuota è
chiuso tutto.

Chi non ha fatto l'accesso:

- arriva alla pagina iniziale, «Il progetto» (la presentazione del portale, REQ-UI-49), e nel menu vede solo quella, le
  sezioni aperte e «Accedi»;
- usa Esplora come chi ha un account, nelle due modalità: domande, filtri, grafo, mappa, linea del tempo, livelli delle
  relazioni, passi di un legame, misure, citazione e scheda di ciò che vede; per scaricare la rete serve un account (`esporta.md`);
- cerca e filtra le schede e legge menzioni, relazioni e dati degli archivi esterni; non vede la sezione «Decisioni» né alcun
  comando per proporre o correggere;
- vede l'elenco delle fonti con curatori, periodo, contenuto e licenza, e legge il testo delle edizioni la cui licenza lo
  permette;
- non vede reti salvate, decisioni personali né collegamenti alle sezioni chiuse: i nomi e le fonti restano scritti,
  senza collegamento; ogni altra pagina porta alla pagina di accesso.

Il server lo garantisce, non solo l'interfaccia. Senza accesso l'API risponde soltanto alle richieste GET di questi
indirizzi, confrontati per intero (non per prefisso):

| Indirizzo | Che cosa dà |
|---|---|
| `/api/esplora/` | la rete, le misure, la linea del tempo e i luoghi dell'ambito scelto |
| `/api/esplora/ambito/` | portali, tipi di fonte, raccolte ed edizioni attive tra cui scegliere |
| `/api/esplora/persone/` | la ricerca di una persona nell'ambito |
| `/api/esplora/legame/` | i passi in cui due schede sono citate insieme |
| `/api/esplora/relazioni/` | le relazioni di una scheda, senza le rifiutate, senza chi le ha decise e senza le note della revisione |
| `/api/esplora/documentazione/` | numero, tipi e archivi dei documenti per periodo, accanto alla rete |
| `/api/multilivello/`, `/api/livelli/` | i livelli delle relazioni e il loro vocabolario |
| `/api/entita/`, `/api/entita/faccette/` | con `schede`: l'elenco e i conteggi dei filtri |
| `/api/entita/<id>/`, con `profilo/`, `menzioni/`, `esterni/`, `presenze/`, `linea/` | con `schede`: una scheda e le sue parti |
| `/api/atti/` | con `schede`: gli atti con i partecipanti per ruolo |
| `/api/fonti/panoramica/` | con `fonti`: l'elenco delle fonti |
| `/api/versioni/<id>/testo/`, `/api/versioni/<id>/indice/` | con `fonti`: il testo e l'indice dei documenti |

Schede e fonti hanno gli stessi indirizzi di chi ha un account, ma a un visitatore rispondono con meno dati
(`backend/config/pubblico.py`):

- **schede**: solo quelle citate nelle fonti in uso; degli attributi solo quelli di un elenco chiuso (categoria, ruolo, titolo e il
  segno «esclusa dalle reti»), quindi niente note, motivi o storia delle correzioni; niente identificativi messi da parte;
  niente relazioni rifiutate o rinviate; dagli archivi esterni solo i dati letti o accettati, senza proposte né nomi di
  chi ha deciso. Resta visibile se la scheda è «rivista» o «da rivedere»: dice quanto fidarsi;
- **fonti**: solo quelle attive e importate, senza stato della revisione, esito dei controlli e motivi;
- **testi**: solo la versione in uso, e solo se l'edizione dichiara una licenza Creative Commons o il pubblico dominio. Le
  altre restano nell'elenco con il rimando al portale d'origine. In testa al testo stanno sempre titolo, curatori,
  licenza e rimando all'edizione. Il nome di chi ha proposto o accettato una marcatura non esce.

La licenza è quella scritta nella scheda della fonte o, se manca, quella dichiarata nel TEI. Le edizioni della biblioteca di Textor
sono in CC BY-NC-SA 4.0 ([licenza](https://www.cesura.info/textor/licenza); controllate una per una il 23 dicembre 2026);
[Mezzogiorno medievale](https://mezzogiornomedievale.unina.it/) dichiara CC BY-NC-SA 4.0 per testi e dati, con alcune edizioni in
CC BY 4.0; openMGH è in CC BY 4.0. Il portale è gratuito e senza pubblicità: chi lo usa per scopi commerciali deve
rivedere questa scelta.

Ogni scrittura (anche salvare una rete) e ogni altro indirizzo rispondono 401, come prima. Le fonti disattivate e le
versioni non in uso restano fuori come per tutti. Le letture senza accesso sono limitate per indirizzo, 300 al minuto
se non indicato (`MSN_LETTURE_PUBBLICHE`, per esempio `120/min`): i calcoli di Esplora costano, e una sola persona ne
fa poche decine al minuto. Le risposte in cache hanno un tetto di memoria (`MSN_CACHE_MEMORIA`, 512 MB): oltre, si scartano le
meno usate. Nei motori di ricerca entrano la pagina iniziale e le sezioni aperte, tranne le schede quasi vuote (vedi
`docs/seo.md`).

Se una sezione resta chiusa, `/api/sessione/` dice che cosa legge il server: con `"sezioni_pubbliche":[]` la variabile non
arriva al servizio `web` o non nomina una sezione che si può aprire. Si controlla con

```sh
docker compose exec web printenv MSN_ACCESSO_RISERVATO MSN_SEZIONI_PUBBLICHE
docker compose exec web python manage.py check
```

Il primo comando deve stampare `True` ed `esplora`; se non stampa nulla, la riga non è nel file `.env` letto da Compose
(quello nella cartella del repository, o quello indicato da `MSN_ENV_FILE`) oppure i servizi non sono stati ricreati
dopo averla aggiunta (`docker compose up -d`). Spazi, virgolette e maiuscole intorno al nome si ignorano; un nome che
non si può aprire è segnalato dal secondo comando (avviso `msn.W001`).

I tentativi di accesso sono limitati per indirizzo: 10 al minuto, modificabili con `MSN_TENTATIVI_ACCESSO`, per esempio `5/min`. Per riconoscere l'indirizzo vero di chi si collega, `MSN_PROXY_INTERMEDI` deve dire quanti proxy ci sono davanti a Django:

- `1` se si raggiunge direttamente l'interfaccia;
- `2` con un proxy HTTPS (Caddy…) davanti, come nella sezione seguente.

Con un valore troppo alto, chi si collega direttamente può falsificare il proprio indirizzo.

## 3. Pubblicazione con HTTPS

Il contenitore `frontend` parla HTTP. Davanti va un proxy che gestisce il certificato. Con Caddy, per esempio:

```
fonti.example.org {
    reverse_proxy localhost:8080
}
```

Poi, in `.env`:

```
MSN_HTTPS=True
DJANGO_ALLOWED_HOSTS=fonti.example.org,web
DJANGO_CSRF_TRUSTED_ORIGINS=https://fonti.example.org
MSN_PORT=127.0.0.1:8080
```

`MSN_PORT=127.0.0.1:8080` pubblica l'interfaccia solo sulla macchina stessa, dove la raggiunge il proxy. Docker apre
le porte pubblicate scavalcando il firewall del sistema (ufw, iptables): con il solo `8080` il portale sarebbe
raggiungibile anche in chiaro su `http://<IP>:8080`, aggirando l'HTTPS.

`web` deve restare in `DJANGO_ALLOWED_HOSTS`: la verifica di salute di Docker interroga Django con quel nome.

e `docker compose up -d` per applicare. `MSN_HTTPS=True` attiva:

- il reindirizzamento a https;
- i cookie di sessione e CSRF solo su https;
- l'intestazione HSTS (`MSN_HSTS_SECONDI`, un anno se non indicato).

Il proxy deve passare l'intestazione `X-Forwarded-Proto`. Caddy e Traefik lo fanno da sé. L'nginx dell'interfaccia la inoltra a Django.

Due opzioni HSTS restano spente, perché valgono per l'intero dominio e non solo per il portale:

- `MSN_HSTS_SOTTODOMINI` estende HSTS ai sottodomini;
- `MSN_HSTS_PRELOAD` chiede l'inserimento nella lista di precaricamento dei browser, una scelta difficile da revocare.

Si attivano solo se tutti i sottodomini sono serviti in HTTPS.

Per verificare la configurazione:

```sh
docker compose exec web python manage.py check --deploy
```

Con `MSN_HTTPS=True` e una chiave robusta restano al più gli avvisi W005 e W021, che corrispondono alle due opzioni appena descritte.

## 3bis. Esempio: Oracle Cloud Always Free (ARM)

Per i tester, a costo zero. Le VM gratuite Ampere A1 sono ARM. L'immagine `postgis/postgis` esiste solo per x86_64, quindi si usa `postgres:16`: il portale per ora non usa estensioni PostGIS. Il collaudo prova l'installazione completa anche su ARM con questa immagine.

1. **Account.** Ci si registra da https://signup.oraclecloud.com. La *home region* scelta alla registrazione non si cambia più: conviene una regione UE, per il GDPR. Per la verifica serve una carta di credito, che non viene addebitata finché si resta nelle risorse Always Free.
2. **VM.** In *Compute → Instances → Create instance*:
   - immagine Ubuntu 24.04;
   - forma `VM.Standard.A1.Flex`, 1–2 OCPU e 6–8 GB di RAM (il limite gratuito attuale è 2 OCPU e 12 GB in tutto);
   - la propria chiave SSH pubblica.

   Oracle può recuperare le istanze gratuite inattive per 7 giorni: CPU, rete e, sulle A1, memoria sotto il 20%. Con 6–8 GB lo stack occupa più del 20% della memoria.
3. **Porte.** Le porte 80 e 443 vanno aperte in due punti:
   - nella *security list* della subnet, con regole *Ingress* TCP 80 e 443 da `0.0.0.0/0`;
   - nel firewall della VM, perché le immagini Ubuntu di Oracle bloccano tutto tranne SSH:
     ```sh
     sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
     sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
     sudo netfilter-persistent save
     ```
4. **Docker.** Va installato dal repository ufficiale (https://docs.docker.com/engine/install/ubuntu/). Poi `sudo usermod -aG docker $USER` e un nuovo accesso.
5. **Portale.** Si seguono i passi 1 e 2 di questa guida, aggiungendo in `.env`:
   ```
   MSN_DB_IMAGE=postgres:16
   MSN_ACCESSO_RISERVATO=True
   MSN_PROXY_INTERMEDI=2
   MSN_PORT=127.0.0.1:8080
   ```
   Poi si crea un account per ogni tester con `crea_tester` (vedi «Installazione di prova con accesso riservato»).
6. **HTTPS.** Prima si crea, nel pannello del registrar, un record DNS di tipo A per il nome scelto, per esempio `portale.example.it`, con l'IP pubblico della VM. Poi si installa Caddy (https://caddyserver.com/docs/install#debian-ubuntu-raspbian) e in `/etc/caddy/Caddyfile` si scrive:
   ```
   portale.example.it {
       reverse_proxy localhost:8080
   }
   ```
   Si applica con `sudo systemctl reload caddy` e si procede come al passo 3 (`MSN_HTTPS=True`, host e origini CSRF con il nome scelto).
7. **Copie fuori da Oracle.** L'istanza gratuita va trattata come sacrificabile: copie periodiche, come descritto sotto, su uno spazio esterno, per esempio Backblaze B2 nella regione EU Central.

## 3ter. Esempio: Aruba Cloud VPS (x86_64, datacenter in Italia)

Provato il 14 dicembre 2026 su un **Cloud VPS** OpenStack H.2-4 (2 vCPU, 4 GB, 40 GB, IPv4 incluso), datacenter IT3
(Bergamo). Attenzione a scegliere la linea *Cloud VPS* a prezzo fisso, non *Cloud Server*, che è a consumo orario
e costa molto di più. Sulle macchine x86_64 va bene l'immagine predefinita `postgis/postgis`.

1. **Accesso e utente di lavoro.** Si entra come `root` con la password ricevuta (o la chiave SSH indicata
   nell'ordine) e si crea un utente con `sudo`:
   ```sh
   adduser msn && usermod -aG sudo msn
   mkdir -p /home/msn/.ssh && cp ~/.ssh/authorized_keys /home/msn/.ssh/ 2>/dev/null; chown -R msn:msn /home/msn/.ssh
   ```
2. **Sistema, swap e firewall.** Con 4 GB conviene uno swap di 4 GB per i lavori pesanti (esportazioni,
   arricchimenti):
   ```sh
   apt update && apt upgrade -y && timedatectl set-timezone Europe/Rome
   fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
   echo '/swapfile none swap sw 0 0' >> /etc/fstab
   ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp && ufw enable
   ```
3. **Docker e Caddy.** `curl -fsSL https://get.docker.com | sh`, poi `usermod -aG docker msn` e
   `apt install -y caddy`. Si rientra come `msn`.
4. **Portale.** Passi 1 e 2 di questa guida, con in `.env` (oltre a chiave e password generate):
   ```
   DJANGO_ALLOWED_HOSTS=portale.example.it,web
   DJANGO_CSRF_TRUSTED_ORIGINS=https://portale.example.it
   MSN_PORT=127.0.0.1:8080
   MSN_HTTPS=True
   MSN_ACCESSO_RISERVATO=True
   MSN_PROXY_INTERMEDI=2
   ```
   Per una prova senza dominio si può usare un nome che rimanda all'IP, per esempio `80-211-93-156.sslip.io`
   per l'indirizzo 80.211.93.156: Caddy ottiene comunque un certificato valido.
5. **HTTPS.** In `/etc/caddy/Caddyfile` il blocco del passo 3 con il nome scelto, poi `sudo systemctl reload caddy`.
6. **Copie.** Il Cloud VPS non include backup: copia notturna su Google Drive (vedi «Copia automatica ogni notte»), ed eventualmente il
   servizio di backup di Aruba.

## 3quater. Aggiungere un nome di dominio (REQ-NF-11)

Per raggiungere il portale anche con un altro nome, per esempio `network.cesura.info` accanto a
`network.genscapitanatae.it`:

1. si crea il record DNS di tipo A del nuovo nome verso l'IP del server;
2. sul server, dalla cartella del portale:
   ```sh
   git pull
   sudo scripts/aggiungi_dominio.sh network.cesura.info
   ```

Lo script fa le tre cose che servono, in quest'ordine:

- **controlla il DNS**: se il nome non risolve si ferma, perché Let's Encrypt non rilascerebbe il certificato;
- **Caddy**: aggiunge il nome al blocco che inoltra al portale (`reverse_proxy localhost:…`), controlla la
  configurazione con `caddy validate` e ricarica Caddy, che chiede e rinnova da solo il certificato. Se Caddy rifiuta
  la configurazione, rimette la copia e si ferma senza cambiare altro;
- **Django**: aggiunge il nome a `DJANGO_ALLOWED_HOSTS` e `https://nome` a `DJANGO_CSRF_TRUSTED_ORIGINS` in `.env`.
  Senza questo passo il nuovo indirizzo risponderebbe con un errore 400. Poi riavvia il portale con
  `docker compose up -d` e controlla che `https://nome` risponda.

Prima di ogni modifica fa una copia del file accanto all'originale, con il suffisso `.bak-` e data e ora.
Rilanciarlo con un nome già presente non cambia nulla. Le opzioni sono queste:
- `--caddyfile` e `--env`, per file in altri percorsi;
- `--senza-riavvio`, per non riavviare il portale;
- `--senza-verifica`, per non controllare il nuovo indirizzo.

Con più nomi conviene indicare in `.env` quale usare per i motori di ricerca, per esempio
`MSN_URL_PUBBLICO=https://network.cesura.info`, così le stesse pagine non risultano doppie (vedi
[seo.md](seo.md)).

## 4. Importare una fonte

### Dal catalogo dei portali (consigliato)

Il portale conosce le edizioni di Textor, di Mezzogiorno medievale e di openMGH e le scarica da sé:

```sh
docker compose exec web python manage.py aggiorna_catalogo                 # elenco delle edizioni
docker compose exec web python manage.py aggiorna_fonte ra04 --segui       # scarica, importa, segue ogni notte
docker compose exec web python manage.py aggiorna_fonte pseudo-iamsilla-historia
```

Le stesse operazioni si fanno dall'interfaccia: *Amministrazione → Catalogo delle edizioni*, con un account di amministratore. Lì si trovano i filtri per portale, gruppo e stato, i pulsanti «Importa»/«Aggiorna» e la casella «Segui». Le fanno anche le azioni della lista *Edizioni* in `/admin/`.

- **Textor:** l'elenco si legge dall'[API JSON](https://www.cesura.info/textor/api) (`/textor/api/v1/editions`, 7.398 edizioni il 24 dicembre 2026). La pagina della biblioteca non si usa più, perché contiene solo le prime 60. Il titolo unisce autore e opera; il tipo proposto viene dal genere («epistolografia» → epistolare, «fonti documentarie» → documentaria, il resto narrativa) e si corregge nella scheda della fonte.
- **Mezzogiorno medievale:** con l'archivio dell'edizione si scaricano anche `luoghi.xml` e `persone.xml` del giorno, che si conservano accanto all'originale.
- **openMGH:** l'elenco si legge dalla pagina dei volumi su `mgh.de`, gli archivi da `data.mgh.de`: se il server filtra le connessioni in uscita, servono entrambi gli indirizzi. Dettagli in [connettore-openmgh.md](connettore-openmgh.md).
- **Un portale che non risponde** non ferma l'aggiornamento degli altri: il suo catalogo resta com'era e l'esito lo dice.
- **Un elenco parziale** vale come una mancata risposta: se la risposta è interrotta, se Textor dichiara più edizioni di quelle elencate, o se di colpo manca più di metà delle edizioni note di un portale, il catalogo resta com'era. Se il portale le ha tolte davvero: `docker compose exec web python manage.py aggiorna_catalogo --portale textor --anche-se-ridotto`.
- **Edizioni «non più elencate» per errore:** basta aggiornare il catalogo. Le edizioni di nuovo elencate tornano disponibili da sole; fonti importate, versioni, revisioni e «Segui» non sono toccate.
- **Versioni:** una versione nuova nasce solo se il contenuto è cambiato. Per Textor si ignora la data di generazione che il portale cambia a ogni scaricamento. L'esito dell'ultimo controllo compare nel catalogo.
- **Indici cambiati (REQ-CON-15):** se l'archivio di un'edizione di Mezzogiorno medievale è lo stesso ma `luoghi.xml` o `persone.xml` sono cambiati in un modo che la tocca, la versione si rilegge con gli indici nuovi, senza nascere una versione nuova. Restano le decisioni prese, come in `rielabora_versione`. L'indice di prima si conserva accanto a quello in uso, con l'impronta nel nome. Se l'indice ha corretto l'identificativo di una voce, l'esito la elenca: quello di prima non si toglie da sé dalla scheda.
- **Tutte le edizioni già importate:** `docker compose exec web python manage.py aggiorna_fonte --importate --portale mezzogiorno-medievale`, anche se non sono seguite. Poi `docker compose exec web python manage.py esegui_controlli`.
- **Aggiornamento notturno:** ogni notte (alle 2:41, ora cambiabile con `MSN_ORA_AGGIORNAMENTO_FONTI`) Celery beat aggiorna il catalogo e le edizioni seguite. Dopo una novità partono i controlli sull'intera base.
- **Pulizia notturna delle schede:** alle 5:07 (ora in `MSN_PULIZIA_SCHEDE_ORA`; `MSN_PULIZIA_SCHEDE=False` la spegne) si eliminano le schede che nessuna fonte cita e su cui nessuno ha lavorato. Prima volta: `docker compose exec web python manage.py pulisci_schede --prova` dice quali. Dettagli in [schede.md](schede.md#la-pulizia-notturna).
- **Fonti già importate a mano:** il catalogo le ritrova se lo slug segue la convenzione (`mm-<sigla>` per Mezzogiorno, `mgh-<codice>` per openMGH, il codice dell'edizione per Textor). Altrimenti si collegano una volta dalla scheda dell'edizione in `/admin/` (campo «Fonte»). Per esempio, la fonte `pseudo-iamsilla` della copia del 2 dicembre va collegata all'edizione `pseudo-iamsilla-historia`.

Le richieste vanno solo agli indirizzi dei portali, con un limite di 300 MB per file.

### Da un file

I file vanno prima copiati nel contenitore, poi importati con il connettore della fonte:

```sh
docker compose cp pseudo-iamsilla.xml web:/tmp/
docker compose exec web python manage.py importa_fonte pseudo-iamsilla /tmp/pseudo-iamsilla.xml \
    --titolo "Pseudo Iamsilla, Historia" --portale Textor --connettore textor --tipo narrativa
```

Per Mezzogiorno medievale, `luoghi.xml` e `persone.xml` vanno messi accanto all'archivio dell'edizione (vedi [connettore-mezzogiorno.md](connettore-mezzogiorno.md)):

```sh
docker compose cp tei_ra04.zip web:/tmp/mm/
docker compose cp luoghi.xml web:/tmp/mm/
docker compose cp persone.xml web:/tmp/mm/
docker compose exec web python manage.py importa_fonte mm-ra04 /tmp/mm/tei_ra04.zip \
    --portale "Mezzogiorno medievale" --connettore mezzogiorno-medievale --tipo documentaria
```

L'originale viene conservato senza modifiche nell'archivio delle fonti (volume `fonti`, in `/data/fonti`), identificato dall'impronta SHA-256. Gli authority file usati vengono conservati accanto all'originale, nella cartella `<originale>-autorita/`. Così i controlli successivi, e un ripristino su un'altra macchina, rileggono esattamente gli stessi file. I file in `/tmp` del contenitore si possono poi cancellare.

## Copia e ripristino

Una copia completa ha due parti, da fare insieme:

1. **la base di dati**: fonti, versioni, documenti, entità, menzioni, anomalie, reti, utenti;
2. **l'archivio degli originali** (volume `fonti`), da cui il portale rilegge le fonti per i controlli e le verifiche.

Nella base di dati i percorsi degli originali sono relativi all'archivio (REQ-NF-09), quindi la copia funziona in un'altra installazione.

### Fare una copia

```sh
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner --no-acl' > msn-db-$(date +%F).dump
docker compose exec -T web tar -czf - -C /data/fonti . > msn-originali-$(date +%F).tar.gz
```

Nome utente e base di dati si leggono dentro il contenitore (`sh -c '…'` con gli apici semplici). Non caricare `.env`
nella sessione con `set -a; . ./.env`: Compose dà la precedenza alle variabili della sessione rispetto al file, e
dopo una modifica di `.env` continuerebbe a usare i valori vecchi.

I due file vanno conservati lontano dal server. Contengono anche gli utenti, con le password cifrate, e la chiave di
Textor, cifrata con una chiave che sta nel `.env` (`MSN_CHIAVE_CIFRATURA`, o la `DJANGO_SECRET_KEY` se manca), non
nella copia. Per ripristinare la chiave di Textor in un'altra installazione serve anche quel valore; senza, la chiave
si reinserisce dal connettore «textor» nella scheda «Moduli» dell'Amministrazione.

### Copia automatica ogni notte, su Google Drive

`scripts/copia_notturna.sh` (REQ-NF-18) fa le due parti della copia e le carica in una cartella dedicata di Google
Drive. Parte da cron alle 0:45 (ora del server), prima dei lavori notturni di `beat`, e funziona anche se `worker` e
`beat` sono spenti.

- **Base di dati**: ogni notte. La copia si rilegge per intero prima di caricarla.
- **Originali**: solo quando ce ne sono di nuovi; su Drive restano gli ultimi due archivi.
- **Quanto restano**: le copie degli ultimi 14 giorni e la prima di ogni mese per 12 mesi. Le vecchie si tolgono solo
  dopo un caricamento riuscito e restano altri 30 giorni nel cestino di Drive. Sul server restano le ultime tre, in
  `copie/`.
- **Permessi**: il server usa il permesso `drive.file`, con cui vede e cancella solo i file caricati da lui. Chi
  entrasse nel server non leggerebbe il resto del Drive, ma potrebbe cancellare le copie (recuperabili dal cestino
  per 30 giorni).
- **Riservatezza**: le copie non sono cifrate e contengono gli account. La cartella non va condivisa.

Si attiva una volta sola.

**1. Sul sito di Google**, con l'account dell'associazione, nella [console di Google Cloud](https://console.cloud.google.com/):

1. creare un progetto, per esempio «Copie MSN»;
2. in «API e servizi» → «Libreria», cercare **Google Drive API** e abilitarla;
3. in «Schermata consenso OAuth» (nella console recente «Google Auth Platform», con le voci «Branding», «Pubblico» e
   «Client»), dare un nome all'app e scegliere il pubblico **Interno**. Se «Interno» non si può
   scegliere (account senza Google Workspace), scegliere «Esterno» e poi premere **Pubblica app**: in modalità di prova
   Google fa scadere l'accesso dopo una settimana e le copie si fermerebbero. Per pubblicarla Google può chiedere gli
   indirizzi di una pagina iniziale e di un'informativa sulla privacy;
4. in «Credenziali» → «Crea credenziali» → «ID client OAuth», tipo **App desktop**. Tenere aperta la pagina con
   l'ID client e il client secret.

**2. Dal proprio computer**, collegarsi al server aggiungendo `-L`, che serve a dare il consenso dal proprio browser:

```sh
ssh -L 53682:localhost:53682 msn@INDIRIZZO-DEL-SERVER
```

**3. Sul server**:

```sh
cd /home/msn/medieval-sources-network
git pull
sudo apt install -y rclone cron
scripts/copia_notturna.sh configura
```

Lo script chiede l'ID client e il client secret e scrive un indirizzo `http://127.0.0.1:53682/…` da aprire nel browser
del proprio computer per dare il consenso. Poi crea la cartella «Copie Medieval Sources Network», fa subito una copia e
attiva quella notturna. Se si interrompe, si rilancia: riprende da dove era.

**4. Su Drive**, la cartella nasce in «Il mio Drive»: si può trascinare dentro un'altra o rinominare, le copie
continuano ad arrivarci.

Per controllare:

```sh
tail copie/copia.log          # l'ultima riga deve essere «COPIA RIUSCITA»
rclone lsl msn-drive:         # le copie su Drive
scripts/copia_notturna.sh     # una copia adesso, per esempio prima di un aggiornamento
```

Per ripristinare, si scaricano da Drive l'ultimo `msn-db-….dump` e l'ultimo `msn-originali-….tar.gz` (o, dal server,
`rclone copy msn-drive:NOME-DEL-FILE .`) e si segue la sezione qui sotto. Il file `.env` non è nella copia: conviene
conservarne una copia a parte, in un posto sicuro. Per togliere la copia automatica si cancella la sua riga con
`crontab -e`.

### Ripristinare una copia

Il ripristino sostituisce tutti i dati presenti. La copia va caricata in una base **vuota**: se il portale è già
stato avviato, la base ha lo schema della versione installata, e caricarci sopra una copia fatta con una versione
precedente produce errori di vincoli. Per questo si ferma il portale e si svuota la base prima di caricare (con
l'immagine PostGIS anche gli schemi `tiger`, `tiger_data` e `topology` che crea da sé e che la copia contiene già):

```sh
docker compose up -d --wait db                # solo la base di dati, attendendo che sia pronta
docker compose stop frontend web worker beat  # se il portale era già avviato
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "DROP SCHEMA IF EXISTS public, tiger, tiger_data, topology CASCADE; CREATE SCHEMA public;"'
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --no-acl' < msn-db-AAAA-MM-GG.dump
docker compose up -d                          # migrate porta la copia allo schema attuale, poi partono gli altri
docker compose exec -T web tar -xzf - -C /data/fonti < msn-originali-AAAA-MM-GG.tar.gz
docker compose exec web python manage.py esegui_controlli --solo-versioni
```

L'ultimo comando rilegge ogni originale dall'archivio ripristinato e ricalcola le anomalie. Con la stessa versione del
portale che ha fatto la copia, il conteggio coincide («0 nuove … 0 non più rilevate») e il ripristino è completo.
Con una versione più recente le differenze vengono dalle regole e dalle letture cambiate nel frattempo; per
saperlo, si ripete la stessa prova in una base temporanea con il codice attuale.

Se la copia è stata fatta senza utenti, dopo il ripristino si crea l'amministratore con `createsuperuser`.

Il percorso intero (installazione, dati di prova, copia, azzeramento, ripristino, ricontrollo) è provato automaticamente a ogni modifica da `scripts/prova_installazione.sh`. Lo script si può eseguire anche a mano: usa un progetto Compose separato (`msn-prova`) e la porta 8090, quindi non tocca un'installazione esistente.

## Aggiornamento

```sh
# prima, una copia (vedi sopra)
git pull
docker compose build           # il portale resta acceso mentre si costruiscono le immagini
docker compose up -d           # sostituisce i servizi con le immagini nuove
docker image prune -f          # toglie le immagini vecchie rimaste senza nome
```

`docker compose up -d --build` fa le prime due cose insieme. Il servizio `migrate` applica le nuove migrazioni prima
che partano `web`, `worker` e `beat`.

Il backend ha **una sola immagine** (`medieval-sources-network-backend`), costruita dal servizio `migrate` e usata
anche da `web`, `worker` e `beat`. Fino al 21 dicembre 2026 ogni servizio aveva la sua: la stessa immagine da 650 MB
si esportava quattro volte e a ogni aggiornamento ne restavano quattro vecchie sul disco. Dopo il primo
aggiornamento con questa versione, le immagini di prima si tolgono così:

```sh
docker image rm medieval-sources-network-web medieval-sources-network-worker medieval-sources-network-beat medieval-sources-network-migrate
docker image prune -f
```

Su una macchina con 4 GB la costruzione occupa circa 1 GB in più mentre il portale gira, soprattutto per l'interfaccia
(`npm ci`, controllo dei tipi e `vite build`). Se la memoria non basta (la costruzione si ferma o il sistema diventa
lentissimo), si fermano prima i lavori in coda, che riprendono dopo:

```sh
docker compose stop worker beat
docker compose build
docker compose up -d
```

Se qualcosa non riparte:

```sh
docker compose ps                          # stato dei servizi: web deve essere «healthy»
docker compose logs --tail=80 web          # o migrate, worker, frontend
free -h                                    # memoria e swap
docker system df                           # spazio occupato da immagini e cache di costruzione
docker builder prune -f                    # libera la cache di costruzione se il disco è pieno
```

`web` ha fino a tre minuti per rispondere alla verifica di salute; l'interfaccia (`frontend`) parte solo dopo. Se
`migrate` fallisce, `web`, `worker` e `beat` restano fermi: il motivo è in `docker compose logs migrate`.

Le immagini si costruiscono senza i metadati di provenienza («resolving provenance for metadata file»), che il
portale non usa e che su una macchina con poca memoria costano minuti (`provenance: false` in `docker-compose.yml`,
provato con Docker Compose 5.7). Con una versione più vecchia, che rifiuta la chiave, la si toglie e si ottiene lo
stesso effetto così:

```sh
BUILDX_NO_DEFAULT_ATTESTATIONS=1 docker compose up -d --build
```

Interrompere la ricostruzione con Ctrl+C non tocca il portale: i servizi già avviati continuano con le immagini di
prima.

### Memoria

I lavori in coda (importazioni, arricchimenti, controlli, reti) girano nel servizio `worker`, con due processi. Un
processo Python non restituisce al sistema la memoria presa per un lavoro grande: senza limiti, dopo qualche
importazione il `worker` può tenere 3 GB anche fermo, e su una macchina da 4 GB il resto finisce nello swap e tutto
rallenta. Per questo ogni processo si rinnova a lavoro finito quando supera circa 600 MB, e comunque ogni 50 lavori.
Si cambia in `.env`, poi `docker compose up -d`:

| Variabile | Predefinito | Che cosa |
|---|---|---|
| `MSN_WORKER_PROCESSI` | 2 | lavori in parallelo; con 2 GB di memoria, 1 |
| `MSN_WORKER_MEMORIA_KB` | 600000 | memoria (KB) oltre la quale un processo si rinnova a lavoro finito |
| `MSN_WORKER_LAVORI` | 50 | lavori dopo i quali un processo si rinnova comunque |
| `MSN_WEB_PROCESSI` | 3 | processi del server web (gunicorn); con 2 GB di memoria, 2 |
| `MSN_API_CONTEMPORANEE` | 2 | richieste contemporanee dell'API pubblica: sempre meno dei processi del server web; con 2 processi, 1 ([api-pubblica.md](api-pubblica.md)) |

Il server web carica Django una volta e lo condivide tra i processi (`--preload`), e ogni processo si rinnova dopo
circa mille richieste (`--max-requests`): la memoria presa da una richiesta grande torna libera.

I controlli sull'intera base (di notte, dopo ogni importazione o con `esegui_controlli`) confrontano tra loro tutte le
persone omonime di fonti diverse: milioni di coppie. Fino al 23 dicembre 2026 le tenevano tutte in memoria, e un server
da 4 GB con 117 edizioni si è bloccato. Ora si confrontano una alla volta e i risultati passano da un file temporaneo:
su una base sintetica di 42.000 schede, con 133.000 coppie segnalate, il massimo è sceso da 9,2 GB a circa 350 MB, e il
risultato è lo stesso. Il comando scrive una riga appena finisce ogni edizione; l'intera base è l'ultima.

Per vedere la memoria:

```sh
free -h              # «available» vicino a 0 e swap pieno: manca memoria
docker stats         # memoria per servizio (Ctrl+C per uscire)
```

Se il `worker` tiene molta memoria da fermo, `docker compose restart worker` la libera subito. Controllare prima in
Amministrazione → Attività che non ci siano lavori in corso: quello in corso si interrompe, quelli in coda restano.

Quando un aggiornamento cambia il modo in cui un connettore legge le fonti, le versioni già importate restano com'erano. Per applicare la lettura nuova:

```sh
docker compose exec web python manage.py rielabora_versione --tutte        # oppure: --fonte mm-ra04, o i numeri di versione
```

Ogni versione viene riletta dal suo originale conservato. Si rifanno solo i documenti in cui la lettura è cambiata
([versioni-e-schema.md](versioni-e-schema.md)); con `--completa` tutti. La prima volta dopo l'aggiornamento che ha introdotto
le impronte (REQ-AGG-04) si rifanno comunque tutti: da lì in poi si riconoscono quelli uguali. Restano:
- le decisioni sulle anomalie;
- l'esito cambiato a mano con motivazione;
- ciò che è stato deciso sui passi: relazioni riviste o aggiunte dal Lettore, menzioni riviste, date del testo,
  concordanze, proposte di marcatura. Ciò che non si ritrova nel testo nuovo è contato nell'uscita del comando ed elencato
  nel pannello Django, «Decisioni non ritrovate».

Le regole di coreferenza già applicate si riapplicano. Nella versione restano annotati la data e il riepilogo prima/dopo (`meta.rielaborazioni`). Le reti salvate restano come sono state calcolate.

## Arricchimenti facoltativi

Si avviano dalla pagina **Amministrazione**, sezione «Arricchimenti», con un account di amministratore. Ogni modulo mostra
che cosa fa, la versione, i riferimenti, i parametri e gli avvisi da leggere prima. Il lavoro va in coda (serve il
worker di Celery, già nel `docker-compose.yml`) e il registro sotto i moduli dice chi l'ha avviato, quando, con quali
parametri e com'è andato. I file caricati (per ora solo per i Regesta Imperii) restano nell'archivio delle fonti, in
`_archivi-esterni/`, e quindi entrano nella copia di sicurezza degli originali.

| Modulo | Dal terminale |
|---|---|
| Relazioni dalle formule | `python manage.py applica_relazioni <versione>` |
| Dati biografici da Wikidata | `python manage.py leggi_wikidata` |
| Date, titoli e parentele dal Norman Sicily Project | `python manage.py leggi_norman_sicily` |
| Coordinate dei luoghi da Wikidata | `python manage.py arricchisci_luoghi` |
| Luoghi da GeoNames | `python manage.py leggi_geonames` (serve `MSN_GEONAMES_UTENTE`, `docs/geonames.md`) |
| Identificativi GeoNames da Wikidata | `python manage.py importa_regesta <file> --geonames` (insieme ai Regesta) |
| Proposte di concordanza | `python manage.py proponi_concordanze` |
| Presenze dai Regesta Imperii | `python manage.py importa_regesta <file> --da 1190 --a 1270` |

Dal terminale si premette `docker compose exec web`. La variabile `MSN_CONTATTO` in `.env` aggiunge un recapito allo
User-Agent delle richieste a Wikidata, come chiedono le sue regole d'uso.

## Proposte verso Textor

La chiave per le proposte verso Textor, chiesta alla redazione di CESURA, si inserisce nella pagina
**Amministrazione**, scheda «Moduli», aprendo il connettore «textor», con un account di amministratore; è
facoltativa e l'importazione non la usa. Si tratta come una password: viene cifrata nel database e nessuno la rilegge
per intero; si vede solo un indizio (`txp_…f3a9`). Dallo stesso riquadro si prova su
Textor, si sostituisce e si toglie (docs/connettore-textor.md).

La chiave di cifratura sta fuori dal database. Senza indicazioni il portale la ricava dalla `DJANGO_SECRET_KEY`: in
questo caso, se si cambia la SECRET_KEY, la chiave di Textor va reinserita. È meglio darne una dedicata in `.env`:

```sh
python3 -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

e poi `MSN_CHIAVE_CIFRATURA=<il valore>`. Per cambiarla si mette la nuova davanti alla vecchia, separate da una
virgola (`MSN_CHIAVE_CIFRATURA=nuova,vecchia`): la nuova cifra, entrambe decifrano. Si risalva la chiave di Textor, e
poi si toglie la vecchia. Una chiave salvata prima di indicare `MSN_CHIAVE_CIFRATURA` resta leggibile.

**Regesta Imperii:** i dati vengono da un dataset di replica che non dichiara una licenza; prima di rendere pubbliche
le presenze serve il permesso degli autori (`docs/regesta-imperii.md`).

---

Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)). Codice AGPL-3.0-or-later, dati derivati CC BY-NC-SA.
