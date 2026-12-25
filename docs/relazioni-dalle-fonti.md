# Relazioni dalle fonti: il modulo delle formule

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-ARR-12, 14, 17, 18, 23, 24 e REQ-VAL-21. Prima versione del modulo delle relazioni previsto in
`docs/livelli-semantici.md` (passo 2) e dei legami persona–luogo di `docs/persone-e-luoghi.md`.

## Da dove si parte

Nelle fonti importate le relazioni marcate sono zero. Mezzogiorno medievale marca persone e luoghi ma nessun ruolo né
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

## Che cosa fa la versione 0.2

| Regola | Esempio | Produce | Certezza |
|---|---|---|---|
| parentela | «Fulco nepos predicti Petri» | figlio di, coniuge, vedova, fratello, nipote, erede di | alta |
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
- tra la formula d'indirizzo e il destinatario sono ammessi solo titoli («mag.», «nob. viro»).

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

La **copertura** non è misurata: per dirla serve un campione marcato a mano di tutte le relazioni presenti, da
preparare con uno storico. Le regole coprono solo le formule più regolari: per esempio solo 6 destinatari su circa
80 «Scriptum est», perché spesso il destinatario è un ufficio senza nome («Camerario Urbis»).

## Possesso e presenza nei luoghi (REQ-ARR-23, versione 0.3)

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

## Titoli e ruoli

I titoli senza luogo né gruppo e i ruoli negli atti li produce lo stesso modulo: [titoli-e-ruoli.md](titoli-e-ruoli.md).

## Che cosa manca

- **Presenza**: il soggetto lontano dal verbo o sottinteso; i testimoni e le parti di un atto; i testi in volgare.
- **Possesso**: più persone insieme («possident»), confini delle terre, inventari e cedole.
- **Altri ruoli nell'atto**: autore, esecutore, testimone.
- **Relazioni delle cronache «chi fa che cosa a chi»** (REQ-ARR-22).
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
