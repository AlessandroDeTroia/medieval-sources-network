# La casella delle proposte

In Amministrazione → **Proposte** c'è tutto ciò che aspetta una decisione, in un posto solo (REQ-UI-36). Prima
c'erano due schede, Proposte e Relazioni. Anche una relazione letta da un modulo è però una proposta: entra nelle
reti, ma finché nessuno la guarda è «non verificata». Ora le due schede sono una.

La casella si usa come la posta elettronica: a sinistra l'elenco, a destra il dettaglio della voce aperta. Si scorre
con la tastiera e, dopo ogni decisione, si apre da sola la voce seguente.

Il vecchio indirizzo `?scheda=relazioni` porta alla casella con le sole relazioni.

Le decisioni già prese, le unioni e le divisioni valgono per tutti i moduli: [decisioni-e-moduli.md](decisioni-e-moduli.md).

## Che cosa c'è

| Tipo | Che cosa si propone | Da chi | Documento |
|---|---|---|---|
| Conflitti | tenere una decisione già presa o seguire la fonte, che in quel punto è cambiata (REQ-AGG-05); solo amministratori e solo versioni in uso | l'aggiornamento o la rilettura di una fonte | `versioni-e-schema.md` |
| Schede | unire, separare, escludere o rimettere nelle reti una scheda (REQ-MOD-10) | studiosi, dalle decisioni personali | `decisioni-personali.md` |
| Citazioni | marcare un tratto di un passo come una scheda (REQ-MOD-13) | studiosi, dal Lettore o dalla scheda; il modulo «disambiguazione», con certezza e schede omonime (REQ-ARR-11); il modulo «non-marcati», per i nomi mai visti (REQ-ARR-10); il modulo «tipo-citazioni», per i popoli marcati come luoghi e il contrario (REQ-ARR-36) | `proposte-citazioni.md`, `disambiguazione.md`, `non-marcati.md`, `tipo-citazioni.md` |
| Date | una data scritta nel passo e non marcata (REQ-ARR-32) | il modulo «non-marcati» | `non-marcati.md` |
| Archivi esterni | una parentela verso un'altra persona del portale (REQ-ARR-21, REQ-ARR-34); una carica, un evento o un identificativo VIAF o GND (REQ-ARR-21); il luogo di GeoNames che corrisponde a una scheda (REQ-ARR-16) | la lettura di Wikidata, del Norman Sicily Project o di GeoNames | `wikidata.md`, `norman-sicily.md`, `geonames.md` |
| Relazioni | una relazione tra due schede letta in un passo (REQ-ARR-17) | moduli, fonti, studiosi | `relazioni-multilivello.md` |
| Partecipazioni | chi partecipa a un atto e con quale ruolo (REQ-MOD-03) | il modulo delle relazioni | `titoli-e-ruoli.md` |
| Titoli | un titolo o un ufficio di una persona, senza luogo (REQ-MOD-03) | il modulo delle relazioni | `titoli-e-ruoli.md` |
| Concordanze | lo stesso atto in due edizioni: stesso atto, regesto, copia o inserto, citato (REQ-VAL-32) | `proponi_concordanze`, solo amministratori | `abbinamento.md` |

Le relazioni contano nel numero sulla voce Amministrazione del menu e sulla scheda Proposte (REQ-UI-32). Solo le
relazioni ancora «non verificate» sono da decidere. Le concordanze si vedono e si decidono solo dagli
amministratori, e contano solo se i due documenti sono in versioni in uso. Contano solo le relazioni delle versioni in uso e delle fonti
attive: una fonte spenta non riempie la casella.

## L'elenco e i filtri

In cima ci sono i **tipi**, ciascuno con il suo numero. Se ne accendono uno o più; «Tutte» li riaccende tutti. Sotto
ci sono i filtri comuni:

- **stato**: da decidere, accettate, rifiutate, tutte. Per le relazioni, «accettate» vuol dire convalidate o
  corrette;
- **cerca**: nomi delle schede, testo del passo, tipo di relazione, nota;
- **fonte**: solo le fonti attive. Le schede e i dati da archivi esterni non hanno una fonte, quindi con questo filtro si
  spengono;
- **scheda**: si sceglie dal dettaglio di una voce, con l'imbuto accanto al nome. Si sceglie poi se la si vuole come
  scheda proposta (o soggetto), come bersaglio (o oggetto) o in ogni ruolo. Comprende le schede ricondotte a essa;
- per le relazioni, **livello** e **origine** (dalla fonte, dalle formule, dallo studioso). Spengono gli altri tipi;
- per gli archivi esterni, **dato**: parentele, cariche, eventi, identificativi o luoghi. Spegne gli altri tipi;
- **ordine**: dalla più vecchia o dalla più recente.

Un tipo che i filtri escludono si spegne e lo dice, invece di mostrare zero. Tutti i filtri stanno nell'indirizzo:
si torna alla stessa vista e la si manda a un collega. Nell'indirizzo c'è anche la voce aperta.

L'elenco carica 40 voci alla volta; scorrendo con la tastiera verso la fine carica le seguenti da solo.

## Il dettaglio

Per ogni voce il dettaglio mostra:

- tipo, stato, titolo in una riga, chi propone e quando, fonte e documento, con un collegamento al Lettore;
- il **passo** con i tratti evidenziati: il tratto proposto (citazioni), la data (date), soggetto e oggetto
  (relazioni), la persona e le parole del titolo (partecipazioni, titoli). Per le relazioni c'è una legenda. Se le due schede non sono marcate nel tratto mostrato, lo dice;
- per un **conflitto**, che cosa diceva la fonte, che cosa si era deciso (chi, quando, perché) e che cosa dice la fonte
  adesso, con ciò che conta finché non si sceglie e il passo com'era, se il testo è cambiato;
- le **schede** coinvolte, ciascuna con il collegamento e con l'imbuto che filtra la casella su di essa;
- i fatti propri del tipo: la marcatura di prima, l'intervallo della data e l'indizione, l'elemento e la proprietà di
  Wikidata, l'origine, la certezza e i livelli della relazione;
- gli **avvisi** e la nota di chi propone;
- che cosa succede accettando, rifiutando o correggendo, detto prima di decidere (REQ-VAL-G9).

## Decidere una voce

Le regole di ogni tipo restano quelle di prima:

| Tipo | Accettare | Rifiutare | Correggere |
|---|---|---|---|
| Conflitti | «tieni la decisione», motivazione obbligatoria | «segui la fonte», motivazione obbligatoria | — |
| Schede, citazioni | motivazione facoltativa | motivazione obbligatoria | — |
| Date | motivazione obbligatoria | motivazione obbligatoria | il testo, la data o l'intervallo, e una motivazione |
| Archivi esterni | motivazione obbligatoria | motivazione obbligatoria | — |
| Relazioni | «convalida», nota facoltativa | nota obbligatoria | il tipo giusto e una nota |
| Partecipazioni, titoli | «convalida», nota facoltativa | nota obbligatoria | il ruolo o il titolo giusto, dal vocabolario, e una nota |

Un conflitto esce dall'elenco anche senza deciderlo qui, se il punto è stato messo a posto altrove: il Lettore, le relazioni,
l'unione di due schede ([versioni-e-schema.md](versioni-e-schema.md)). Deciso un conflitto escono con lui quelli che ne dipendevano.

Una relazione si corregge solo con un tipo adatto al suo oggetto (persona o luogo), diverso da quello che ha.

### Correggere una data

Una data proposta può essere giusta solo in parte: il modulo si ferma prima dell'indizione, legge un anno sbagliato,
o la data è un intervallo. **Correggi** (`C`) apre la correzione dentro la voce (REQ-UI-41):

- **il testo**: si seleziona nel passo il tratto giusto, oppure se ne spostano l'inizio e la fine una parola alla
  volta. Ci sono 400 caratteri prima e 400 dopo la data; il tratto è lungo al più 500 caratteri;
- **la data o l'intervallo**: nei campi «Dal» e «Al» si scrive l'anno (`1258`), il mese (`8/1258`) o il giorno
  (`10/8/1258`). Con «Al» vuoto vale il solo «Dal»: `1258` è tutto l'anno. Sotto si legge l'intervallo che ne risulta.

Il pulsante diventa **Accetta corretta**: la data corretta è la data propria del passo, se non ne ha già
una (altrimenti resta registrata come letta bene). L'indizione si rilegge nel
tratto nuovo e si confronta con la data nuova: se concorda la certezza è alta, se discorda è bassa, se non c'è è
media (o quella di prima, se è cambiato solo il testo). La lettura del modulo resta registrata e si vede nella voce
decisa; un rilancio del modulo non la ripropone. Si corregge una data per volta, e solo finché è da decidere.

Dopo la decisione la voce esce dall'elenco «da decidere», il suo numero scende e si apre la voce seguente. Chi ha
proposto legge l'esito e la motivazione.

## I tasti

| Tasto | Che cosa fa |
|---|---|
| `J` / `K` | voce seguente o precedente (nell'elenco anche `↓` `↑`, `Inizio`, `Fine`) |
| `X` | sceglie la voce aperta; con `Maiuscolo` sceglie l'intervallo dall'ultima scelta |
| `A` | accetta, o convalida una relazione |
| `R` | rifiuta; senza motivazione porta nel campo della motivazione |
| `C` | corregge il tipo di una relazione, un ruolo o un titolo; senza scelta porta nell'elenco. Per una data apre e chiude la correzione |
| `/` | va alla ricerca |
| `?` | mostra e nasconde i tasti |
| `Esc` | esce da un campo, chiude l'anteprima, annulla la scelta, sul telefono torna all'elenco |
| `Ctrl`/`Cmd` + `Invio` | nella motivazione, accetta |

I tasti non agiscono mentre si scrive in un campo, né nei menu e nelle finestre.

## Più voci insieme

Si sceglie con le caselle accanto alle voci, anche di tipi diversi; con `Maiuscolo` si sceglie un intervallo. La
casella in cima sceglie tutte le voci mostrate. Poi **«Scegli tutte le N dei filtri»** sceglie anche quelle non
ancora caricate, fino a 20.000.

Accetta…, Rifiuta… e (se le scelte sono tutte relazioni, tutte partecipazioni o tutti titoli) Correggi… non decidono subito. Prima arriva l'**anteprima**,
che per ogni tipo dice:

- quante voci si decidono e che cosa succede;
- quante se ne saltano e perché, raggruppate per motivo. Per esempio, «per rifiutare serve una motivazione»,
  «è già convalidato», oppure una relazione che non si può correggere in un tipo con un oggetto diverso.

Solo **Conferma** decide. Ogni voce si decide da sé: una che non si può decidere non ferma le altre e resta scelta,
e il resoconto dice quante sono state decise. Le relazioni si decidono con una sola scrittura per tutte, e le reti si
ricalcolano una volta.

## Chi non amministra

Chi non amministra vede le sue proposte sulle schede e sulle citazioni, in ogni stato, con l'esito e la
motivazione. Ritira le proposte sulle citazioni finché sono in attesa e non decide nulla. Il collegamento «Le mie
decisioni sulle schede» porta alle decisioni personali (REQ-MOD-08), che valgono solo nella propria vista.

## Sul telefono

Sotto i 900 pixel l'elenco occupa tutta la larghezza. Una voce aperta prende il suo posto e «← Elenco» torna
indietro, alla riga da cui si era partiti. Scorre la pagina e non la casella, così non ci sono due barre di
scorrimento una dentro l'altra.

## API

| Chiamata | Chi | Che cosa |
|---|---|---|
| `GET /api/proposte/coda/` | con accesso | una pagina della casella: `{totale, inizio, quante, per_tipo, risultati}`. Parametri: `tipi` (separati da virgole), `stato` (`attesa`, `accettata`, `rifiutata`, vuoto o `tutte`), `q`, `scheda`, `ruolo` (`proposta`, `bersaglio`, `entrambe`), `fonte`, `livello`, `origine`, `tipo_relazione`, `ordine` (`vecchie`, `recenti`), `inizio`, `quante` (al più 100). Chi non amministra vede solo le sue proposte sulle schede e sulle citazioni |
| `POST /api/proposte/coda/decidi/` | amministratori | `voci` (`["relazione:12", "scheda:3"]`) oppure `filtri` (gli stessi parametri), `esito` (`accetta`, `rifiuta`, `correggi`), `motivazione`, `tipo_relazione` (per correggere una relazione), `valore_corretto` (per correggere un ruolo o un titolo), `data_corretta` (per correggere una data: `{start, end, da, a}`, con `da` e `a` come `AAAA`, `AAAA-MM` o `AAAA-MM-GG`), `anteprima`. Risponde `{decise, errori: [{voce, errore}], per_tipo: {tipo: {decise, saltate}}, prova}` |
| `GET /api/proposte/da-decidere/` | amministratori | `{schede, citazioni, date, wikidata, relazioni, partecipazioni, titoli, totale}` |

Ogni voce ha i campi comuni (`voce`, `tipo`, `id`, `stato`, `stato_proprio`, `autore`, `quando`, `fonte`,
`contesto` come pezzi `{t, ruolo}`, `schede`, `avvisi`, `nota`, `motivazione`, `decisa_da`, `decisa_il`). Ha poi il
`dettaglio` del suo tipo, uguale a quello delle API di ogni tipo, che restano.

## Limiti

- Le parentele di Wikidata si propongono solo verso schede del portale (REQ-ARR-21).
- Le date si controllano sul calendario gregoriano, come nel resto del portale: il 29 febbraio degli anni bisestili
  solo nel giuliano (1300, 1400) non si può scrivere.
- «Tutte quelle dei filtri» si ferma a 20.000 voci per volta.

## File

- `backend/config/coda.py`: tipi, filtri, pagine, conteggi e decisioni in blocco;
- `backend/config/api.py`: `PropostaViewSet.coda_elenco`, `coda_decidi`, `da_decidere` e `voce_coda`;
- `frontend/src/components/ProposteCoda.vue` (casella), `VoceProposta.vue` (dettaglio), `MieDecisioni.vue`;
- `frontend/src/components/CorreggiData.vue`, `frontend/src/date-corrette.ts`: la correzione di una data;
- `frontend/src/proposte.ts`: titoli, effetti, regole della motivazione, contatore;
- `backend/tests/integration/test_coda_proposte.py`, `frontend/tests/proposte-coda.test.ts`.
