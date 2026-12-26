# Titoli delle persone e ruoli negli atti

Che cosa il portale legge, oltre alle relazioni, nei passi delle fonti (REQ-MOD-03): i **titoli e uffici** di una persona
quando il passo non dice dove né di chi («Gervasius, miles», «magister Robertus»), e la **partecipazione a un atto** con
il suo ruolo («Scriptum est nobili viro Gervasio»). Tutti e due si decidono nella casella delle proposte e si vedono
nella scheda.

## Perché

Nel modello a fattoidi ogni cosa detta di una persona è l'affermazione di un passo, con la sua provenienza
([Bradley e Short 2005](https://doi.org/10.1093/llc/fqi022); [Pasin e Bradley 2015](https://doi.org/10.1093/llc/fqt037)).
Alcune affermazioni legano due schede, e sono le relazioni ([relazioni-dalle-fonti.md](relazioni-dalle-fonti.md)). Un
titolo senza luogo e il ruolo in un atto non ne legano due: il modello li prevedeva, ma i titoli non li produceva nessuno
e le partecipazioni non si potevano rivedere.

## I titoli

Li legge il modulo «Relazioni dalle formule», nella stessa passata delle relazioni. Le regole sono in
`backend/rfm/titoli.py`, il vocabolario in `backend/rfm/config/titoli.json`: una settantina di voci italiane, ciascuna
con le forme latine e le abbreviazioni.

- Il titolo sta subito prima o subito dopo un nome già marcato, con in mezzo solo altri titoli o epiteti.
- Il caso della parola deve accordarsi con quello del nome, quando si riconosce.
- In un elenco, virgole e congiunzioni decidono a chi va il titolo. Una congiunzione prima del nome non si attraversa.
- Un titolo che la regola delle relazioni ha già letto con il suo luogo («comes Acerre», «castellanus castri Lucerie»)
  resta soltanto una relazione.
- «Dominus» e «fidelis» non sono mai titoli: il primo è un appellativo, il secondo dice un legame.
- Si salta ciò che è ambiguo: i soprannomi («dictus Comes»), una parola maiuscola che può essere un cognome («Nicolaus
  Rex»), i titoli seguiti da un numero, i santi, i titoli di un parente.

Lo stesso titolo della stessa persona si propone **una volta per documento**, nel primo passo in cui si legge. Deciso
in un passo, non torna da un altro passo dello stesso documento.

Ogni titolo nasce come inferenza non verificata, con il nome del modulo, la versione delle regole e la certezza (alta o
media). La data è quella del passo, se ne ha una sua, altrimenti quella del documento: dice quando la persona è chiamata così, non da quando a quando ebbe l'ufficio.

### Quanto sbaglia

Le regole sono state scritte e corrette leggendo i risultati, a più riprese. L'ultima misura è su un campione nuovo,
preso da quattro edizioni di controllo: due volumi dei Registri della cancelleria angioina (8 e 27), Huillard-Bréholles
III e il Codice diplomatico barese 3. Su 200 titoli presi a caso, 50 per edizione, **198 erano giusti**. I due errori («Mathei de Baczano mil., dicto Comiti»;
«Robbertus iud. Marci») hanno portato a due regole in più, aggiunte dopo la misura.

La lettura dei 200 casi è di Claude, non di uno storico: va ripetuta. Non è misurato quanti titoli **mancano**.

## I ruoli in un atto

Nei documenti il ruolo spiega la struttura più della compresenza (REQ-ARR-12; de Valeriola, Ruffini-Ronzani, Cuvelier 2022): chi
dà un atto e chi lo sottoscrive come testimone non stanno sullo stesso piano. Il modulo legge i ruoli dalle formule, solo
nelle fonti che non sono narrative: in una cronaca «Ego» e «presentibus» sono parole del racconto.

| Ruolo | Chi è | Che cosa lo dice |
|---|---|---|
| autore | chi dà l'atto, in nome proprio | «Fridericus, Dei gratia…»; il primo «Ego N.» o «Nos N. et N.» dell'atto privato |
| destinatario | a chi l'atto è indirizzato | «Scriptum est N.», «Mandatur N.» |
| beneficiario | chi riceve il bene o il diritto di cui l'atto dispone | «vendo tibi N.», «N. exequtoria concessionis» |
| intermediario | chi chiede o presenta l'atto per altri | solo a mano |
| esecutore | chi è incaricato di eseguire ciò che l'atto ordina o dispone | «(N., castellano, mandatum quod mittat…)», «executores» |
| giudice | il giudice davanti a cui l'atto è fatto | «in presentia N. iudicis», «Ego N. iudex» |
| notaio o scrittore | chi scrive o fa scrivere l'atto | «Quam te N. notarium scribere rogavi», «scripsit N.» |
| cancelliere o datario | la persona per le cui mani l'atto è dato, che risponde della spedizione | «Datum … per manus N.» |
| testimone | chi assiste all'atto o lo sottoscrive come testimone | «Ego N. testis sum», «Signum manus N.», «Testes sunt N. et N.» |

Una persona ha ogni ruolo una volta sola in un atto. Chi è citato senza una formula che ne dica il ruolo resta tra i
**nominati**: il re della datazione, i confinanti, i padri. Non è una partecipazione, e il portale non la scrive.

**La cerchia dei testimoni.** Di un testimone si dice se è della cerchia dell'autore o del beneficiario solo quando il testo lo
dichiara («consanguineus noster», «frater Robberti») o un'altra relazione dell'atto lo lega a uno dei due. Altrimenti è «non
nota», ed è il caso di quasi tutti: chi abbia scelto i testimoni spesso non si sa (Ruffini-Ronzani 2016). Un amministratore può
scriverla dal Lettore o dalla scheda; scriverla convalida la partecipazione.

Le definizioni sono brevi e del portale. Vanno confrontate da un diplomatista con il *Vocabulaire international de la
diplomatique* (a cura di M. M. Cárcel Ortí, 2ª ed., València 1997), che qui non è stato consultato.

### Quanto sbagliano le regole dei ruoli

Le regole sono state scritte su 12 edizioni di Mezzogiorno medievale (codici diplomatici, diplomi, registri angioini) e
corrette dopo una prima prova su altre 21. Poi si sono letti casi presi a sorte in 16 edizioni mai viste:

| Ruolo | Letti | Giusti |
|---|---|---|
| autore | 34 | 34 |
| testimone | 34 | 33 |
| giudice | 34 | 33 |
| notaio o scrittore | 34 | 34 |
| cancelliere o datario | 34 | 34 |
| beneficiario | 34 | circa 30 |
| esecutore | 4 | 3 o 4 |

Gli errori visti hanno portato ad altre correzioni; il beneficiario, rimisurato su tre edizioni ancora diverse, è giusto in 35
casi su 35. Per l'esecutore i casi sono troppo pochi: in altri registri angioini erano giusti 23 su 25, prima della correzione.

**Molti mancano.** In 26 atti presi a sorte da 13 delle edizioni mai viste, le regole trovano circa un terzo delle persone marcate che hanno un
ruolo (27 su 83, conto rapido). Sfuggono soprattutto gli atti in terza persona («Iohannes et Malfridus optulerunt»), chi
segue il primo autore in un elenco, le sottoscrizioni senza «testis» e i mandati. Le persone che l'edizione non marca non si
contano: nei diplomi di Federico II del 1220-1222 il nome dell'imperatore nell'intitolazione di solito non è marcato, e l'autore manca.

Tutte le letture sono di Claude, non di uno storico: vanno ripetute.

### Dove si vedono gli atti

- Nel **Lettore**, sotto il titolo di ogni documento: luogo, partecipanti ruolo per ruolo, nominati.
- Nella **scheda**, sotto «Relazioni»: gli atti a cui la persona partecipa; «Mostra chi altro vi partecipa» apre i
  partecipanti di ognuno, con il filtro per ruolo.
- Nell'**API** del portale: `GET /api/atti/` con `versione`, `scheda`, `ruolo`, `q` (titolo) e `pagina`. Un amministratore
  scrive la cerchia con `POST /api/atti/partecipazioni/<id>/cerchia/`. Chi non ha un account non vede lo stato della revisione.

Le battaglie, le assemblee e gli altri eventi delle cronache non sono atti: si registrano a mano ([gruppi-ed-eventi.md](gruppi-ed-eventi.md)).

## La revisione

In Amministrazione → Proposte ci sono due tipi in più, **Partecipazioni** e **Titoli**
([proposte-coda.md](proposte-coda.md)). Si convalida, si rifiuta con un motivo, o si corregge scegliendo dal vocabolario;
anche più voci insieme. Della lettura corretta resta quella di prima (`valore_proposto`), così il modulo non la
ripropone. Le decisioni seguono il testo quando una versione si rilegge o ne arriva una nuova
([versioni-e-schema.md](versioni-e-schema.md)).

Nella scheda i titoli stanno nella panoramica, con il numero di documenti e gli anni; gli atti stanno sotto le relazioni.
Ciò che è rifiutato o rinviato non si vede. Titoli e partecipazioni **non creano legami** nelle reti.

## Attivazione

La base di dati va migrata (`factoids/0010`). I titoli arrivano riavviando «Relazioni dalle formule» sulle edizioni già
importate; le partecipazioni già lette entrano nella casella da sole. Per i ruoli negli atti la base non va migrata: basta riavviare lo
stesso modulo. Le partecipazioni da rivedere diventano molte, alcune centinaia per edizione.

## Limiti

- Dai titoli al plurale («iudices», «milites») non si legge nulla.
- Un titolo lontano dal nome, o di una persona non marcata, non si legge.
- I titoli seguono la scheda a cui la fonte riconduce il nome. Dove una scheda riunisce più omonimi, i titoli si
  mescolano: nel terzo volume di Huillard-Bréholles la scheda «Henricus» risulta re, abate e vescovo. È un segno che la
  scheda va divisa ([schede-da-dividere.md](schede-da-dividere.md)).
- Un titolo o una partecipazione non si aggiungono ancora a mano dal Lettore.
- I ruoli si leggono solo in latino e solo per i nomi che l'edizione marca. Due omonimi nello stesso atto, se la fonte li
  riconduce a una voce sola, prendono i ruoli l'uno dell'altro.
- L'API pubblica delle schede non dà ancora titoli e atti.
- I nomi dei titoli in inglese, tedesco e francese aspettano la revisione di studiosi, come le altre traduzioni.

## File

- `backend/rfm/titoli.py`, `backend/rfm/config/titoli.json`: regole e vocabolario;
- `backend/apps/factoids/relazioni.py`: il modulo che li salva; `backend/apps/factoids/attributi.py`: raccolta, passi, schede;
- `backend/rfm/ruoli.py`, `backend/rfm/config/ruoli.json`: le regole dei ruoli; `backend/apps/factoids/atti.py`: gli atti con i partecipanti;
- `backend/config/coda.py`: la decisione;
- `backend/tests/unit/test_titoli.py`, `backend/tests/integration/test_titoli.py`, `backend/tests/unit/test_ruoli.py`, `backend/tests/integration/test_atti.py`.
