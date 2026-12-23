# Proposte sulla marcatura dei passi

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Chi legge una fonte nota spesso che una marcatura è sbagliata o incompleta. Un esempio: il testo dice «Federicus
Lancee», l'edizione ha marcato solo «Federicus» e lo ha ricondotto a Federico II. Chi ha un account può proporre di
marcare tutto il tratto, «Federicus Lancee», e di ricondurlo a Federico Lancia. Un amministratore decide
(REQ-MOD-13). Vale per ogni tipo di scheda: persone, luoghi, gruppi, istituzioni.

Le proposte da decidere si vedono sempre: il loro numero compare sulla voce Amministrazione del menu e sulla scheda
Proposte (REQ-UI-32).

## Proporre, dal Lettore o dalla scheda

Si parte in tre modi:

- **da una menzione:** un clic sulla menzione e poi «Proponi una correzione». Il tratto parte da quello marcato;
- **dalla scheda:** nella vista Menzioni di ogni scheda (persona, luogo, gruppo), «Proponi una correzione» accanto a
  una menzione apre lo stesso modulo sotto di lei, sul passo intero (`GET /api/segmenti/<id>/`, con le sue
  menzioni), non sul contesto tagliato dell'elenco. Si apre un modulo alla volta;
- **da un tratto del testo:** si seleziona il tratto, anche non marcato, e poi «Proponi una marcatura». Il tratto deve
  stare in un solo passo.

Il modulo va **a passi**, uno alla volta, perché non riempia il pannello: si vede solo ciò che serve ora.

1. **Il tratto:** il testo evidenziato, i pulsanti per allargarlo o stringerlo e, se si parte da una menzione, come è
   marcato ora.
2. **La scheda:** in cima il tratto scelto, come riassunto; sotto la ricerca o la scheda nuova. «Avanti» si attiva
   solo a scheda scelta.
3. **Controlla e invia:** tratto → scheda, che cosa cambierebbe, la nota e l'invio.

I passi fatti restano in alto come collegamenti, e anche «Indietro» riporta al passo prima: le scelte non si perdono.
A ogni passo il fuoco va al titolo del modulo, così chi usa un lettore di schermo sa dove si trova.

Il pannello del Lettore non costringe a scorrere fino in fondo alla pagina:

- **sullo schermo largo** resta accanto al testo, sotto la barra in alto, e se è più alto dello schermo scorre dentro
  di sé. Mentre si propone mostra solo il modulo; chiudendolo torna la menzione;
- **sul telefono** il pannello starebbe sotto tutto il testo. Con una menzione, un tratto selezionato o una proposta
  diventa un foglio fisso in basso, alto al massimo il 60% dello schermo, con un pulsante per chiuderlo. Il testo resta
  dov'era.

Ecco che cosa si decide nei passi:

- **Il tratto** si allarga o si stringe di una parola ai due lati con i pulsanti accanto al testo evidenziato. Sui
  telefoni selezionare con precisione è scomodo, e così non serve. Gli spazi ai margini si tolgono da soli. Il tratto
  è lungo al massimo 500 caratteri.
- **La scheda** è una esistente, cercata per nome o forma, di ogni tipo o di un tipo scelto, oppure una nuova, con
  nome e tipo (persona, luogo, gruppo, istituzione). Una scheda ricondotta a un'altra porta alla scheda principale.
- **Una nota** dice a chi decide perché: che cosa dice il testo, una fonte che lo conferma.

Prima dell'invio il server dice che cosa cambierebbe:

| Avviso | Quando |
|---|---|
| sostituisce | una marcatura sta tutta dentro il tratto: se la proposta è accettata, lascia il posto a quella nuova |
| in parte | una marcatura esce dal tratto: anche questa si toglie, ed è bene controllare |
| tipo | il tratto passa a una scheda di altro tipo (per esempio da persona a gruppo) |
| omonima | si propone una scheda nuova, ma ce n'è già una dello stesso tipo con lo stesso nome |
| esclusa | la scheda scelta è esclusa dalle reti |

Si rifiuta una proposta che non cambia nulla («è già marcato così») o uguale a una ancora in attesa.

Chi propone ritrova le proprie proposte in Amministrazione → Proposte. Lì le ritira finché sono in attesa e legge
l'esito con la motivazione; l'esito arriva anche tra le notifiche.

## Decidere, in Amministrazione → Proposte

Le proposte sulle citazioni sono nella casella delle proposte, con il tipo «Citazioni» (`proposte-coda.md`).
Ogni proposta mostra:

- il passo, con il tratto evidenziato e qualche parola prima e dopo;
- la marcatura di prima, barrata (o «non marcato»), e quella proposta, con la scheda o il segno «scheda nuova»;
- fonte, documento (un collegamento al Lettore), chi propone e quando;
- nota e avvisi.

Per rifiutare serve una motivazione, che chi ha proposto legge. Accettare fa queste cose, in un'unica transazione:

1. se la scheda è nuova, la crea provvisoria. Nella sua storia resta che nasce dalla proposta;
2. toglie le menzioni toccate dal tratto e le **fotografa** nella proposta (superficie, scheda, provenienza, certezza,
   stato). Così si sa sempre che cosa c'era prima;
3. crea la menzione proposta, con provenienza «interpretazione dello studioso», certezza alta e stato convalidato.
   `resp` dice chi l'ha proposta e chi l'ha accettata;
4. invalida i risultati delle reti in memoria, che si ricalcolano.

Le menzioni tolte si cancellano e non si segnano come rifiutate. Le reti contano le menzioni senza guardare lo stato
di revisione, quindi una menzione rifiutata ma presente continuerebbe a pesare.

## Il contatore delle proposte da decidere

Gli amministratori vedono un numero sulla voce Amministrazione del menu e sulla scheda Proposte, come i contatori
dei social network. Il numero somma le proposte sulle schede (REQ-MOD-10), sulle citazioni, sulle date nel testo
(REQ-ARR-32), le parentele proposte da Wikidata (REQ-ARR-21) e le relazioni da rivedere (REQ-ARR-17, REQ-UI-36).

- Si aggiorna ogni minuto, solo con la pagina in primo piano, e subito dopo ogni decisione.
- Sparisce quando non ci sono proposte. Oltre 99 diventa «99+».
- Il nome accessibile della voce dice il numero e il dettaglio per tipo, per esempio «Amministrazione: 5 proposte da
  decidere: 2 sulle schede, 3 sulle citazioni».
- Come per le notifiche, niente si apre da solo.

## Limiti

- **Il testo della fonte non si corregge** (REQ-CON-04). Si propone che cosa è marcato e a quale scheda rimanda, non
  una lettura diversa.
- **Una rielaborazione della versione** ricrea documenti e passi, e le proposte accettate si riapplicano da sole.
  Restano legate al passo per segnatura del documento e posizione del passo. Si riapplica solo se il tratto ha
  ancora lo stesso testo; altrimenti la rielaborazione conta la proposta tra quelle «non ritrovate».
- **Una versione nuova** della fonte riceve le marcature accettate, se il passo si ritrova; quando diventa la versione in
  uso, le proposte passano a lei (`docs/versioni-e-schema.md`).
- In futuro le proposte accettate potranno andare a Textor come proposte di marcatura (REQ-CON-11).

## API

| Metodo e percorso | Chi | Che cosa |
|---|---|---|
| `GET /api/proposte-citazioni/` | con accesso | le proprie proposte; gli amministratori vedono tutte. Filtri `?stato=`, `?versione=`, `?segmento=` |
| `POST /api/proposte-citazioni/` | con accesso | `segmento`, `start`, `end` (in caratteri nel passo), `entita` oppure `nuova: {label, kind}`, `menzione` (facoltativa), `nota`. Con `anteprima: true` restituisce tratto e avvisi senza salvare |
| `DELETE /api/proposte-citazioni/{id}/` | chi l'ha fatta | ritira una proposta in attesa |
| `POST /api/proposte-citazioni/{id}/esito/` | amministratori | `esito`: `accettata` o `rifiutata`, con `motivazione` |
| `GET /api/proposte/da-decidere/` | amministratori | `{schede, citazioni, date, wikidata, relazioni, totale}` |

Il testo del Lettore (`GET /api/versioni/{id}/testo/`) ora dà anche l'`id` di ogni menzione, per partire da quella.

Codice:

- backend: `backend/apps/factoids/citazioni.py` (regole), il modello `PropostaMenzione` in
  `backend/apps/factoids/models.py`, e le notifiche in `backend/apps/notifications/segnali.py`;
- frontend: `frontend/src/components/ProponiCitazione.vue`, `ProposteCoda.vue`, `VoceProposta.vue` e `frontend/src/proposte.ts`
  (contatore).

Test:

- `backend/tests/integration/test_proposte_citazioni.py`;
- `frontend/tests/proposte-citazioni.test.ts`.
