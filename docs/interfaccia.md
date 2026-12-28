# Navigazione, notifiche e amministrazione a schede

Requisiti: REQ-UI-18 (notifiche), REQ-UI-19 (navigazione con icone, campanella, menu dell'utente),
REQ-UI-20 (amministrazione a schede, catalogo con panoramica, faccette e pagine), REQ-UI-21 (stato dell'aggiornamento in
Esplora), REQ-UI-22 (icone con suggerimento), REQ-UI-23 (che cosa si può fare in Fonti e Revisione).
Richiesta di Alessandro De Troia del 14 dicembre 2026: rendere usabile l'amministrazione con oltre mille edizioni,
dividerla in schede, e dare al portale un menu e una navigazione «simil social network», con notifiche e icone.

## Barra superiore

| Larghezza | Sezioni | Notifiche e utente |
|---|---|---|
| Da 1024 px | icona con etichetta, al centro | campanella e avatar a destra |
| 641–1023 px | solo icona, con nome accessibile e suggerimento al passaggio del mouse | campanella e avatar |
| Fino a 640 px | barra fissa in basso, solo icone, a portata di pollice | in alto |

La sezione attiva è sottolineata in rosso. Le icone sono di **Lucide** (licenza ISC, software libero).

Le etichette restano accanto alle icone dove c'è spazio. Icone con etichetta si imparano e si ricordano meglio delle
sole icone ([Wiedenbeck 1999](https://doi.org/10.1080/014492999119129)). Sugli schermi stretti, per scelta di
Alessandro, restano le sole icone, ma ognuna ha un nome accessibile e un suggerimento al passaggio del mouse.
Lo stato è sempre visibile: la sezione in cui ci si trova e il numero delle notifiche da leggere
([Nielsen e Molich 1990](https://doi.org/10.1145/97243.97281)).

Il **menu dell'utente** si apre dall'avatar, la lettera iniziale del nome. Contiene:
- il ruolo (amministratore o studioso);
- il tema tipografico, che prima stava nella barra;
- le preferenze delle notifiche;
- il pannello Django, solo per gli amministratori;
- «Esci».

Senza accesso compaiono «Accedi» e il tema. Accanto c'è sempre la scelta della lingua, un globo con la sigla e una tendina uguale a quella dell'utente: [lingue.md](lingue.md).

## Notifiche

Arrivano solo a chi ha un account, e solo per il proprio ruolo.

| Tipo | Quando | A chi |
|---|---|---|
| Arricchimenti | un lavoro in coda è finito o è andato in errore | chi l'ha avviato (o gli amministratori) |
| Importazioni | nuova versione di una fonte; importazione dal catalogo non riuscita (una volta al giorno per edizione) | amministratori |
| Segnalazioni | uno studioso segnala una decisione su un'anomalia (non quando la modifica) | amministratori, tranne chi segnala |
| Anomalie gravi | un controllo trova anomalie nuove di gravità alta | amministratori |
| Proposte | proposta sulle schede o sulla marcatura di un passo ricevuta; proposta decisa | amministratori; chi l'aveva fatta |
| Versioni | una fonte con versione fissata ne riceve una più recente | amministratori |

**Come si comportano:**
- Ogni notifica porta al punto del portale che la riguarda: la Revisione già filtrata per versione e gravità o
  segnalazioni, la scheda giusta dell'amministrazione, la scheda della persona. Quella di un arricchimento porta alla
  riga del lavoro nel registro (vedi «Dalla voce alla riga»).
- La campanella mostra il numero delle non lette. Il numero si aggiorna ogni minuto, e solo con la pagina in primo
  piano.
- L'elenco si apre solo a richiesta, e niente si apre da solo. Le interruzioni costano tempo e concentrazione anche
  quando sono brevi ([Mark et al. 2008](https://doi.org/10.1145/1357054.1357072)).
- Chi riceve avvisi vuole poterli filtrare per tipo ([Iqbal e Horvitz 2010](https://doi.org/10.1145/1718918.1718926)):
  ogni tipo si spegne in **Amministrazione → Notifiche**.

**Sul telefono (REQ-UI-64).** Notifiche e attività si aprono in un foglio in basso, largo quanto lo schermo e sopra la
barra delle sezioni; con il telefono in orizzontale il foglio sta a destra. Si chiude con la X, con Esc o toccando fuori.
Prima erano tendine ancorate all'icona, che sul telefono non sta sul bordo: uscivano a sinistra fino a 79 punti. La
forma è in `PannelloTestata.vue`, comune ai due pannelli; al computer restano tendine. Richiesta di Alessandro De Troia
del 24 dicembre 2026.

**Come si conservano:**
- Ogni evento genera una sola notifica per persona (chiave unica).
- Per ogni utente si conservano al massimo 200 notifiche lette.

**API:**
- `GET /api/notifiche/` (ultime 50, `?solo=non-lette`);
- `GET /api/notifiche/conteggio/`;
- `POST /api/notifiche/segna-lette/` (`ids` o tutte);
- `GET/POST /api/notifiche/preferenze/`.

Codice: `backend/apps/notifications/` per modelli, segnali, servizi e API; `frontend/src/notifiche.ts`,
`CampanellaNotifiche.vue`, `PannelloTestata.vue`, `MenuUtente.vue`, `PreferenzeNotifiche.vue`.

## Amministrazione a schede

La pagina mostra una scheda alla volta. La scheda aperta è nell'indirizzo (`/amministrazione?scheda=edizioni`),
quindi si può tornare e condividere. Le notifiche usano questi indirizzi.

Le schede seguono il modello ARIA: frecce, Home e Fine per spostarsi, con una sola scheda nel giro del tabulatore.
Ognuno vede solo le schede che il suo ruolo può usare. Agli amministratori la voce Amministrazione del menu e la
scheda Proposte mostrano il numero delle proposte ancora da decidere (REQ-UI-32,
[proposte-citazioni.md](proposte-citazioni.md)).

**Sul telefono (REQ-UI-68).** Sotto i 900 punti le schede stanno su più righe, tutte in vista, ciascuna con icona e nome.
Prima erano una fila di sole icone: in WebKit, il motore di Safari, si riducevano a zero, perché una larghezza massima in
percentuale toglie all'icona la misura minima dentro un pulsante flessibile; dove si vedevano, metà usciva dallo schermo.
Ora le icone del portale hanno sempre la loro misura (`svg.lucide` in `style.css`).

| Scheda | Chi | Contenuto |
|---|---|---|
| Panoramica | amministratori | riquadri con che cosa chiede attenzione (edizioni importate, seguite e con una versione fissata, arricchimenti in corso o in errore, proposte in attesa); ultime attività |
| Edizioni | tutti (il catalogo, solo amministratori) | catalogo delle edizioni e, sotto ogni edizione importata, le versioni della sua fonte, con i cambiamenti nel testo e nella rete (REQ-UI-39, REQ-AGG-08, REQ-AGG-07); per chi non amministra, l'elenco delle fonti con le versioni |
| Arricchimenti | tutti (l'avvio, solo amministratori) | moduli e registro (REQ-ARR-25) |
| Proposte | con accesso | la casella delle proposte (REQ-UI-36, `proposte-coda.md`): proposte sulle schede (REQ-MOD-10) e sulla marcatura dei passi (REQ-MOD-13), date nel testo (REQ-ARR-32), parentele da Wikidata (REQ-ARR-21), relazioni da rivedere (REQ-ARR-17) e, per gli amministratori, concordanze tra documenti (REQ-VAL-32), con elenco e dettaglio, tasti rapidi e decisioni in blocco; per chi non amministra, le proprie proposte; a parte, le decisioni personali sulle schede, da vedere e proporre (REQ-MOD-08, REQ-MOD-15) |
| Verso Textor | amministratori | proposte verso Textor (REQ-CON-11, `connettore-textor.md`): candidate filtrate per tipo (dieci, comprese le correzioni per i curatori), fonte e testo, scelta di una, alcune o tutte, anteprima della richiesta con il controllo su DTS, conferma a ogni invio; invii con l'esito di ogni voce letto da Textor (REQ-CON-13), nuovo tentativo o annullamento con conferma |
| Chiavi API | amministratori | chiavi dell'API pubblica delle schede (REQ-NF-15, `api-pubblica.md`): rilascio con nome e indirizzo email del responsabile, uso di oggi, revoca e cancellazione |
| Suggerimenti | amministratori | ciò che scrive chi consulta il portale (REQ-UI-67, `suggerimenti.md`): da leggere e letti, risposta per email, cancellazione |
| Notifiche | con accesso | quali notifiche ricevere |
| Progetto | tutti | attribuzione, pannello Django, moduli installati |

## Catalogo delle edizioni

Con 1.234 edizioni (1.000 di Textor e 234 di Mezzogiorno medievale, 14 dicembre 2026) un elenco unico non si usa.
Il catalogo segue la sequenza panoramica, poi filtro, poi dettaglio su richiesta
([Shneiderman 1996](https://doi.org/10.1109/VL.1996.545307)):

- **Panoramica:** un riquadro per portale, con quante edizioni, quante importate e quante seguite. Un clic sceglie il
  portale.
- **Faccette:** stato (importate, seguite, da importare, non più elencate, con versione fissata, disattivate), portale, gruppo, tipo di fonte, secolo.
  Il secolo si ricava dal periodo dichiarato: «sec. XIII», «1266-1270». Ogni valore mostra quante edizioni restano
  scegliendolo, così non si finisce in un elenco vuoto ([Yee et al. 2003](https://doi.org/10.1145/642611.642681)).
  Un secondo clic toglie il filtro.
- **Filtri attivi** come etichette rimovibili, e «Togli tutti i filtri».
- **Ricerca** per titolo, sigla, curatore e fonte. Arriva anche dall'indirizzo (`&q=…`), per esempio dalla notifica
  di un'importazione non riuscita.
- **Ordine:** importate e seguite prima (predefinito), per titolo, per periodo.
- **Pagine da 25.**
- **Versioni sotto la riga** (REQ-UI-39, richiesta di Alessandro De Troia del 22 dicembre 2026: le schede «Edizioni» e
  «Versioni» erano ridondanti). «N versioni», sulle edizioni importate, apre quale versione si usa, che cosa cambia
  ciascuna, la scelta di una precedente e la disattivazione della fonte. Le fonti che non vengono dal catalogo, per
  esempio importate da un file, stanno in un riquadro in fondo. `&fonte=<id>` apre le versioni di quella fonte (lo
  usano le notifiche); il vecchio `?scheda=versioni` porta alle edizioni importate.
- **Azioni come icone** rotonde con nome accessibile e suggerimento: segui ogni notte (campanella, premuta o no) e
  importa o aggiorna (freccia o giro). Si ripetono su ogni riga: per questo sono solo icone.

Codice: `frontend/src/catalogo.ts` per faccette, conteggi, secoli, ordine e pagine; `CatalogoEdizioni.vue`, `FonteVersioni.vue`, `VersioniInUso.vue`.

## Attività in corso (REQ-UI-29)

Richiesta di Alessandro De Troia del 15 dicembre 2026. Prima, un pulsante che metteva in coda un lavoro (importare, aggiornare il catalogo, rieseguire i controlli) girava finché la richiesta partiva, poi tornava com'era, senza dire che il lavoro era ancora in corso né com'era finito. Ora lo stato del sistema resta visibile (Nielsen, Molich 1990, doi:10.1145/97243.97281) e un lavoro lungo mostra che procede (Myers 1985, doi:10.1145/317456.317459).

**Registro.** Ogni lavoro in coda si registra da sé, anche quelli notturni. Le fasi sono «in coda», «in corso», «finita» ed «errore». Per ognuno restano:
- chi l'ha avviato, oppure «automatica»;
- da quando gira;
- l'esito in una frase («Nuova versione 9», «Textor: 20 edizioni, 1 nuove») o il messaggio d'errore.

I lavori registrati sono: importazioni, catalogo, aggiornamento notturno, controlli, arricchimenti, calcolo e verifica delle reti. Un lavoro «in corso» senza notizie da più di sei ore probabilmente si è interrotto, per esempio con un riavvio: l'elenco lo dice, invece di mostrarlo in corso per sempre.

**Icona accanto alla campanella.** È visibile solo agli amministratori:
- mostra il numero dei lavori che girano, e gira anche lei finché ce n'è uno;
- il pannello si apre solo a richiesta ed elenca prima i lavori in corso, poi gli ultimi finiti, con il collegamento al punto del portale;
- quando non gira nulla, lo dice: si può passare ad altre operazioni.

**Dalla voce alla riga (REQ-UI-44).** Un clic su una notifica o su un'attività non si ferma alla sezione:
- un arricchimento, in corso o finito, apre il registro degli arricchimenti sulla riga di quel lavoro
  (`?scheda=arricchimenti&lavoro=<id>`), anche se il lavoro è più vecchio dei 50 che il registro elenca;
- un'importazione dal catalogo apre la riga della sua edizione (`?scheda=edizioni&edizione=<id>`), alla pagina giusta
  e senza filtri;
- la riga si porta in vista, prende il fuoco e resta evidenziata finché l'indirizzo la nomina; un secondo clic sulla
  stessa voce la riporta in vista.

Il collegamento alla riga si calcola quando si legge l'elenco (`alla_riga` in `apps/notifications/attivita.py`): vale
anche per le voci registrate prima. Richiesta del 23 dicembre 2026.

**Numero sulla scheda «Attività».** In Amministrazione la scheda «Attività» porta lo stesso numero dei lavori in coda o
in corso, come la scheda «Proposte» porta quello delle proposte da decidere; con più di 99 si legge «99+», e chi usa
un lettore di schermo sente la frase intera. Si aggiorna da solo mentre la pagina è aperta. Richiesta di Alessandro De
Troia del 20 dicembre 2026.

Il conteggio si aggiorna ogni 3 secondi mentre qualcosa gira e ogni 30 altrimenti, solo con la pagina in primo piano.

**Pulsanti che aspettano.** «Importa», «Aggiorna dal portale», «Aggiorna il catalogo dai portali» e «Riesegui» dei controlli restano in attesa finché il lavoro non finisce:
- mentre aspetta, il pulsante dice «in coda» o «in corso da 2 min»;
- alla fine dicono com'è andata, o l'errore;
- un'importazione avviata da un altro amministratore tiene occupato lo stesso pulsante.

**API:**
- `GET attivita/`: in corso e ultime finite, solo amministratori;
- `GET attivita/?task=<id>`: un solo lavoro;
- `POST attivita/<id>/interrompi/`: ferma un arricchimento (REQ-ARR-29).

### Registro, interruzione di ogni lavoro e «Ferma tutto» (REQ-UI-31)

Richiesta di Alessandro De Troia del 15 dicembre 2026. C'erano 15 attività, alcune in coda e altre in corso da ore,
e si potevano fermare solo gli arricchimenti. Inoltre dopo ogni importazione partiva, staccato, un «controllo
sull'intera base»: cinquanta importazioni accodavano cinquanta controlli.

**Registro.** È la scheda «Attività» dell'Amministrazione, solo per gli amministratori; ci porta anche il pannello
accanto alla campanella. Contiene:
- i conteggi per stato, che fanno da filtri: attive, in corso, in coda, senza notizie, finite, interrotte, errori, tutte;
- il filtro per tipo;
- l'elenco a pagine, dal più recente, con chi ha avviato il lavoro, da quanto gira, l'esito e l'avanzamento.

Il registro si aggiorna da solo ogni cinque secondi, ma solo quando la pagina è visibile.

**Fermare un lavoro, di qualsiasi tipo.** Dalla riga, con conferma nella pagina:
- **in coda**: non parte più. Il worker lo revoca, e se il messaggio arriva lo stesso, il lavoro guarda la richiesta
  prima di cominciare e non fa nulla;
- **in corso**: il worker termina il processo. PostgreSQL annulla la transazione aperta, perché la connessione si
  chiude. Gli arricchimenti, che segnalano spesso l'avanzamento, prima si fermano da sé alla segnalazione successiva;
  se non basta, «Ferma subito, senza aspettare» li termina;
- **senza notizie** (fermati da un riavvio del worker): la voce si chiude.

Che cosa si annulla:
- i lavori di controlli e reti girano in una sola transazione: non resta nulla;
- le importazioni annullano l'edizione in corso; quelle già finite restano;
- l'aggiornamento notturno annulla l'edizione su cui si trova;
- arricchimenti ed eliminazioni hanno già una transazione propria (REQ-ARR-29, REQ-AGG-10).

**Ferma tutto.** Svuota la coda e ferma tutto ciò che è in coda o in corso, chiudendo anche i registri degli
arricchimenti rimasti aperti. Prima di confermare, dice quante attività sono in coda, in corso e senza notizie. Gli
altri amministratori ricevono una notifica di tipo «Attività fermate», che si può spegnere.

**I controlli fanno parte dell'importazione.** Sono la sua ultima fase: importazione, poi controlli sull'intera base
in una transazione, poi l'esplorazione di partenza preparata nella cache. Non sono più un'attività a sé.

Se dopo un'importazione ce n'è un'altra in coda, o una partita più tardi, i controlli li fa quella: una serie di
importazioni li fa una volta sola, alla fine. Quella partita per ultima li fa sempre, quindi non restano mai senza
controlli. L'esito dice «controlli sull'intera base fatti» oppure «rimandati all'ultima importazione». Vale anche per
l'aggiornamento notturno.

**Come funziona.** Ogni compito nasce da `apps.notifications.lavori.Compito` (`config/celery.py`), che:
- controlla la richiesta di interruzione prima di partire;
- segue l'avanzamento;
- se il compito è dichiarato `atomico`, lo esegue in una transazione.

La prova con un worker vero (Redis e una base temporanea) ha dato:
- un lavoro che non segnala nulla, terminato in corso: nulla resta;
- uno che segnala: si ferma da sé e annulla;
- uno in coda: scartato dal worker;
- «Ferma tutto» con uno in corso e tre in coda: quattro interrotti, nessuna scheda rimasta, e il worker continua a lavorare.

**API:**
- `GET attivita/registro/`, con `stato`, `tipo`, `pagina`;
- `POST attivita/<id>/interrompi/`, con `subito` facoltativo;
- `POST attivita/ferma-tutto/`.

### La sezione Arricchimenti (REQ-UI-45)

Richiesta del 23 dicembre 2026: la sezione era scarna e difficile da usare. Prima lo sguardo d'insieme, poi i dettagli a
richiesta (Shneiderman 1996, doi:10.1109/VL.1996.545307):
- **In corso adesso**, in alto, solo se qualcosa gira: avanzamento e «Interrompi»;
- **moduli** raccolti per ciò su cui lavorano, nell'ordine in cui conviene avviarli. Ogni riga dice che cosa fa il
  modulo, che cosa ne esce e com'è andata l'ultima volta; aperta, mostra descrizione, avviso, parametri e avvio, e dice
  che cosa manca se non si può ancora avviare;
- **registro** dei lavori conclusi, accanto ai moduli (sotto, sugli schermi stretti): il titolo della fonte, la durata,
  tre conteggi in evidenza (prima ciò che è stato aggiunto o proposto, mai gli zeri), gli altri a richiesta, il
  rimando alle proposte da decidere. Si filtra per stato e modulo, e «Mostra i precedenti» carica i più vecchi.

Gruppo, riga breve e risultato di un modulo stanno nella sua dichiarazione (`gruppo`, `breve`, `produce` in
`apps/prosopography/arricchimenti.py`).

**API:** `GET arricchimenti/`, con `stato` («attivi», «conclusi» o uno stato), `modulo` e `page`;
`GET arricchimenti/moduli/`, con l'ultima esecuzione di ciascuno.

### Arricchimenti lunghi: avanzamento e interruzione (REQ-ARR-29)

Richiesta di Alessandro De Troia del 15 dicembre 2026: un arricchimento lungo non si poteva fermare né si sapeva quando
sarebbe finito.

**Avanzamento.** Ogni modulo segnala dove è arrivato. Nelle Attività in corso e nel registro degli arricchimenti si vedono:
- una barra con la percentuale;
- la fase, anche annidata («confronto delle schede · coppie candidate»);
- da quanto gira;
- quanto resta, arrotondato («circa 3 min»). La stima compare solo dopo il 2% del lavoro, prima dice «stima del tempo in corso».

La percentuale tiene conto di fasi e cicli annidati: un ciclo interno riempie lo spazio di un passo di quello esterno.
Mostrare avanzamento e tempo che resta riduce l'incertezza di chi aspetta (Myers 1985, doi:10.1145/317456.317459).

**Interrompi.** Solo gli amministratori lo vedono, accanto all'avanzamento. Chiede una conferma nella pagina stessa,
senza finestre di dialogo, perché annulla il lavoro:
- un lavoro **in coda** non parte;
- un lavoro **in corso** si ferma alla segnalazione successiva, di norma entro un secondo, o al più alla fine del passo in corso.

**Annullamento.** Ogni modulo gira in **una sola transazione**: se si interrompe, o va in errore, nelle schede non resta
nulla di ciò che aveva scritto. Prima, un errore a metà lasciava i dati scritti fino a quel punto. Il registro dice
«interrotto» o «errore», e l'attività compare come «interrotta». Poter fermare un'azione lunga è uno dei controlli che
l'utente deve avere (Nielsen e Molich 1990, doi:10.1145/97243.97281).

**API:** `POST arricchimenti/<id>/interrompi/` (solo amministratori). Il registro (`GET arricchimenti/`) e le attività
portano `avanzamento` con quota, fase, passi, secondi trascorsi e stima di quelli che restano.

## Esplora: la rete si sta aggiornando

Richiesta del 14 dicembre: la piccola scritta «aggiornamento…» non bastava. Mentre la rete si ricalcola, chi guarda va
avanti sulla rete vecchia; se la rete non cambia, resta sorpreso.

- **Subito.** Appena si cambia una scelta compare la barra «Ricalcolo la rete · grafo, mappa e lettura mostrano ancora
  quella di prima», prima ancora che parta la richiesta. Un riscontro entro un decimo di secondo fa sentire che il
  sistema ha risposto ([Card, Robertson e Mackinlay 1991](https://doi.org/10.1145/108844.108874)). La barra scorre
  finché il calcolo dura: un'indicazione di avanzamento rende l'attesa più tollerabile e dice che il lavoro procede
  ([Myers 1985](https://doi.org/10.1145/317456.317459)).
- **La rete vecchia si vela.** Grafo, mappa, linea del tempo e pannello di lettura si schiariscono e non rispondono ai clic
  (attributo `inert`) finché il calcolo non finisce. Il velo compare dopo 0,15 secondi, così le risposte rapide non
  lampeggiano. I filtri restano liberi: un nuovo cambio annulla il calcolo precedente.
- **Alla fine, che cosa è cambiato.** «Aggiornata: 280 persone (prima 312), 1.010 legami (prima 1.204)», e il conteggio
  in alto si illumina per un momento. Se la rete è identica (stessa impronta) si dice «Nessun cambiamento: con queste
  scelte la rete è la stessa di prima». Un ridisegno senza segnale passa inosservato, anche quando la differenza è grande
  ([Rensink, O'Regan e Clark 1997](https://doi.org/10.1111/j.1467-9280.1997.tb00427.x)). Lo stesso vale per i
  cambiamenti nelle visualizzazioni di dati ([Nowell, Hetzler e Tanasse 2001](https://doi.org/10.1109/INFVIS.2001.963274)).
  L'avviso si spegne da solo dopo 6 secondi (9 se non è cambiato nulla). Resta sempre annunciato ai lettori di schermo
  (`role="status"`).
- **Dopo un errore.** «Rete non aggiornata: … Si vede ancora quella di prima», con **Riprova**. Il velo resta finché la
  rete non è di nuovo calcolata.
- Al primo caricamento non si annuncia nulla. Con «Movimento ridotto» attivo nel sistema, barra e icona non si muovono.

Codice: `frontend/src/esplora.ts` (`esitoAggiornamento`, `reteSuperata`) e `EsploraView.vue`.

## Attese: che cosa sta caricando (REQ-UI-37)

Ogni volta che il portale aspetta una risposta dal server lo dice sull'elemento che l'aspetta, non in un punto generico
della pagina:

| Dove | Che cosa si vede |
|---|---|
| Pulsante premuto | la rotellina al posto dell'icona; non si ripreme finché la risposta non arriva |
| Campo di testo o menu | la rotellina dentro il campo, a destra |
| Tabella o elenco che si ricarica | i dati di prima restano, velati, con la rotellina sopra |
| Parte della pagina non ancora arrivata | la rotellina con una frase: «Carico le fonti…» |
| Apertura di un'altra pagina | una striscia che scorre sotto la testata |

- «Nessun risultato» compare solo dopo la risposta. Se si cambia filtro mentre si aspetta, vale solo l'ultima richiesta.
- Non si mostrano gli aggiornamenti periodici in sottofondo (attività in corso, notifiche, registro) né i dati di
  contorno che nessuno ha chiesto e che, se mancano, non cambiano la lettura (i gruppi proposti dal catalogo, il numero
  delle proprie decisioni, il vocabolario delle relazioni in Esplora).
- Chi ha chiesto al sistema di ridurre le animazioni vede il segno fermo; i lettori di schermo ricevono `aria-busy` e, dove
  c'è una frase, `role="status"`.

Per chi sviluppa: `usaAttesa()` in `src/attesa.ts` tiene il conto delle richieste; l'aspetto viene da `aria-busy` in
`style.css` (per tabelle ed elenchi il contenitore ha la classe `attende`); `Rotella.vue` serve dove non c'è ancora niente;
`IconaAzione` ha la proprietà `occupato`. Un test (`tests/attesa-ovunque.test.ts`) fallisce se un componente che chiede
dati al server non mostra l'attesa; le eccezioni sono elencate lì con il motivo.

## Collegamenti fuori dal portale (REQ-UI-46)

Un collegamento a un altro sito si apre in una nuova finestra; pagine, esportazioni e pannello di amministrazione del
portale restano nella stessa. La regola è una sola, in `src/collegamenti.ts`: vale per ogni collegamento, anche per quelli
scritti dalla libreria della mappa e per quelli che si aggiungeranno, senza doverlo indicare ogni volta.

## Icone con suggerimento

Le azioni che si ripetono, o che occupano spazio prezioso, diventano icone.

| Sezione | Azioni |
|---|---|
| Fonti | indicatori di qualità, testo, revisione |
| Revisione | rivedi un'edizione, decidi, segnala, cambia o ritira la segnalazione, usa una segnalazione, pagine |
| Esplora | Indietro e Avanti, Esporta, Grafo, Mappa, Grafo e mappa, Matrice, apri e chiudi i filtri |

Restano parole i comandi che sono il contenuto della pagina: le domande di Esplora, Base e Avanzata, i moduli con la
motivazione. Le icone sole si capiscono meno delle icone con etichetta
([Wiedenbeck 1999](https://doi.org/10.1080/014492999119129)), quindi ogni icona ha il suo suggerimento.

Il componente `IconaAzione.vue`:

- il nome accessibile è l'etichetta completa, per esempio «Indicatori di qualità di Saba Malaspina 6»;
- il suggerimento compare al passaggio del mouse, dopo 0,35 secondi, e subito al fuoco da tastiera;
- si chiude con Esc e resta mentre il puntatore ci sta sopra (WCAG 2.1, criterio 1.4.13);
- come scheda usa `aria-selected`, come interruttore `aria-pressed`.

Gli esiti delle edizioni e le gravità delle anomalie hanno colore, icona e parola. Il colore da solo non basta.

## Che cosa puoi fare qui

Fonti e Revisione si aprono con il riquadro «Che cosa puoi fare qui». Dice il ruolo di chi guarda: senza accesso, con
accesso, amministratore, oppure versione dimostrativa in sola lettura. Elenca le azioni della sezione:

- **quelle permesse**, con il segno di spunta e, se si fanno altrove, il collegamento (per esempio «Amministrazione →
  Edizioni»);
- **le altre**, con il lucchetto e chi può farle. Quando basta un account c'è anche «Accedi».

Il riquadro è una riga piccola, sempre chiusa quando si apre la pagina, con il ruolo e il conto («con accesso · 2 su 6»).
Si apre a richiesta, così aiuta senza ingombrare la vista (scelta di Alessandro De Troia, 14 dicembre 2026).

Nelle pagine, le azioni non permesse **non spariscono**: restano al loro posto con il lucchetto. Al clic non fanno nulla
e mostrano il motivo, per esempio «Decidi l'esito dell'edizione — solo un amministratore». Così chi guarda sa prima
del clic che cosa succederà, e se non succede sa perché
([Vermeulen et al. 2013](https://doi.org/10.1145/2470654.2466255);
[Hutchins, Hollan e Norman 1985](https://doi.org/10.1207/s15327051hci0104_2)).

| Azione | Senza accesso | Con accesso | Amministratore |
|---|---|---|---|
| Vedere edizioni, qualità, testo, anomalie, statistiche | sì | sì | sì |
| Costruire, leggere e citare le reti in Esplora | sì | sì | sì |
| Scaricare una rete da Esplora (`esporta.md`) | no | sì | sì |
| Segnalare che cosa fare di un'anomalia, ritirare la segnalazione | no | sì | sì |
| Decidere un'anomalia, decidere in blocco | no | no | sì |
| Ricontrollare un'edizione, rieseguire i controlli | no | no | sì |
| Decidere l'esito di un'edizione | no | no | sì |
| Importare o aggiornare edizioni, fissare la versione in uso | no | no | sì |

Nella versione dimostrativa si può soltanto leggere. Le regole restano decise dal server: l'interfaccia le anticipa
soltanto (`frontend/src/permessi.ts`).

## Fonti e corpus: elenco per gruppi (REQ-UI-27)

Richiesta di Alessandro De Troia del 15 dicembre 2026. La pagina «Fonti e corpus» è un elenco per tutti, che parte dal riepilogo e mostra i dettagli a richiesta (Shneiderman 1996, doi:10.1109/VL.1996.545307).

**Che cosa si vede di ogni fonte:**
- nome, portale, tipo, anni coperti, curatori, licenza;
- versione in uso, con il suo esito, se è fissata e quante versioni ci sono;
- che cosa contiene: documenti, menzioni, persone, luoghi;
- stato della revisione:
  - una barra con le anomalie riviste sul totale;
  - quelle da rivedere per gravità e le segnalazioni in attesa.

  Il bordo della riga dice lo stato in breve: da rivedere, rivista, senza anomalie.
- azioni a icone:
  - indicatori di qualità e confronto con la versione precedente;
  - lettura del testo;
  - revisione;
  - apertura nel portale.

**Come si trova una fonte:**
- Un campo cerca per nome, titolo del portale, curatore o gruppo.
- Filtri per stato: da rivedere, riviste, senza anomalie, non importate, disattivate.

**Gruppi.** Un gruppo raccoglie più fonti che lo storico riconosce come una sola opera o serie, come i volumi dei Registri della cancelleria angioina (Pasin, Bradley 2015, doi:10.1093/llc/fqt037).
- Nella pagina:
  - i gruppi restano chiusi, con il numero di fonti e una barra della revisione di tutto il gruppo;
  - si aprono con un clic, oppure da sé quando una ricerca o un filtro vi trova qualcosa.
- Regole:
  - una fonte sta in un solo gruppo;
  - un gruppo non è un corpus: non porta date e non entra nella datazione ereditata.
- In Esplora un gruppo si cerca per nome tra le fonti e aggiunge in un colpo tutte le sue fonti.

**Che cosa fanno gli amministratori:**
- **Creano un gruppo** con «Nuovo gruppo»:
  - nome e descrizione;
  - le fonti, cercate come in Esplora;
  - l'ordine, proposto per numero di volume (romano o arabo) e cambiato con le frecce.

  Quando il catalogo di un portale raccoglie già più fonti importate (per Mezzogiorno medievale «I Registri, un archivio per volume»), la pagina lo propone: il gruppo si crea con un clic e si controlla prima di salvarlo.
- **Cambiano o sciolgono un gruppo** dalla sua testata. Lo scioglimento chiede conferma, e le fonti restano.
- **Spostano una fonte** in un gruppo o fuori dalla sua riga.
- **Scelgono il nome di una fonte** dalla sua riga:
  - il titolo del portale resta sempre visibile;
  - «Torna al nome del portale» annulla la scelta (Nielsen, Molich 1990, doi:10.1145/97243.97281);
  - finché il nome non è scelto, segue il catalogo quando il portale lo cambia; scelto, resta, e il nuovo titolo del portale si registra comunque.

**API:**
- `GET fonti/panoramica/`
- `POST fonti/<id>/nome/`
- `POST fonti/<id>/gruppo/`
- `gruppi/`: elenco, creazione, `PATCH`, `DELETE`
- `GET gruppi/proposte/`

### Scollegare o eliminare edizioni e gruppi (REQ-AGG-10)

Richiesta di Alessandro De Troia del 15 dicembre 2026. Con una cinquantina di edizioni non era chiaro dove togliere
un'edizione: la disattivazione stava in Amministrazione → Versioni (ora Edizioni), l'eliminazione non c'era, e per un gruppo bisognava
ripetere tutto per ogni volume.

**Un solo punto.** Gli amministratori trovano l'icona «Scollega o elimina» in due posti di «Fonti e corpus»:
- sulla riga di ogni fonte;
- sulla testata di ogni gruppo, per tutte le sue fonti in una volta.

Il pannello si apre solo a richiesta.

**Prima i numeri.** Il pannello dice che cosa cambierebbe:
- versioni, documenti, menzioni e anomalie;
- le schede coinvolte e quante di queste compaiono anche in altre fonti.

Dire le conseguenze prima dell'azione evita errori che non si annullano (Norman 1983, doi:10.1145/2163.358092).

Poi propone due strade affiancate.

**Scollega (consigliato).** È la disattivazione di REQ-AGG-09:
- la fonte resta con versioni, schede e decisioni, ma non conta più in schede, reti, Esplora, mappe, date e controlli;
- non si aggiorna di notte;
- serve un motivo, e si ricollega quando si vuole.

Per un gruppo vale per tutte le fonti, con una sola notifica agli altri amministratori.

**Elimina definitivamente.** Se ne vanno le versioni con documenti, frasi, menzioni, affermazioni e anomalie. Delle schede
coinvolte:
- quelle che restano senza menzioni si eliminano;
- restano quelle su cui qualcuno ha lavorato: decisioni personali, proposte, dati esterni, regole di corrispondenza,
  appartenenze, o un'altra scheda unita a loro che resta;
- restano anche le reti salvate, ma senza quelle versioni non si possono ricalcolare.

L'edizione resta nel catalogo, non più seguita, e si può reimportare. Per un gruppo si elimina anche il gruppo.

Per confermare si scrive il nome esatto della fonte o del gruppo (Nielsen, Molich 1990, doi:10.1145/97243.97281).
L'eliminazione è un lavoro in coda: compare tra le Attività in corso e il pannello ne dice l'esito.

**Decidere una volta sola per il gruppo.** Dalla testata del gruppo, «Decidi in blocco anomalie ed esito di tutte le
edizioni del gruppo» apre la vista Decidi della Revisione con la scelta già fatta. La stessa scelta c'è in Revisione
per ogni edizione che appartiene a un gruppo. Vale per due decisioni:
- la decisione in blocco sulle anomalie aperte, con gli stessi filtri;
- l'esito delle edizioni.

Riguarda le versioni in uso delle fonti collegate del gruppo. «Unire» resta una decisione da prendere coppia per coppia.

**API:**
- `GET fonti/<id>/rimozione/` e `GET gruppi/<id>/rimozione/`: il riepilogo;
- `POST gruppi/<id>/attiva/`, con `attiva` e `motivo`;
- `POST fonti/<id>/elimina/` e `POST gruppi/<id>/elimina/`, con `conferma` uguale al nome;
- `gruppo: true` in `POST anomalie/decidi-in-blocco/` e in `POST versioni/<id>/esito/`.

## Revisione: consultare e decidere (REQ-UI-28, REQ-UI-34)

Fino al 19 dicembre 2026 la revisione aveva due viste, «Consulta» e «Decidi». Ora è una pagina sola: tutti
consultano, chi ha un account segnala, gli amministratori decidono sul posto, e ogni scelta dice prima che cosa farà
ai dati. I dettagli sono in [revisione.md](revisione.md).

## Che cosa manca

- Notifiche per email: oggi solo nel portale.
- Verifica dell'usabilità con gli storici (REQ-CMP-11), anche per la nuova navigazione.

## Moduli: elenco, opzioni e bibliografia (REQ-UI-30)

Richiesta di Alessandro De Troia del 15 dicembre 2026. La scheda **Moduli** dell'amministrazione elenca connettori, arricchimenti, regole dei controlli e misure delle reti, raccolti per tipo e con una ricerca per nome, metodo o autore. Prima l'elenco, poi i dettagli a richiesta (Shneiderman 1996, doi:10.1109/VL.1996.545307).

Ogni modulo si apre con:
- la descrizione;
- il collegamento alla documentazione;
- la bibliografia, con i DOI come collegamenti;
- le opzioni.

Per ogni opzione si vedono il valore in vigore, una spiegazione e il valore predefinito. Le opzioni cambiate sono segnate e tornano al predefinito una per una o tutte insieme (Nielsen, Molich 1990, doi:10.1145/97243.97281). Tutti vedono le opzioni; le cambiano gli amministratori, e resta chi le ha cambiate e quando. Valgono dalla prossima esecuzione del modulo. Le opzioni di un criterio ordinato (per esempio il verso delle unioni) si riordinano con le frecce.

Nella scheda Arricchimenti i moduli sono chiusi e si aprono uno alla volta, ciascuno con il collegamento alle sue opzioni e alla sua bibliografia.

**API:**
- `GET moduli/`;
- `GET`, `POST` e `DELETE` su `moduli/<tipo>/<nome>/`; `DELETE ?chiave=` riporta al predefinito una sola opzione.

Il codice è in `rfm.plugins.Opzione` e `apps/sources/opzioni.py`.


## Il progetto

Richiesta di Alessandro De Troia del 23 dicembre 2026 (REQ-UI-49). **Il progetto** è la pagina iniziale (`/`) e la prima voce del menu; presenta il
portale a chi non lo conosce: che cos'è, i motivi, le fonti, come leggere le reti, i progetti collegati, gli autori, le
licenze.

- Fonti e corpus, prima pagina iniziale, sta in `/fonti`. `/progetto` porta a `/`. Dopo l'accesso, se non c'è una pagina da
  riaprire, si va alle fonti. Le notifiche e le attività registrate prima con `/` portano a `/fonti`.
- L'indice a sinistra porta alle sezioni e segna quella che si sta leggendo. Ogni sezione ha il suo indirizzo, per esempio
  `/#autori`. Sul telefono l'indice sta sopra il testo.
- Le **note di rilascio** (REQ-UI-54) dicono in parole che cosa offre ogni versione e che cosa ancora manca, dalla più
  recente. Stanno in `frontend/src/rilasci.ts`; quelle per chi installa il portale in [CHANGELOG.md](../CHANGELOG.md). Un
  test verifica che la prima sia il rilascio in uso e che versioni e date coincidano.
- I motivi riprendono le note di metodo: [domande-reti-storiche.md](domande-reti-storiche.md),
  [comprensione-delle-reti.md](comprensione-delle-reti.md) e [rete-o-documentazione.md](rete-o-documentazione.md).
- Le descrizioni di CESURA, Textor, Mezzogiorno medievale e Gens Capitanatae APS sono ricavate dai loro siti, letti il 23 dicembre 2026. Stanno
  in `frontend/src/crediti.ts` (`PROGETTI_COLLEGATI`), il resto in `frontend/src/views/ProgettoView.vue`.
- Con il portale riservato si apre senza accesso quando è aperta almeno una sezione (REQ-NF-14, REQ-NF-23), perché non legge dati. I collegamenti alle
  sezioni chiuse non compaiono. Senza sezioni pubbliche chiede l'accesso come il resto.

## Icona del portale

Richiesta di Alessandro De Troia del 23 dicembre 2026 (REQ-UI-53). L'icona è in stile 8 bit e unisce rete, mappa e tempo:
una clessidra con una mappa di terre e mare nella parte alta e una rete di tre nodi in quella bassa. L'ha scelta
l'autore tra quattro proposte.

- È un file solo, `frontend/public/favicon.svg`, usato nella scheda del browser e accanto al nome nella testata.
- Il disegno è una griglia di 16×16 punti: a 16 e a 32 pixel resta nitido, perché ogni punto occupa pixel interi.
- Accanto al nome è decorativa (`alt=""`): il nome del portale è già scritto e i lettori di schermo non lo ripetono.

## Bibliografia

Richiesta di Alessandro De Troia del 22 dicembre 2026 (REQ-UI-40). La sezione **Bibliografia** raccoglie per temi gli
studi, le edizioni e le norme che il portale usa davvero, cioè quelli citati nelle note di questa cartella o nel codice.
Le voci di Medieval SNA non ancora lette restano solo nell'elenco di
[bibliografia-medievalsna.md](bibliografia-medievalsna.md).

- Ogni voce sta in un tema solo, quello per cui il portale la usa.
- Sotto la voce ci sono le note che la citano; il codice compare solo se nessuna nota la cita.
- «Non letto per intero» ripete ciò che dichiara la nota.
- «Citato, non letto» (`soloCitata`) segna le opere riprese dalla bibliografia di uno studio su richiesta: per ora quelle
  dello studio sulla battaglia di Benevento ([bibliografia-benevento.md](bibliografia-benevento.md)).
- Il tema scelto sta nell'indirizzo, per esempio `/bibliografia?tema=diplomatica`.
- Con il portale riservato la sezione si apre solo dopo l'accesso, come le altre tranne Esplora e «Il progetto».

**Aggiungere uno studio.** Le voci stanno in `frontend/src/bibliografia.json`. Quando una nota cita un DOI nuovo, si
aggiunge la voce con il tema e la nota: altrimenti il collaudo dell'interfaccia si ferma e dice quale DOI manca.
