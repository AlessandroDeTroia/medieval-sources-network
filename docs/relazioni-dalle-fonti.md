# Relazioni dalle fonti: il modulo delle formule

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-ARR-12, 14, 17, 18, 23, 24 e REQ-VAL-21. Prima versione del modulo delle relazioni previsto in
`docs/livelli-semantici.md` (passo 2) e dei legami persona–luogo di `docs/persone-e-luoghi.md`.

## Da dove si parte

Nelle fonti importate le relazioni marcate sono zero (ricontrollato il 25 dicembre 2026 su 128 edizioni di Textor, su quattro
edizioni di Mezzogiorno medievale e sul suo indice delle persone). Mezzogiorno medievale marca persone e luoghi ma nessun ruolo né
relazione; Textor marca persone e luoghi nelle cronache. Le reti del portale sono quindi solo di co-presenza. Le
fonti però dichiarano spesso il legame con formule fisse: «Guerrerius de Montefusculo, filius Thomasii», «Gentilis de
Grandinato, Iustitiarius Calabrie», «Ligorio Caraczulo, de Neapoli», «Scriptum est Philippo de Amalphia», e la
datazione topica «Datum Capue».

## Che cosa dice la letteratura

**Il modello.** Un fattoide è il punto di una fonte in cui si dice qualcosa di una o più persone: registra che cosa dice
la fonte, non che cosa conclude lo storico, e fonti in contrasto restano una accanto all'altra
([Pasin, Bradley 2015](https://doi.org/10.1093/llc/fqt037); [Bradley, Short 2005](https://doi.org/10.1093/llc/fqi022)).
Le persone partecipano agli eventi con un ruolo, come concedente, beneficiario o testimone di un atto. Gli stessi
autori lamentano che il legame tra fonte e interpretazione non dica il grado di certezza: il portale lo dichiara per
ogni asserzione.

**Menzione non è presenza.** Il laboratorio di valutazione HIPE-2026 sull'estrazione di relazioni persona–luogo da
testi storici distingue l'evidenza esplicita, quella probabile e l'assenza di evidenza; la semplice co-occorrenza di
una persona e di un luogo non basta a dire che la persona vi sia stata, e un legame istituzionale (comandare una base,
reggere un ufficio) non è di per sé presenza fisica ([Opitz et al. 2026](https://doi.org/10.1007/978-3-032-21321-1_46)).
Per questo l'ufficio in un luogo, la signoria e l'origine sono tipi distinti dalla presenza, e il luogo di emissione è
il luogo dell'atto, non necessariamente del re.

**Il latino medievale.** Un modello di riconoscimento addestrato su circa 5.300 carte borgognone ottiene buoni
risultati su persone e luoghi, ma le parole di relazione (filius, uxor) e le parole spia (dominus, apud, villa) sono tra
le cause d'errore, e gli autori ribadiscono che l'uscita automatica richiede interpretazione storica e filologica
([Chastang, Torres Aguilar, Tannier 2021](https://digitalhumanities.org/dhq/vol/15/4/000574/000574.html)). Su regesti
papali in latino abbreviato, un estrattore generico a schema riconosce abbastanza bene il tipo di atto ma fallisce nel
creare le relazioni; gli autori consigliano di sfruttare le parti fisse della formula e di affiancare sempre la
convalida esperta ([Moraes Costa, Kröger, Popp 2026](https://ceur-ws.org/Vol-4212/short2.pdf)).

Ne seguono le scelte del modulo:

- **regole sulle formule, non un modello generico**: il modulo usa le menzioni già marcate dalla fonte e le parti fisse
  delle formule;
- **precisione prima di copertura**: un'asserzione nasce solo se tra due menzioni c'è soltanto la formula;
- **tutto resta inferenza** (REQ-ARR-03), con regola, certezza, versione del modulo e passo;
- **valutazione sui dati veri prima dell'uso** (REQ-ARR-24).

## Le relazioni già marcate dalla fonte

Se un'edizione marca una relazione, il connettore la importa con la fonte (`backend/rfm/relazioni_fonte.py`). È
un'asserzione della fonte, non un'inferenza: entra subito nelle analisi e in revisione risulta «dalla fonte».

- **Che cosa si legge.** In TEI, `relation` con `@active` e `@passive` o con `@mutual`, e `affiliation` di una persona con il
  rimando a un gruppo. Vale per Textor e per Mezzogiorno medievale, compreso `persone.xml`. I file openMGH non marcano
  nomi, quindi non possono marcare relazioni tra loro.
- **Il tipo.** I nomi della fonte si riconducono al vocabolario comune: i codici del portale, le parole latine della parentela,
  i nomi inglesi e italiani più usati («parent», «sibling», «figlio di») e i termini dell'ontologia SNAP
  (`snap:FatherOf`). L'elenco è nella sezione «fonte» di `relazioni.json`, dove si aggiungono i nomi nuovi.
- **Il passo.** Nel portale un'asserzione ha sempre un passo: quello che la fonte indica (`@source`, `@corresp`), altrimenti il
  primo che cita le due schede, altrimenti il primo che ne cita una. Negli ultimi due casi il passo dice dove le schede
  compaiono, non necessariamente dove si legge la relazione.
- **Ciò che non si importa è segnalato** ai curatori: nome che il vocabolario non ha, rimando a una scheda che non c'è,
  relazione incompleta, schede che nessun passo cita.
- **Riletture e versioni nuove.** Il connettore le riscrive a ogni lettura; le decisioni prese su di loro restano e non le
  raddoppiano. Se la fonte marca una relazione, il modulo delle formule non la ripete nello stesso passo.

Finché nessuna edizione marca relazioni, questa parte non porta dati: è provata su file di prova, non su un'edizione vera.

## Che cosa fa la versione 0.4

| Regola | Esempio | Produce | Certezza |
|---|---|---|---|
| parentela | «Fulco nepos predicti Petri»; «Conradus, imperatoris Friderici filius» | figlio di, coniuge, vedova, fratello, nipote, erede di | alta |
| fedeltà | «Rinaldo, vassallo mag. Gaufridi»; «Giroldus miles Petri» | fedele o vassallo di; cavaliere di | media |
| emittente | «Petrus de Vinea, dilectus fidelis noster» in un atto che comincia «Fridericus, Dei gratia…» | fedele di chi emette l'atto | media |
| gruppi | «Alaricus, rex Gothorum»; «rex Anglorum Henricus»; «frater Iohannes de ordine Predicatorum» | re, duca o capo di un gruppo; appartiene a un gruppo | media |
| uffici e signorie | «Bonifacius de Galiberto, mil., fam., Iustitiarius Terre Laboris»; «Thomas comes Acerre» | ufficio in un luogo (giustiziere, secreto, castellano, baiulo, vicario, capitano, portolano, conestabile…); signore, conte, marchese di | media |
| origine | «Robertus de Antiniano, de Capua» | detto «de» un luogo | media |
| destinatario | «Scriptum est mag. Palmerio de Riso» | partecipazione all'atto con ruolo «destinatario» | media |
| atto | datazione topica letta dal connettore | evento «atto» legato al documento, con il luogo di emissione | alta |

Accorgimenti nati dalla valutazione:

- senza virgola tra persona e ufficio si chiede l'accordo di caso: «Robino castellano» sì, «Conradini vicarium» no,
  perché è il vicario di Corradino;
- «dominus» dà signoria solo con «castri», «casalis», «terre»; «comes» deve essere la parola intera, così «Comestabulo»
  è un conestabile e non un conte;
- «de» senza virgola dopo un nome non dà origine: nelle cronache indica spesso provenienza o movimento («princeps de
  Acerris»);
- «heredes» dopo una virgola apre di solito un'altra voce di un elenco e non dà parentela;
- tra la formula d'indirizzo e il destinatario sono ammessi solo titoli («mag.», «nob. viro»);
- il nome del gruppo deve essere al genitivo, e la parola che regge la relazione deve concordare con la persona:
  «Henricus rex Anglos vicit» non fa di Enrico il re degli Angli;
- «Thomasio, filio Osmundi, justitiario» non dà l'ufficio a Osmundo: dopo una parentela la virgola può tornare al primo nome.

**«Miles» e «fidelis».** Il titolo «miles» da solo non dice di chi: è un attributo della persona (REQ-MOD-03), non una
relazione, e la regola continua a saltarlo. Dà una relazione solo se il testo dice di chi. «Fidelis noster» invece lo dice: è fedele
di chi parla. La regola lega la persona all'emittente se l'intitolazione lo nomina nei primi tre passi e se nell'unità non ce n'è
un'altra; altrimenti tace. È anche una formula di cortesia della cancelleria: dice come l'atto chiama quella persona, non prova un
giuramento.

Il vocabolario dei tipi (`backend/rfm/config/relazioni.json`) è comune a tutte le fonti (REQ-ARR-18). Per ogni tipo
dice i livelli semantici (parentela, politico, feudale, economico, luoghi…), la lettura dal lato dell'oggetto
(«genitore di»), se è simmetrico e se l'oggetto è una persona o un luogo.

Il modulo si applica con `python manage.py applica_relazioni <versione>`. È rieseguibile (REQ-ARR-05):

- ciò che aveva prodotto e ritrova resta la stessa relazione, con il suo numero; ciò che non ritrova più e nessuno ha
  rivisto si toglie, in qualunque sua versione;
- conserva ciò che uno studioso ha convalidato, corretto o rifiutato, e non lo ricrea. Di una relazione corretta ricorda
  il tipo di partenza, e non la ripropone con quello;
- la decisione vale anche se una delle due schede è stata poi unita a un'altra. Se invece la citazione passa a una persona
  o a un luogo diverso, la relazione è un'altra e si decide di nuovo;
- `rielabora_versione` lo riapplica da sé. Relazioni riviste e relazioni aggiunte dal Lettore restano con nota, autore e
  data della decisione, e passano anche alle versioni nuove della fonte (`docs/versioni-e-schema.md`, «Le decisioni
  seguono il testo»).

Usa solo le menzioni che vengono dalla fonte, non quelle aggiunte da altri moduli del portale. Un nome trovato dal
modulo «non-marcati» conta solo dopo che qualcuno l'ha convalidato.

## Valutazione sui dati veri (REQ-ARR-24)

Prova del 7 dicembre 2026 su una copia temporanea della base dimostrativa, poi cancellata. Le fonti sono Registri
angioini IV, Pseudo-Iamsilla e Saba Malaspina. Ogni asserzione prodotta, non un campione, è stata confrontata con il
passo: la valutazione l'ha fatta Claude sul testo latino e va ripetuta da uno storico.

A parte si contano i casi in cui la relazione è giusta ma la fonte ha marcato solo una parte del nome: per esempio
«Speroni de Rey» marcato «Rey», o «castri Intro duci» marcato «Intro». La relazione vale per la persona o il luogo che
la fonte ha indicato, ma l'etichetta della scheda è incompleta. Questi casi vanno alla revisione delle schede, non
alla regola.

| Regola | Asserzioni | Corrette | Precisione | Di cui con menzione marcata in parte | Errori |
|---|---|---|---|---|---|
| parentela | 12 | 12 | 100% | 1 («Donne Palie de Grifo» marcata «Grifo») | — |
| uffici e signorie | 55 | 54 | 98% | 3 («Rey», «Ruffi de Calabria», «Intro») | «filie quond. Raymundi de Artus mil., dominus castri de Cellis»: il signore è con ogni probabilità il marito nominato prima |
| origine | 16 | 16 | 100% | 2 («Petri de Angelo» marcato «Angelo», «Constantino Pacca» marcato «Pacca») | — |
| destinatario | 6 | 6 | 100% | — | — |
| atto con luogo di emissione | 184 | — | — | — | il luogo viene dalla datazione già letta dal connettore |

La prima versione (0.1) aveva errori che la 0.2 corregge:

- destinatario: 13 asserzioni, 6 corrette;
- «Conradini vicarium» letto come Corradino vicario;
- «Comestabulo» letto come conte;
- due «heredes» negli elenchi letti come parentela.

Le regole coprono solo le formule più regolari: per esempio solo 6 destinatari su circa
80 «Scriptum est», perché spesso il destinatario è un ufficio senza nome («Camerario Urbis»).

### Versione 0.4: precisione

Prova del 25 dicembre 2026. Le regole sono state scritte su 53 edizioni di Textor e su quattro di Mezzogiorno medievale, ritoccate
su altre 40 e infine provate su 35 mai viste, tra cui gli altri volumi della *Historia diplomatica* di Huillard-Bréholles, Ottone di
Frisinga e Romualdo Salernitano: la tabella riguarda queste ultime, dove quasi tutti i casi vengono da Huillard-Bréholles. Ha letto i passi Claude: la valutazione va ripetuta da uno storico.

| Regola | Prodotte | Lette | Sbagliate alla prima prova |
|---|---|---|---|
| parentela | 161 | 161 | 2: «Henrico Salaxesio, Constantini filii» e un caso simile, voci di un elenco |
| gruppi | 52 | 52 | — |
| uffici e signorie | 139 | 78 | 3: «Thomasio, filio Osmundi, justitiario», attribuito a Osmundo |
| emittente («fidelis noster») | 92 | 92 | 2: «fidelis noster, Ricardus», voci di un elenco; «scultetus Aquensis», marcata solo la città |

- Gli errori della tabella sono stati corretti dopo la lettura: oggi la versione 0.4 non li produce più. Le cifre dicono quanto
  sbagliava sulle edizioni che non aveva visto, cioè tra lo 0 e il 4%.
- La regola dell'emittente è stata scritta guardando anche altri passi della *Historia diplomatica*: i suoi 92 casi vengono
  tutti da lì, e su altre cancellerie non è provata.
- In una decina di casi di parentela la fonte ha marcato come un nome solo due persone vicine («Johannes de Idronto Alexandro filio
  Henrici»): la relazione vale per la scheda indicata dalla fonte, che va corretta a parte.
- «X miles Y», «X fidelis Y» e «X vassallus Y», con il nome del signore, non compaiono mai tra due nomi marcati nelle edizioni
  provate: la precisione di questa regola **non è misurata**.

### Copertura

La copertura dice quante delle relazioni che un lettore trova nel testo sono trovate anche dalle regole. Sono stati estratti a sorte
dei passi con almeno due schede marcate, una delle quali di persona, e lunghi al più 900 caratteri; ognuno è stato letto segnando
tutte le relazioni del vocabolario tra due menzioni marcate.

| Campione | Passi | Relazioni lette | Trovate dalla 0.2 | Trovate dalla 0.4 | In più, sbagliate |
|---|---|---|---|---|---|
| di sviluppo: 7 edizioni su cui si sono scritte le regole | 210 | 55 | 11 (20%) | 25 (45%) | 0 |
| **di controllo: 7 edizioni su cui le regole non sono state scritte** | 168 | 37 | 3 (8%) | **5 (14%)** | 0 |

- Il numero da tenere è quello **di controllo**. Il campione di sviluppo è stato letto prima di finire le regole, e alcune parole sono
  entrate guardando ciò che mancava: la sua copertura è ottimistica.
- Trentasette relazioni sono poche: la copertura vera può stare all'incirca tra il 6 e il 28% (intervallo di Wilson al 95%).
- La parte trovata cambia molto con la fonte: nel campione di sviluppo da 0 su 5 nello Pseudo-Iamsilla a 6 su 8 in Matteo Paris.
- **Che cosa sfugge di più:** gli uffici di Chiesa («Eberardus venerabilis Salzburgensis archiepiscopus»), che il vocabolario ammette
  ma nessuna regola legge; i duchi e i principi di un luogo («Heinrico duce Saxoniae»); la parentela detta da lontano o con «eius»; i
  fratelli in elenco («Stephano et Berardo, fratribus»); «de» senza virgola.
- Una rete di relazioni dalle formule è quindi **un minimo**: che due persone non vi siano legate non vuol dire che la fonte non lo dica.
- Il campione conta le regole che leggono un passo per volta; «fidelis noster», che ha bisogno di tutto l'atto, resta fuori.
- Possesso e presenza nei luoghi non erano ancora nel vocabolario quando il campione è stato letto: restano fuori dal conto.
- I passi sono stati segnati da Claude, non da uno storico. Il campione (`scripts/dati/campione-relazioni.json`: posto, impronta del testo e
  relazioni, senza il testo delle edizioni) si può correggere, e `scripts/copertura_relazioni.py` rifà il conto.

## Possesso e presenza nei luoghi (REQ-ARR-23, dalla versione 0.4)

Le regole stanno in `backend/rfm/persone_luoghi.py`, le parole ammesse in `backend/rfm/config/persone_luoghi.json`. Come per le
altre, tra persona e luogo ci possono essere solo le parole della formula: una in più fa tacere la regola.

| Tipo | Valore | Esempio | Certezza |
|---|---|---|---|
| `possesso-di` | concessione | «Oddoni de Tremblay mil. et fam. donatur castrum Atini» | alta |
| `possesso-di` | tenuta | «Leonardus Lamberti possidet quedam bona in Sicilia» | alta |
| `possesso-di` | tenuta (passata) | «castrum Moliterni, quod actenus tenuit Riccardus de Monte Nigro» | media |
| `presenza-in` | data dell'atto | «Dat. Neapoli per manus Bartholomei de Capua» | media |
| `presenza-in` | soggiorno, arrivo, assedio, battaglia, morte | «princeps apud Venusium morans», «Rogerius rex obsedit Barum» | alta |

**Che cosa vuol dire.**

- **Possesso** è ciò che la fonte chiama tenere, possedere o ricevere, non una proprietà in senso moderno: il feudo è una
  tenuta istituzionale e condizionata ([Fernández-Aceves 2017](https://etheses.whiterose.ac.uk/id/eprint/19719/), pp. 14, 17-18). Con «bona in» il
  possesso riguarda beni che stanno nel luogo, non il luogo.
- Nella **concessione** la persona è chi riceve, mai chi concede. Il registro prova che la concessione fu scritta, non che ebbe
  effetto.
- La **tenuta passata** («quod fuit», «quod tenuit») vale prima dell'atto, non si sa da quando: il fattoide ha solo la data
  finale.
- Nella **data dell'atto** è presente chi dà l'atto (cancelliere, protonotaro, logoteta), non il re. È un'evidenza
  probabile, non esplicita, nel senso di [Opitz et al. 2026](https://doi.org/10.1007/978-3-032-21321-1_46): la formula dice chi risponde dell'atto e
  dove è datato. Per questo la certezza è media.

**Misura del 25 dicembre 2026.** Le regole sono state scritte su 16 edizioni documentarie di Mezzogiorno medievale (Registri
angioini I, IV, VII, XXVII e altre) e 9 cronache di Textor, poi provate su altre 15 edizioni documentarie (Registri
angioini II, VIII, XIII, XXVI, XLIV e altre) e su altre cronache di Textor non usate per scriverle. Ogni asserzione prodotta,
non un campione, è stata confrontata con il passo da Claude: la valutazione va ripetuta da uno storico.

| Regola | Edizioni usate per scrivere le regole | Altre edizioni | Errori |
|---|---|---|---|
| possesso | 95 su 95 | 45 su 45 | — |
| presenza, data dell'atto | 81 su 81 | 112 su 112 | — |
| presenza, soggiorno, arrivo, assedio, battaglia, morte | 24 su 24 | 12 su 12 | prima delle correzioni 2 su 6 |

- Le cifre sono quelle **dopo le correzioni**. Tra le altre edizioni la regola del soggiorno aveva sbagliato due volte: una porta («portam
  sancti Leonardi in Baroli existentem») e un etnico marcato come luogo («qui erat Apulus»). Le due correzioni, le battaglie e i
  titoli dopo il nome («Rogerius rex obsedit») sono stati aggiunti guardando anche quei passi: per le cronache la seconda
  colonna non è quindi una prova indipendente, e i casi sono pochi.
- La precisione dice se la relazione corrisponde al passo. Come per le altre regole, a volte la fonte marca solo una
  parte del nome («casale Trani in Valle Gratis», «Bartholomeum» per Bartolomeo di Capua): la relazione vale per la scheda indicata dalla
  fonte, che va corretta a parte.
- La **copertura** non è misurata, ed è bassa: le cronache danno pochi casi, perché il verbo è spesso lontano dal nome.

## Controlli (REQ-VAL-21)

Il controllo dell'intera base segnala le relazioni che si contraddicono: con se stessi, in cerchio, incompatibili tra loro o con
le date di vita, più padri per la stessa persona. Regole e prove in [coerenza-dati.md](coerenza-dati.md).

## Chi fa che cosa a chi (REQ-ARR-22, dalla versione 0.5)

Nelle fonti narrative lo stesso modulo legge le azioni tra persone e gruppi, con direzione e segno, e i livelli «influenza» e
«comunicazione»: [relazioni-dalle-cronache.md](relazioni-dalle-cronache.md).

## Titoli e ruoli

I titoli senza luogo né gruppo e i ruoli negli atti li produce lo stesso modulo: [titoli-e-ruoli.md](titoli-e-ruoli.md).

## Che cosa manca

- **Uffici di Chiesa** (vescovi, abati, canonici) e **duchi e principi di un luogo**: i due casi più frequenti tra quelli che sfuggono.
- **Relazioni fuori dal vocabolario** incontrate nei campioni: procuratore, nunzio, socio, cittadino di, re di un luogo, familiare, liberto.
- **Presenza**: il soggetto lontano dal verbo o sottinteso; i testimoni e le parti di un atto; i testi in volgare.
- **Possesso**: più persone insieme («possident»), confini delle terre, inventari e cedole.
- **Ruoli negli atti in terza persona** e parti di un elenco dopo la prima ([titoli-e-ruoli.md](titoli-e-ruoli.md)).
- **Inferenze su inversi e composizioni** (REQ-ARR-19): fratelli per genitore comune e affinità per matrimonio
  calcolate nell'analisi a più livelli, non salvate (`docs/relazioni-multilivello.md`).

## Riferimenti

Letti per intero: Pasin, Bradley 2015 (copia dell'autore); Opitz et al. 2026 (preprint arXiv 2602.17663);
Chastang, Torres Aguilar, Tannier 2021; Moraes Costa, Kröger, Popp 2026. Bradley, Short 2005 è citato per la
definizione del modello, già in uso nel portale. Fernández-Aceves 2017 è letto in parte, per il significato di feudo. I DOI sono verificati; DHQ e CEUR non assegnano DOI.

- Bradley J., Short H. (2005), Texts into databases: the evolving field of new-style prosopography, *Literary and
  Linguistic Computing* 20 (suppl.), 3–24, [doi:10.1093/llc/fqi022](https://doi.org/10.1093/llc/fqi022).
- Chastang P., Torres Aguilar S., Tannier X. (2021), A named entity recognition model for medieval Latin charters,
  *Digital Humanities Quarterly* 15(4), [digitalhumanities.org/dhq/vol/15/4/000574](https://digitalhumanities.org/dhq/vol/15/4/000574/000574.html).
- Fernández-Aceves H. (2017), *County and Nobility in Norman Italy (1130–1189)*, tesi di dottorato, University of Leeds,
  [etheses.whiterose.ac.uk/id/eprint/19719](https://etheses.whiterose.ac.uk/id/eprint/19719/).
- Moraes Costa L., Kröger B., Popp C. (2026), Schema-driven information extraction from medieval Latin Regesten: a
  four-way evaluation of GLiNER2 for ontology population, *SemDH 2026*, CEUR-WS 4212,
  [ceur-ws.org/Vol-4212/short2.pdf](https://ceur-ws.org/Vol-4212/short2.pdf).
- Opitz J., Raclé C., Boros E., Michail A., Romanello M., Ehrmann M., Clematide S. (2026), CLEF HIPE-2026: evaluating
  accurate and efficient person–place relation extraction from multilingual historical texts, *Advances in
  Information Retrieval (ECIR 2026)*, Lecture Notes in Computer Science, 354–363,
  [doi:10.1007/978-3-032-21321-1_46](https://doi.org/10.1007/978-3-032-21321-1_46).
- Pasin M., Bradley J. (2015), Factoid-based prosopography and computer ontologies: towards an integrated approach,
  *Digital Scholarship in the Humanities* 30(1), 86–97, [doi:10.1093/llc/fqt037](https://doi.org/10.1093/llc/fqt037).
