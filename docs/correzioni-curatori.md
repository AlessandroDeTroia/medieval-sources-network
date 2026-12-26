# Correzioni per i curatori della fonte (REQ-ARR-06)

Leggendo un'edizione nel portale si decidono cose che servono anche a chi la cura: un nome che manca, una voce doppia
nell'indice, una data che non torna. Da **Fonti e corpus**, il comando «Correzioni per i curatori» di ogni fonte dice quante
sono, per tipo, e le mette in un file da mandare ai curatori. Lo vedono solo gli amministratori. Il portale non manda nulla
da sé.

Per le edizioni di Textor resta la via diretta, [Verso Textor](connettore-textor.md), che propone le stesse correzioni ai
curatori: le marcature già pronte da applicare, le altre come suggerimenti. Resta fuori solo ciò che riguarda l'edizione
intera e non un passo. Il file serve a tutte le altre edizioni e a chi vuole leggere le correzioni insieme; ciò che è già
stato inviato a Textor è segnato, con l'esito.

## Che cosa contiene

Solo ciò che **una persona** ha deciso e che la versione in uso non dice già.

| Tipo | Che cosa |
|---|---|
| `marcatura` | marcature proposte su un passo e accettate; nomi non marcati, convalidati; menzioni ricondotte a un'altra scheda |
| `togliere` | menzioni marcate dall'edizione e rifiutate |
| `data` | date scritte nel testo e accettate |
| `unione` | due voci dell'indice riconosciute come la stessa persona, luogo o gruppo |
| `identificazione` | nomi o voci ricondotti a una voce dell'indice o a un elemento di Wikidata, con un'unione decisa da qualcuno |
| `tipo` | voci del tipo sbagliato, per esempio un luogo marcato come persona |
| `relazione` | relazioni marcate dall'edizione, corrette o rifiutate |
| `segnalazione` | anomalie riviste: date messe da parte («escludi»), marcature di tipo sospetto escluse, rinvii e identificativi in comune tra voci tenute distinte, difetti del file (riferimenti rotti, relazioni incomplete, date non normalizzate, metadati mancanti, schema non rispettato) |

Il testo della fonte non si corregge (REQ-CON-04). Restano fuori:

- ciò che è in attesa, rinviato o deciso «va bene»;
- le scelte che riguardano il portale e non l'edizione, come le figure bibliche tolte dalle reti;
- le unioni fatte da una regola e i rinvii «vd.» che l'edizione dichiara già;
- le decisioni in conflitto con una versione nuova della fonte (REQ-AGG-05), finché non si sciolgono: il riquadro dice quante;
- le unioni tra nomi che l'edizione non ha in un indice, se nessuno li ha identificati;
- le relazioni che l'edizione non marca, lette dal portale o da uno studioso.

## I due formati

- **Pagina da leggere (HTML)**: in testa edizione, curatori, versione, DOI e impronta del file importato; poi le correzioni
  per tipo, ognuna con il passo e le parole evidenziate. Si apre nel browser e si stampa.
- **Tabella (CSV)**, UTF-8, separata da virgole: una riga per correzione, con edizione e versione su ogni riga.

| Colonna | Significato |
|---|---|
| `chiave` | identifica la correzione, per parlarne con il portale |
| `documento`, `titolo_documento`, `passo` | dove: la chiave del documento nell'edizione e, per Textor, il riferimento DTS; altrimenti il paragrafo |
| `parole`, `occorrenza`, `contesto` | le parole, quale volta compaiono nel passo (da 1) e il testo intorno |
| `nell_edizione`, `proposta` | che cosa dice l'edizione e che cosa si propone |
| `certezza`, `motivo`, `origine`, `decisa_il` | quanto è sicura la lettura, perché, chi l'ha trovata (modulo o studioso), quando si è deciso |
| `inviata_a_textor` | data dell'invio ed esito |

Per unioni, identificazioni e tipi il passo è un esempio: il primo in cui la voce è citata. Una cella che comincia con `=`,
`+`, `-` o `@` ha davanti un apostrofo, perché un foglio di calcolo non la esegua come formula.

I nomi di chi ha deciso non escono. I motivi sì, come sono stati scritti: conviene rileggere il file prima di mandarlo. Le
menzioni convalidate senza una proposta non registrano né motivo né giorno, e lì le due colonne restano vuote.

## API

`GET /api/fonti/<id>/correzioni/` dà i conti per tipo; con `?formato=csv` o `?formato=html` il file. Solo amministratori.

Codice: `backend/apps/sources/correzioni.py` (che cosa entra), `backend/rfm/correzioni.py` (i formati).
