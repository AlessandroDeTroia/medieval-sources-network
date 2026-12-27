# Le decisioni già prese e i moduli di arricchimento (REQ-ARR-38)

**La regola:** un modulo di arricchimento non ripropone ciò su cui qualcuno ha già deciso, e parte dalle unioni e dalle
divisioni già fatte. Si ripropone solo ciò che cambia nel testo quando si pubblica una versione nuova della fonte. Vale
per tutti i moduli, anche per quelli che verranno.

## Che cosa conta come decisione

| Decisione | Dove si prende | Effetto sui moduli |
|---|---|---|
| Unione di due schede | proposte, revisione, scheda | le due schede sono una sola: nomi, forme, citazioni e identificativi dell'una valgono per l'altra |
| Unione rifiutata, «tenere entrambi», «va bene» su un doppione | proposte, revisione | non si propone di unirle, e l'unione automatica non le tocca |
| Separazione, divisione | scheda, proposte, revisione | lo stesso; tra le schede divise non si spostano nemmeno le citazioni, già assegnate da chi ha diviso |
| Scheda tenuta o rimessa nelle reti, o «va bene» su un tipo sospetto | proposte, revisione | non si propone di escluderla |
| Tipo della scheda cambiato a mano | scheda | non si propone, citazione per citazione, il tipo che le è stato tolto |
| Proposta su una citazione rifiutata, marcatura rifiutata | proposte, Lettore | in quel passo quella scheda non torna |
| Citazione rivista o scritta da una persona | proposte, Lettore | in quel passo non si propone nulla |
| Identificativo messo da parte o rifiutato | revisione, proposte | non si aggiunge, non si propone e non si usa per leggere un archivio |
| Relazione, data, concordanza decisa | proposte | non torna; se è simmetrica («fratello di») nemmeno nell'altro verso |
| Decisione personale sulle schede | propria vista | conta solo per i moduli avviati da chi l'ha presa |

**Una decisione vale per la scheda principale di oggi.** Se l'unione di A con B è stata rifiutata e poi A è ricondotta a C,
non si propone nemmeno C con B. Se invece dopo il rifiuto qualcuno ha unito A e B, vale l'unione, che è più recente.

## Che cosa guarda ogni modulo

| Modulo | Che cosa è cambiato |
|---|---|
| Confronto di una fonte con le schede | guardava i numeri di scheda di allora: dopo un'unione la stessa domanda tornava. Ora vede anche separazioni e divisioni, e non propone di escludere chi si è scelto di tenere |
| Gruppi, luoghi e persone nelle citazioni | se il gruppo nuovo («Francesi») è stato unito a un altro usa quello, invece di proporne uno nuovo; rispetta il tipo scelto a mano e le marcature rifiutate |
| Menzioni tra schede omonime | non sposta citazioni tra schede divise; rispetta separazioni, revisioni e marcature rifiutate |
| Nomi e date non marcati | rispetta anche le proposte rifiutate, non solo le menzioni; una marcatura rifiutata non insegna più una forma |
| Wikidata, Norman Sicily Project, Regesta Imperii | usano l'identificativo portato da una scheda unita; un codice VIAF o GND rifiutato non torna da un altro elemento; niente parentele di una scheda con sé stessa |
| Coordinate e identificativi dei luoghi | lo stesso; non rimettono un codice GeoNames messo da parte o rifiutato; non toccano coordinate convalidate |
| Relazioni dalle formule | niente relazioni tra due schede ora unite; una relazione simmetrica decisa vale nei due versi |
| Concordanze tra documenti | due schede unite sono la stessa persona anche con nomi diversi; le marcature rifiutate non contano |
| Doppioni e unione automatica (controlli) | vedono anche rifiuti, separazioni e divisioni |

## La casella delle proposte

Una decisione può rendere inutili altre proposte in attesa. Dopo ogni decisione, e alla fine di ogni modulo, escono da sole
quelle **fatte da un modulo** che:

- uniscono schede già unite, tenute distinte o di tipo ormai diverso, o ripetono la stessa domanda dopo un'unione;
- escludono una scheda già esclusa o che si è scelto di tenere;
- riguardano una citazione che intanto qualcuno ha deciso;
- propongono un identificativo che la scheda ha già. Una parentela già nota, o tra due schede ora unite, resta accanto alla
  scheda come informazione.

Le proposte scritte da una persona non si toccano mai. Le relazioni tra due schede unite non si cancellano: spariscono da
«da decidere» e tornano se l'unione si annulla. Accettare una proposta vecchia di un modulo unisce le schede principali di
oggi e non disfa un'unione fatta nel frattempo.

Le proposte rimaste in attesa da prima si puliscono alla prima decisione, o al primo avvio di un modulo.

## Quando il testo cambia

Le decisioni passano alla versione nuova dove il passo è lo stesso ([versioni-e-schema.md](versioni-e-schema.md)). Dove il
testo è cambiato i moduli possono proporre di nuovo, e se la fonte cambia proprio ciò su cui si era deciso nasce un conflitto
da risolvere (REQ-AGG-05).

## Limiti

- Una decisione su una citazione vale per quella citazione: rifiutare «Gallicorum» come gruppo in un passo non dice nulla
  degli altri passi. Fanno eccezione i nomi mai visti, che si ricordano per tutta la fonte.
- Le separazioni accettate come proposta prima del 27 dicembre 2026 non dicevano da quale scheda: si ricava dall'unione
  precedente nella storia della scheda. Se quell'unione l'aveva fatta l'importazione, la storia non la riporta e la
  separazione non si riconosce.
- Un identificativo condiviso da due schede tenute distinte resta segnalato nei controlli: è l'identificativo a essere
  sbagliato per una delle due.
- Se la scheda principale ha un elemento Wikidata suo, quello di una scheda unita non si legge: il contrasto è già tra le
  anomalie («identificativi in contrasto»).

## Per chi scrive un modulo nuovo

- Schede: `apps.prosopography.decisioni.Decisioni(autore)`. Le proposte si creano con `proponi_unione` e
  `proponi_esclusione`, che non ne creano se c'è già una decisione. Gli identificativi si leggono con `identificativi`.
- Citazioni: `apps.sources.decisioni.DecisioniSulPasso(versione)`, e si salva solo con `salva`. Il codice del modulo va
  aggiunto a `MODULI`, così le sue proposte superate escono dalla casella.
- Un test controlla che nessun file crei proposte per un'altra strada
  (`backend/tests/integration/test_decisioni_e_moduli.py`).
