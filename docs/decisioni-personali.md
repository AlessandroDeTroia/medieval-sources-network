# Decisioni personali sulle schede

Requisiti REQ-MOD-08, REQ-MOD-09, REQ-MOD-10 e REQ-MOD-15. Ogni utente può unire, separare ed escludere le schede nella propria
vista. La base comune resta com'è, finché un amministratore non accetta una proposta.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

## Perché per utente

Dire che due nomi indicano la stessa persona è un'identificazione: un'ipotesi dello studioso, non un dato della fonte.
La prosopografia la tiene distinta dalle attestazioni e la attribuisce a chi la propone (Bradley e Short 2005; Pasin e
Bradley 2015). Due studiosi possono legittimamente non essere d'accordo, e un'identificazione sbagliata cambia le reti
di tutti. Per questo una decisione presa da un utente vale solo per lui. La base comune cambia soltanto quando un
amministratore accetta una proposta motivata.

## Che cosa si può decidere

Dalla scheda, nel riquadro «Le mie decisioni», dopo l'accesso. Ogni decisione può avere una nota (la fonte, il
regesto, il ragionamento).

| Decisione | Effetto nella tua vista |
|---|---|
| **Unisci a un'altra scheda** | la scheda è ricondotta all'altra: menzioni, legami e reti si sommano |
| **Separa per me dall'unione** | se la base comune ha ricondotto la scheda a un'altra, per te torna distinta |
| **Escludi dalle mie reti** | la scheda non entra nelle tue reti (per esempio una figura non storica) |
| **Rimetti nelle mie reti** | una scheda esclusa nella base comune torna nelle tue reti |

Per ogni scheda si tiene una sola decisione sull'identità (unire o separare) e una sola sulle reti (escludere o
rimettere). Una nuova decisione dello stesso tipo sostituisce la precedente. **Annulla** la toglie.

## I problemi segnalati prima di unire

Unire è la decisione più rischiosa. Prima di salvarla il portale controlla le due schede, con le unioni che hai già
deciso, e segnala:

- **stessa frase**: le due schede compaiono insieme nella stessa frase. Di solito sono due persone diverse, come padre
  e figlio o due omonimi;
- **tempi lontani**: le loro menzioni distano più di 60 anni, cioè più di una vita adulta;
- **identificativi esterni diversi**: per lo stesso archivio di autorità (Wikidata, VIAF…) hanno valori diversi;
- **scheda esclusa**: la scheda a cui la riconduci è esclusa dalle reti. È solo un'informazione: lo sarà anche questa.

Se ci sono problemi, il portale li mostra e chiede di confermare con «Unisci comunque». La decisione conserva gli
avvisi, che accompagnano anche l'eventuale proposta.

Il portale rifiuta invece di unire schede di tipo diverso (una persona e un luogo) e di unire due schede che nella tua
vista sono già la stessa. Rifiuta anche di separare una scheda che la base comune non ha ricondotto a nessuna. Le
catene di unioni si seguono fino in fondo, e i cerchi non possono formarsi: se il bersaglio è già ricondotto alla
scheda, le due risultano già la stessa.

## La vista personale

- **In Esplora**, chi ha decisioni personali vede l'interruttore «con le mie decisioni sulle schede (N)».
  L'indirizzo prende `vista=personale` e la sintesi dice quante decisioni sono applicate. Senza accesso, o senza
  decisioni, la rete è quella della base comune e la pagina lo dice.
- **Nella scheda**, «comprese le schede che ho ricondotto a questa» mostra anche le menzioni delle schede unite.
- **Nelle reti salvate**, una rete salvata con la vista personale ha nei filtri le operazioni usate e la loro impronta
  SHA-256. Si ricalcola uguale anche se poi cambi idea, e la sua impronta è diversa da quella della stessa rete nella
  base comune. Le reti salvate prima di questa funzione non cambiano.

## L'elenco delle mie decisioni (REQ-MOD-15)

Tutte le proprie decisioni sono in **Le mie decisioni sulle schede**. Ci si arriva da tre punti: in Esplora, sotto
l'interruttore, con «Vedi le mie decisioni e proponile»; nella scheda, dal riquadro «Le mie decisioni»; ovunque, dal
menu dell'utente in alto a destra. L'indirizzo è `/amministrazione?scheda=proposte&vista=decisioni`.

Per ogni decisione si leggono la scheda, la nota, gli avvisi, la data e che cosa è successo alla proposta. Si filtrano
quelle mai proposte, in attesa di risposta o rifiutate. Se ne scelgono una o più e si inviano con **Proponi
all'amministratore**: ciascuna tiene la sua nota, e una nota comune vale per quelle che non ne hanno. Una proposta
rifiutata si può rimandare. **Annulla** toglie la decisione dalla propria vista, ma non ritira una proposta già inviata.

## Dalla vista personale alla base comune

Da ogni decisione, nella scheda o nell'elenco, si crea una proposta, con la nota e gli avvisi. In *Amministrazione →
Proposte*, nella casella delle proposte (`proposte-coda.md`), con il tipo «Schede»:

- ognuno vede le sue proposte, con l'esito; le sue decisioni sono in «Le mie decisioni sulle schede»;
- un amministratore vede tutte le proposte e le **accetta** o le **rifiuta**. Per rifiutare serve una motivazione, che
  chi ha proposto legge accanto alla decisione;
- si **filtrano** per stato, tipo e scheda. Una scheda si sceglie con l'imbuto accanto al suo nome nel dettaglio
  di una proposta, e si sceglie se la si vuole come scheda proposta, come bersaglio o tutte e due: così si vede insieme
  tutto ciò che la riguarda;
- si **decidono più proposte insieme**, anche insieme a voci di altri tipi: si scelgono una per una, tutte quelle
  mostrate o tutte quelle dei filtri, poi «Accetta…» o «Rifiuta…» (con la motivazione), sempre dopo un'anteprima e
  una conferma. Ogni proposta si decide da sé: una che non si può decidere
  (già decisa da altri, o un'unione circolare, cioè verso una scheda già ricondotta a questa) non ferma le altre,
  resta scelta e il resoconto dice perché.

Accettare una proposta cambia la base comune per tutti. Un'unione diventa `merged_into`, un'esclusione diventa
`escluso_dalle_reti`. La scheda conserva la storia della modifica nei suoi attributi: proposta, chi l'ha fatta, chi
l'ha accettata e quando. La decisione personale, ormai superflua, si toglie. Le reti salvate prima restano verificabili:
Esplora avverte se con i dati attuali la stessa combinazione dà un risultato diverso.

Nel pannello Django le decisioni personali sono in sola lettura, perché appartengono all'utente. Le proposte si leggono
lì, ma il loro esito si decide dall'interfaccia, che registra chi decide e quando.

## API

| Metodo e percorso | Uso |
|---|---|
| `GET /api/decisioni/?entita=<id>` | le mie decisioni (tutte o di una scheda) |
| `POST /api/decisioni/` | `{entita, tipo, bersaglio?, nota?, conferma?}`; 409 con `avvisi` se ci sono problemi e manca `conferma: true` |
| `DELETE /api/decisioni/<id>/` | annulla una decisione |
| `POST /api/decisioni/<id>/proponi/` | propone la decisione per la base comune |
| `POST /api/decisioni/proponi/` | `{ids, nota?}`: ne propone più insieme; risponde `{proposte, errori}` |
| `GET /api/proposte/?stato=&tipo=&scheda=&ruolo=` | le mie proposte, o tutte per un amministratore; `scheda` comprende le schede ricondotte a essa, `ruolo` è `proposta`, `bersaglio` o (se manca) tutte e due |
| `POST /api/proposte/<id>/esito/` | `{esito: accettata\|rifiutata, motivazione}`, solo amministratori |
| `POST /api/proposte/esiti/` | `{ids, esito, motivazione}`: lo stesso esito per più proposte; risponde `{decise, errori}`. L'interfaccia usa ora `POST /api/proposte/coda/decidi/` (`proposte-coda.md`) |
| `GET /api/esplora/?vista=personale` | esplorazione con le mie decisioni |
| `GET /api/entita/<id>/menzioni/?vista=personale` | menzioni comprese quelle delle schede che ho ricondotto |

La versione dimostrativa non ha accesso, quindi non mostra queste funzioni.

## Riferimenti

- Bradley, J., Short, H. (2005). Texts into databases: the evolving field of new-style prosopography. *Literary and
  Linguistic Computing* 20 (Suppl. 1), 3–24. [doi:10.1093/llc/fqi022](https://doi.org/10.1093/llc/fqi022)
- Keats-Rohan, K. S. B. (a cura di) (2007). *Prosopography Approaches and Applications: A Handbook*. Oxford, Unit for
  Prosopographical Research (Prosopographica et Genealogica 13).
- Pasin, M., Bradley, J. (2015). Factoid-based prosopography and computer ontologies: towards an integrated approach.
  *Digital Scholarship in the Humanities* 30(1), 86–97. [doi:10.1093/llc/fqt037](https://doi.org/10.1093/llc/fqt037)

## Correggere un'unione della base comune (REQ-MOD-11)

Un'unione accettata nella base comune può essere sbagliata. Può riguardare due persone diverse, oppure essere fatta nel
verso sbagliato: per esempio Carlo I d'Angiò ricondotto a «Karolus» invece del contrario. Un amministratore la corregge
dalla scheda, sempre con un motivo:

- **Annulla l'unione.** La variante torna una scheda a sé, con le sue menzioni.
- **Rendi principale.** L'unione si rovescia: la variante diventa la scheda principale, e la vecchia principale diventa
  una sua variante. Anche le altre varianti della vecchia principale passano alla nuova, così nessuna resta ricondotta
  a una variante.

I comandi stanno in due punti:
- nella scheda della variante, sotto l'avviso «Variante ricondotta a…»;
- nella scheda principale, alla voce **Decisioni → Varianti ricondotte a questa scheda**.

Ogni passo resta nella storia (`attrs.storia`) di tutte le schede toccate: chi, quando, perché e da quale scheda
principale. Così l'operazione si può rifare a ritroso. Le reti e le pagine delle schede usano subito la nuova base
comune. Le decisioni personali degli utenti restano come sono.

API, solo amministratori: `POST /api/entita/<id>/separa/` e `POST /api/entita/<id>/inverti/`, con `{"motivo": "…"}`.
Rispondono `400` se la scheda non è ricondotta a nessuna o se manca il motivo.
