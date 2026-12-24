# Qualità dei dati: indicatori d'insieme e schede

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-QUA-08 e REQ-QUA-09, realizzati nella pagina «Qualità dei dati» (`/qualita`), che si apre da Fonti e corpus e,
per una rete, dalla finestra di esportazione di Esplora.

## Che cosa si vede

- **La scheda di un corpus**: tutto il portale, una raccolta, un gruppo di fonti o alcune fonti scelte. Dice a che cosa
  serve, che cosa contiene, come sono stati riconosciuti persone e luoghi, la qualità, i controlli FAIR, i limiti, le
  edizioni con versione e licenza.
- **La scheda di una rete**: quella che Esplora mostra con gli stessi parametri, o una rete salvata. Dice che cosa sono nodi,
  legami e pesi, com'è fatta la rete, chi sono i nodi, e poi la qualità delle edizioni da cui viene.
- **Raccolte e gruppi a confronto**, per chi ha un account.

Ogni scheda si scarica come testo (Markdown) e come dati (JSON-LD), e ha un'impronta: stesso contenuto, stessa impronta.

| Indirizzo della pagina | API | Che cosa dà |
|---|---|---|
| `/qualita` | `/api/qualita/scheda/` | tutto il portale |
| `/qualita?raccolta=<slug>`, `?gruppo=<id>`, `?fonti=<id>,<id>` | gli stessi parametri | un corpus |
| `/qualita?tipo=rete&<parametri di Esplora>` | `/api/esplora/scheda/` | la rete mostrata |
| `/qualita?rete=<id>` | `/api/reti/<id>/scheda/` | una rete salvata |
| – | `/api/qualita/` | gli indicatori di portale, raccolte e gruppi |

`?formato=jsonld` dà la scheda in JSON-LD.

## Gli indicatori di un insieme (REQ-QUA-08)

Ogni edizione ha già i suoi indicatori (`backend/rfm/quality.py`). Per un insieme servono due letture.

**Dalle edizioni.** Pipino, Lee e Wang ([2002](https://doi.org/10.1145/505248.506010)) distinguono tre forme per una misura
di qualità: il rapporto semplice, il minimo o massimo, la media pesata. Il minimo è la scelta prudente, perché il valore
dell'insieme non supera quello della sua parte peggiore. Il portale mostra insieme le ultime due:

- la **media pesata**, in cui ogni edizione pesa per ciò che l'indicatore conta: menzioni per la tracciabilità, i
  riferimenti validi e le anomalie gravi; persone e luoghi per le identificazioni; schede per i duplicati; anomalie gravi e
  medie per le decisioni riviste. Per gli altri indicatori ogni edizione vale uno;
- l'**edizione più debole**, con il suo nome, perché una media buona può nasconderla.

Accanto c'è il numero di edizioni misurate: un valore che manca non vale zero e non vale «a posto». I livelli (a posto,
attenzione, critico) usano le soglie del profilo predefinito, uguali per tutte le edizioni dell'insieme; le deroghe di una
raccolta valgono solo nella sua scheda.

Un insieme **non ha un esito né un voto unico**. L'esito (accettato, con riserva, in quarantena) decide quale versione di
un'edizione entra nel portale, e su un insieme non decide nulla. Un voto unico chiederebbe pesi tra indicatori diversi che
nessuno ha giustificato, mentre una misura di qualità deve potersi interpretare
([Heinrich et al. 2018](https://doi.org/10.1145/3148238)).

**Nell'insieme.** Alcune cose si vedono solo mettendo insieme le edizioni, e si contano sui dati di adesso:

- persone, luoghi e gruppi **distinti**: le schede unite contano una volta. Nella media la stessa persona citata in tre
  edizioni pesa tre volte, qui una: per questo le due quote di «persone identificate» possono essere diverse;
- quante schede compaiono in più edizioni e quante sono citate una volta sola;
- quante menzioni vengono dall'edizione maggiore. Con fonti frammentarie le misure di una rete riflettono anzitutto le
  fonti ([Düring 2016](https://doi.org/10.1093/oso/9780198748519.003.0011));
- le anomalie che i controlli rilevano ancora. Quelle dell'intera base di dati, come le schede doppie tra edizioni diverse,
  contano solo per il portale.

Contano le versioni in uso delle fonti attive. Le schede escluse dalle reti restano fuori.

## Le schede (REQ-QUA-09)

**Corpus.** La traccia è quella delle *datasheets for datasets* ([Gebru et al. 2021](https://doi.org/10.1145/3458723)): scopo,
composizione, raccolta, trattamento, usi, distribuzione, manutenzione. Alkemade et al.
([2023](https://doi.org/10.5334/johd.124)) l'hanno adattata al patrimonio culturale, dove un corpus è il risultato di scelte
di conservazione, edizione e digitalizzazione: la scheda lo dice in apertura e tra i limiti.

**Reti.** La traccia è quella delle *network cards* ([Bagrow, Ahn 2022](https://doi.org/10.1007/s41109-022-00514-7)): che cosa
sono nodi, legami e pesi, poi la struttura (gradi, coesione, componenti, diametro, assortatività), poi origine e limiti.

- Le misure sono quelle della rete mostrata. Se Esplora la riduce ai nodi più legati, la scheda lo dice prima dei numeri.
- Il diametro è quello della parte maggiore. L'assortatività è la correlazione tra i gradi ai due capi dei legami
  ([Newman 2002](https://doi.org/10.1103/PhysRevLett.89.208701)).
- Diametro e coesione non si calcolano sulle reti molto grandi, e la scheda lo scrive.
- Una rete salvata resta sulle versioni con cui fu calcolata, anche se oggi se ne usano altre.

**FAIR.** I principi ([Wilkinson et al. 2016](https://doi.org/10.1038/sdata.2016.18)) si controllano uno per uno, con il nome
delle edizioni che non li soddisfano:

| Principio | Controllo su ogni edizione |
|---|---|
| F1 | ha un DOI |
| F2 | dichiara titolo, curatori e data |
| A1 | si raggiunge da un indirizzo web |
| I3 | almeno una persona o un luogo rimanda a un archivio di autorità |
| R1.1 | dichiara una licenza; la licenza permette di ridistribuire il testo |
| R1.2 | dichiara la versione |
| R1.3 | il file rispetta lo schema che dichiara |

Non c'è un punteggio unico. Il modello di maturità della Research Data Alliance dà agli indicatori priorità diverse
([Bahim et al. 2020](https://doi.org/10.5334/dsj-2020-041)), e le metriche FAIR nascono per dire a chi pubblica che cosa
migliorare ([Wilkinson et al. 2018](https://doi.org/10.1038/sdata.2018.118)). I controlli sono una scelta del portale ispirata
a questi lavori, non una certificazione. Non si giudicano i principi che dipendono dall'archivio di ogni edizione o che il
portale non può verificare da solo: F3, F4, A1.1, A1.2, A2, I1, I2. «Non verificabile» vuol dire che il controllo non si è
potuto fare, per esempio perché l'edizione non dichiara uno schema.

**Dati per le macchine.** Il JSON-LD descrive il corpus o la rete come `Dataset` di schema.org, con le edizioni in
`isBasedOn`, e le misure con il *Data Quality Vocabulary* del W3C
([Albertoni, Isaac 2021](https://doi.org/10.3233/SW-200382)).

## Chi vede che cosa

Con il portale riservato la scheda di un corpus si legge se è aperta la sezione «fonti», quella di una rete se è aperta
«esplora» (`MSN_SEZIONI_PUBBLICHE`). A chi non ha un account la scheda arriva senza ciò che riguarda la revisione: esiti,
versioni in attesa, anomalie, indicatori che le contano, livelli. L'impronta è la stessa per tutti, perché si calcola sulla
parte pubblica. Il confronto tra raccolte e le schede delle reti salvate chiedono un account.

## Che cosa manca

- Le parti scritte a mano per una singola raccolta: oggi c'è la sua descrizione, il resto è comune a tutte.
- Le precisioni dei moduli e gli errori della fonte, che nessuna edizione misura ancora: la scheda li nomina.
- Un DOI per la scheda e per i dati ricavati: oggi il DOI è quello del portale.
