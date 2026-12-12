# Duplicati tra fonti e concordanze tra documenti

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Due controlli che si somigliano: la stessa **persona** in due fonti (REQ-VAL-51) e lo stesso **atto** in due
edizioni (REQ-VAL-32). Nessuno dei due unisce nulla da solo: propone, scrive perché, e decide un
amministratore.

## Perché conta per le reti

Una persona divisa in due schede divide anche i suoi legami: nessuna delle due metà sembra centrale quanto la
persona intera. Gli studi sulle reti ricostruite da archivi giudiziari mostrano che alias, omonimie e
trascrizioni diverse sottostimano così la centralità ([Bright, Brewer e Morselli 2021](https://doi.org/10.1016/j.socnet.2021.01.006)
(non letto per intero)). All'opposto, due omonimi uniti per errore creano un ponte che non c'era. Per questo
il controllo deve essere preciso prima che ampio.

## Persone: confronto su più campi

**Il problema.** Fino alla versione precedente il controllo confrontava solo i nomi (Jaro-Winkler) e nella
versione dimostrativa segnalava 445 coppie, 412 di persone. Molte erano lo stesso nome di battesimo in casi
latini diversi («Philippo» e «Philippus», «Iohanne» e «Iohannes»), che da solo non dice nulla. Altre erano
persone diverse con nomi simili («Giovanni di Mareri» e «Giovanni di Trani»). E mancavano le coppie scritte in
latino in una fonte e in italiano nell'altra («Teobaldo Annibaldi» e «Theobaldus de Aniballis»).

**Il metodo.** È il modello di Fellegi e Sunter ([1969](https://doi.org/10.1080/01621459.1969.10501049)
(non letto per intero)), la base del record linkage anche per le fonti storiche
([Ruggles, Fitch e Roberts 2018](https://doi.org/10.1146/annurev-soc-073117-041447);
[Abramitzky et al. 2021](https://doi.org/10.1257/jel.20201599) (entrambi non letti per intero)). Ogni coppia di
fonti diverse si confronta su quattro campi, ognuno con un peso:

| Campo | Livelli | Da dove viene |
|---|---|---|
| nome di battesimo | uguale, simile, diverso | ricondotto alla stessa forma tra latino declinato e italiano con una tavola di equivalenze (`rfm/config/nomi.json`), sul modello della standardizzazione dei nomi nel linkage storico ([Bloothooft 1998](https://doi.org/10.1023/A:1001158516460); [Vick e Huynh 2011](https://doi.org/10.1080/01615440.2010.514849), non letti per intero) |
| cognome, soprannome o origine | concorda, discorda | «de Nasellis», «di Trani», «comes Sabaudie»: nella prosopografia medievale il descrittore territoriale è ciò che distingue gli omonimi ([Keats-Rohan 1999](https://doi.org/10.1017/9781846153105.003), non letto per intero); concorda con meno di una lettera su quattro diversa (distanza di Levenshtein) |
| titolo o ufficio | concorda, discorda | «conte», «marchio», «decano»; non quelli di un parente nella descrizione («nipote di Bertoldo marchese») |
| persone citate accanto | molti, uno, nessuno | i compagni nella stessa frase, confrontati per nome: due menzioni con gli stessi compagni sono più probabilmente la stessa persona ([Willigan e Lynch 1982](https://doi.org/10.1016/B978-0-12-757020-4.50014-6); [Bhattacharya e Getoor 2007](https://doi.org/10.1145/1217299.1217304), non letti per intero) |

**I pesi.** Il peso di un livello è log₂(*m*/*u*):
- ***m*** è quanto spesso il campo concorda tra due menzioni della stessa persona;
- ***u*** è quanto spesso concorda per caso tra persone diverse; si stima su 20.000 coppie a caso di fonti diverse.

Per il nome e per il cognome *u* è la frequenza del valore: un «Iohannes» o un «de Monte» pesano poco, un
«Galvanus» o un «Filangerius» molto. Un campo che manca in una delle due menzioni non pesa. Un accordo non pesa
mai contro (vincolo di monotonia).

**La probabilità.** Alla somma dei pesi si aggiunge la probabilità di partenza. Ogni persona ha al più un
corrispondente nell'altra fonte, quindi la quota di coppie vere non supera 1 diviso il numero di persone della
fonte più grande. Ne viene la probabilità che la coppia sia la stessa persona:
- **probabile** sopra 0,9, purché almeno un campo oltre al nome concordi: il solo nome non basta mai;
- **possibile** tra 0,5 e 0,9;
- sotto 0,5 la coppia non si segnala.

Le anomalie probabili hanno gravità media, le possibili bassa. Soglie e probabilità *m* stanno nella politica
dei controlli (`parametri.duplicati`).

**Perché le *m* sono dichiarate e non stimate.** La via classica stima *m* con l'algoritmo EM
([Jaro 1989](https://doi.org/10.1080/01621459.1989.10478785); [Enamorado, Fifield e Imai 2019](https://doi.org/10.1017/S0003055418000783),
non letti per intero). Sui dati della demo l'ho provata, il 12 dicembre 2026, e degenera: su 4103 coppie
candidate stima che il 99,9% siano vere. Le coppie candidate hanno già il nome uguale, e gli altri campi
mancano quasi sempre, quindi non resta nulla che separi le vere dalle false. Le *m* sono perciò valori
editoriali dichiarati:

| Campo | Livelli e *m* |
|---|---|
| nome | uguale 0,95 · simile 0,04 · diverso 0,01 |
| aggiunta | concorda 0,9 · discorda 0,1 |
| titolo | concorda 0,7 · discorda 0,3 |
| vicini | molti 0,2 · uno 0,2 · nessuno 0,6 |

**Niente scatola nera.** Ogni anomalia porta nell'evidenza:
- la probabilità e la probabilità di partenza;
- il valore di ogni campo nelle due menzioni, il livello e il peso;
- il modulo con la versione (`rfm.abbinamento 0.1`).

Il messaggio lo dice in una riga, per esempio: «probabile, probabilità 1.00: nome di battesimo uguale +9.8;
cognome, soprannome o origine concorda +8.0». È la richiesta di trasparenza della letteratura sul linkage
nominale ([Mandemakers 2026](https://doi.org/10.1080/1081602X.2026.2659954), non letto per intero).

**Luoghi e gruppi.** Restano confrontati per somiglianza del nome. Due luoghi omonimi con coordinate a più di
50 km non sono lo stesso luogo; sotto, la distanza è scritta nel messaggio.

## Valutazione sui dati della demo

Ho eseguito il controllo su una copia temporanea della base della demo, poi cancellata.

| | Prima | Dopo |
|---|---|---|
| duplicati candidati in tutto | 445 | 110 |
| di persone | 412 | 77 (42 probabili, 35 possibili) |
| di luoghi | 33 | 33 |

Delle 42 coppie probabili, 29 il controllo precedente non le trovava affatto: sono le persone scritte in latino
in una fonte e in italiano nell'altra. Qualche esempio:
- «Corrado Capece» / «Corradus Capicius»;
- «Fulco de Podio Riccardi» / «Fulco di Puy-Richard»;
- «Iacobus Neapoleon» / «Iacopo Napoleone Orsini».

Ho giudicato una per una tutte le coppie con le mie conoscenze del periodo. È una valutazione preliminare,
da rifare con uno storico come per il modulo delle relazioni.

| Esito | Coppie | Vere | Sbagliate | Dubbie |
|---|---|---|---|---|
| probabile | 42 | 39 | 0 | 3 |
| possibile | 35 | 22 | 4 | 9 |

- **Dubbie tra le probabili:** «Iohannes de Manerio» / «Giovanni di Mareri»; «Gervasius de Macina» / «Gervasio
  de Matino»; «Philippus de Monteforti» / «Filippo II di Montfort», che può essere un altro dei Montfort.
- **Sbagliate tra le possibili:** il nipote di Bertoldo di Hohenburg confuso con il marchese (due casi);
  «Ludovicus VIII» con il nipote Ludovico; «Rodulphus rex Romanorum» con un «Rodulfo» dei registri.

Le possibili sono appunto la coda da rivedere.

**Limiti:**
- **Copertura non misurata:** manca un campione di coppie vere marcate a mano.
- **Doppioni dentro i registri:** nei registri angioini ogni persona è una scheda per documento, così la stessa
  persona compare più volte (per esempio le coppie di Corrado Capece) e i doppioni interni non si cercano, come
  prima.
- **Tavola dei nomi:** copre i nomi più frequenti del Duecento meridionale e si allarga senza toccare il codice.

## Documenti: concordanze tra edizioni

Lo stesso atto può stare in più edizioni (registro e regesto, originale e copia, lettera inserita in una
cronaca). Si possono avere concordanze in due modi:

- **Tavola pubblicata.** `manage.py importa_concordanze tavola.csv --nome "Autore, opera, pagine"` legge un CSV
  con `fonte_a, documento_a, fonte_b, documento_b` (e facoltativamente `relazione` e `nota`). Le righe si
  accettano per l'autorità della tavola, che resta citata.
- **Proposte del portale.** `manage.py proponi_concordanze` confronta i documenti delle versioni più recenti
  di fonti diverse su quattro campi:
  - *data*: intervalli che si sovrappongono o distanti al più un mese;
  - *luogo di emissione*;
  - *persone in comune*, contate secondo la loro rarità;
  - *testo*: la quota delle sequenze di tre parole del testo più breve che compaiono nell'altro (contenimento,
    [Broder 1997](https://doi.org/10.1109/SEQUEN.1997.666900), non letto per intero), con almeno otto
    sequenze nel testo più breve.

La regola è dichiarata. Una coppia si propone se le date sono compatibili, il luogo non è in disaccordo e c'è
almeno una di queste due cose: metà del testo più breve contenuta nell'altro, oppure due persone rare in comune
con la data nota. Tra cronache la relazione proposta è «copia o inserto», tra fonti documentarie «stesso atto».
Le decisioni restano e le coppie rifiutate non si ripropongono. Un amministratore decide con l'API
`concordanze/<id>/decidi/`, sempre con una motivazione; l'elenco `concordanze/` è visibile a tutti.

**Valutazione sui dati della demo:**
- **Prima prova sbagliata:** con sequenze di cinque lettere dava 2298 proposte, tutte false. Un breve atto
  latino ritrovava metà delle sue sequenze di lettere dentro qualunque libro di cronaca, perché sono
  combinazioni comuni della lingua.
- **Con sequenze di tre parole:** resta una proposta sola, ed è vera. Il libro 8 dello Pseudo-Iamsilla e il
  capitolo 8 del libro II di Saba Malaspina condividono 105 sequenze, il 55% del passo di Saba: è lo stesso
  racconto della cattura di Corrado d'Antiochia a Monticchio, con frasi identiche («cuius cordis intrinseca
  generi captio violenta pupugerat»). Saba riprende qui il testo dello Pseudo-Iamsilla.
- **Limite:** tra registri e cronache non ci sono atti comuni, quindi la regola sui documenti d'archivio
  (date, persone, luogo) si potrà misurare solo con un secondo archivio documentario, per esempio i Regesta
  Imperii.

## Codice e test

- `backend/rfm/abbinamento.py`, `backend/rfm/config/nomi.json`, `backend/apps/quality/portal.py`;
  test in `tests/unit/test_abbinamento.py` e `tests/integration/test_controlli.py`.
- `backend/rfm/concordanze.py`, `backend/apps/sources/concordanze.py`, modello `Concordanza` (migrazione
  `sources.0006`), comandi `importa_concordanze` e `proponi_concordanze`, API `concordanze/`;
  test in `tests/unit/test_concordanze.py` e `tests/integration/test_concordanze.py`.
- Nel registro dei plugin: `abbinamento-persone` e `concordanze-documenti`, con i riferimenti.

## Da fare

- Campione di coppie vere marcato a mano, per misurare la copertura; revisione con uno storico.
- Doppioni dentro la stessa fonte quando le schede sono per documento (registri angioini).
- Le concordanze accettate nelle reti (un atto, non due) e nel Lettore (rimando all'altra edizione).
- Schermata di revisione per duplicati e concordanze, oggi visibili nelle anomalie e nell'API.
