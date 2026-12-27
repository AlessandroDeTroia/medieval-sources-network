# Nomi e date non marcati

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Il modulo **«Nomi e date non marcati»** (`non-marcati`, REQ-ARR-10 e REQ-ARR-32) rilegge i passi di una fonte e
cerca tre cose che l'edizione ha lasciato senza marcatura: i nomi di schede che esistono già, i nomi mai visti in
nessuna fonte e le date scritte nel testo. Non cambia nulla da solo. I nomi noti diventano menzioni **inferite**, non
verificate e fuori dalle reti finché nessuno le include (REQ-RET-03, REQ-ARR-03). I nomi mai visti e le date restano
proposte finché un amministratore non le decide.

Si avvia da Amministrazione → Moduli, scegliendo la fonte; si tara in Moduli → opzioni.

Le decisioni già prese, le unioni e le divisioni valgono per tutti i moduli: [decisioni-e-moduli.md](decisioni-e-moduli.md).

## Nomi noti

**Il metodo.** È un riconoscimento a dizionario (*gazetteer*): si cerca nel testo ogni forma con cui una scheda è
già nota, cioè l'etichetta, le forme registrate nella scheda e le superfici delle menzioni marcate nelle fonti
attive. È il metodo più semplice tra quelli rassegnati da Nadeau e Sekine
([2007](https://doi.org/10.1075/li.30.1.03nad) (non letto per intero)): non scopre nomi nuovi, ritrova quelli noti.
Per un corpus già in parte marcato è il punto di partenza più prudente.

**Ciò che si scarta, e perché.** Un dizionario ingenuo segnerebbe ogni «Iohannes» come la prima scheda con quel
nome. Il modulo scarta quindi:

| Forma | Esempio | Motivo |
|---|---|---|
| nome di battesimo senza altro | «Iohannes», «Petrus» | da solo non identifica nessuno |
| una sola parola comune, o una persona che comincia con una | «Curia», «Ecclesia» | liste `non_persone` e `particelle` di `rfm/config/nomi.json`; per i gruppi è normale («Milites Lucerie») |
| meno di 4 lettere in tutto | «Ugo» | troppe coincidenze casuali |
| forma che comincia con la minuscola | «dominus Robertus» | non è registrata come nome proprio |
| forma di più di 6 parole | | di solito una frase, non un nome |
| forma di più schede | lo stesso nome pieno in due schede | ambigua: non si sceglie a caso; la guarda il modulo delle menzioni tra schede omonime (`disambiguazione.md`) |

**Nel testo.** La forma deve essere uguale, a meno delle grafie equivalenti (doppie, *th* e *t*, *h*): «Lucerie» non
trova «Luceria», e le forme declinate entrano man mano che le fonti le marcano. Vince la forma più lunga che comincia con una maiuscola, e non si sovrappone a menzioni già marcate
né ad altre trovate. Certezza *media* se la forma ha più parole, *bassa* se ne ha una sola.

**Rilanci.** Ogni esecuzione cancella le menzioni inferite non ancora riviste della stessa versione e le ricrea.
Quelle convalidate, corrette o rifiutate restano come sono. Gli spazi delle convalidate e delle corrette non si
toccano. Su quello di una menzione rifiutata **torna una proposta solo se cambia il bersaglio**: un'altra scheda sì,
la stessa (o una ricondotta a essa) mai. Il rifiuto resta registrato accanto alla proposta nuova.

## Nomi mai visti

**Il metodo.** Qui non c'è un elenco da cercare. Il modulo impara dalle edizioni già marcate del portale *come si
presenta* un nome: la maiuscola, le desinenze, le parole accanto («Signum manus …», «apud …», «filius …»), i titoli, se
nei testi la stessa parola compare anche con la minuscola. Decide poi parola per parola se si apre un nome di persona,
di luogo o di gruppo, e fin dove arriva. È un percettrone a pesi medi
([Collins 2002](https://doi.org/10.3115/1118693.1118694) (non letto per intero)).

I modelli neurali fanno meglio. Sui cartulari mai visti Torres Aguilar
([2022](https://aclanthology.org/2022.lt4hala-1.17/) (non letto per intero)) arriva a circa il 97% per le persone e
il 95% per i luoghi. Chiedono però librerie e memoria che un server da 4 GB non ha. Questo metodo usa la sola libreria
standard e impara da ogni nuova edizione marcata che si importa.

**Da chi impara.** Dalle altre edizioni in uso, solo se marcano almeno 20 persone e 20 luoghi e almeno un quarto delle
parole con la maiuscola a metà frase. Da un'edizione che marca i soli luoghi imparerebbe che le persone non sono nomi.
Le menzioni aggiunte dai moduli e non ancora riviste non insegnano. Oltre 5 milioni di caratteri le edizioni grandi
danno un campione dei loro passi, così tempo e memoria non crescono con il portale (REQ-NF-19).

**La prova prima di proporre.** A ogni avvio il modulo divide le edizioni marcate in due metà, impara da una e cerca
nell'altra, contando solo i nomi che nella prima non compaiono. Ne ricava, per ogni tipo, il punteggio da cui in su
almeno la quota richiesta (0,7) è giusta. Un tipo che non ci arriva non si propone. Precisione e richiamo della prova
restano nell'esito del modulo.

**Che cosa ne esce.** Proposte in Amministrazione → Proposte, con il tipo «Citazioni», e non menzioni inferite. Una
menzione vuole una scheda, e una scheda per ogni nome trovato da un programma riempirebbe Schede, doppioni e pagine
pubbliche di voci che nessuno ha guardato. Accettata la proposta nascono insieme la scheda e la menzione convalidata.

- Una proposta **per nome**, non per passo, con la certezza e il numero dei passi in cui compare. Dopo averla
  accettata, un nuovo avvio del modulo ritrova il nome negli altri passi, come nome noto.
- Se il nome, tolta la desinenza, è quello di una sola scheda («Fredericus Malecta», Federico Maletta), si propone per
  quella. Se le schede sono più d'una, se ne occupa il modulo delle menzioni tra schede omonime.
- Le cautele sono quelle dei nomi noti: niente nomi di battesimo da soli, parole comuni, forme cortissime.
- Un nome rifiutato non torna in quella fonte con lo stesso tipo. Le proposte in attesa si rifanno a ogni avvio.

### Misure su edizioni vere (23 dicembre 2026)

Diciotto edizioni scaricate dai portali: dieci di Textor e otto di Mezzogiorno medievale. Ogni edizione della tabella è
stata tolta, il modulo ha imparato dalle altre e ha cercato in quella. Contano solo i nomi pieni di persona che le altre
non hanno. «Giusti» vuol dire stesso inizio, stessa fine e stesso tipo della marcatura.

| Edizione | Trovati | Giusti | Ritrovati tra quelli marcati |
|---|---:|---:|---:|
| Registri angioini IV | 1.268 | 92% | 86% |
| Codice diplomatico Verginiano VI | 532 | 90% | 93% |
| Codice diplomatico Barese VIII (Barletta) | 1.162 | 88% | 89% |
| Pseudo Iamsilla | 158 | 86% | 60% |
| Codice diplomatico Pugliese XXI (Troia) | 721 | 85% | 90% |
| Andrea Ungaro | 27 | 74% | 48% |
| *Studium* di Napoli in età angioina | 100 | 63% | 43% |
| *Historia Sicula* dell'Anonimo Vaticano | 23 | 39% | 75% |
| Ottone di Frisinga | 183 | 0% | — |

- **La misura è severa.** Molti «sbagliati» sono nomi veri che l'edizione non marca, o marca in un altro modo. Il caso
  estremo è Ottone di Frisinga: l'edizione marca «Alberto» e «Maguntino» come due cose, il modulo trova «Alberto
  Maguntino».
- **Luoghi e gruppi** si riconoscono molto meno. I luoghi raggiungono la quota richiesta solo con i punteggi alti: nei
  Registri angioini IV 80 trovati, 75% giusti, 41% ritrovati; altrove pochi, e in quattro edizioni nessuno. I gruppi
  hanno troppo pochi esempi per fidarsi.
- **Su un'edizione senza marcature**, Ottone Morena e continuatori (openMGH), il modulo ha fatto 114 proposte. Lette
  una per una, circa 105 sono giuste: tra le sbagliate «Mediolanenses Laudensibus», «Victoris Rolandus», «Sicherium»
  come luogo.
- **Su un'edizione già marcata**, i Registri angioini III, ha trovato 52 nomi sfuggiti alla marcatura; circa 49 sono
  giusti.

I due giudizi letti a mano sono preliminari, di Claude, e vanno rifatti con uno storico.

Tempo e memoria su questa base (circa 4 milioni di caratteri): 30-40 secondi, 210 MB in tutto. Sul server saranno di
più.

**Limiti.**

- Due nomi accostati senza virgola si possono fondere («Manfredi Caroli»), e un nome lungo può perdere un pezzo.
- La scheda nuova prende il nome com'è nel passo, anche declinato: va poi corretto nella scheda.
- Grafie diverse dello stesso nome danno proposte diverse («Conradus de Ballanuce», «Conradus de Bellanuce»): dopo
  averle accettate si uniscono con il confronto delle schede.
- Le carte più antiche, dove quasi tutti hanno solo il nome di battesimo, danno pochissimo: nel *Codex diplomaticus
  Cavensis* I una proposta sola.
- Se il tipo proposto è sbagliato, la proposta si rifiuta e si marca il nome dal Lettore.

## Date

**Il metodo.** Si cercano clausole di datazione con un'introduzione esplicita («anno Domini», «anno
incarnationis», «anni», «nel», «dell'anno»), seguita dall'anno in cifre arabe, in numeri romani (da M in su) o
in parole latine («millesimo ducentesimo sexagesimo sexto»). Dalla stessa clausola, fino al punto e virgola o al
punto che chiude la frase, si prendono il mese («mense iulii») e il giorno, in numeri romani o in parole
(«quinto die mensis madii»), anche quando il giorno precede l'anno. Si leggono anche le date italiane («12 marzo
1266»). Il giorno progressivo e le forme dei mesi seguono Cappelli (1930), pp. 11-14.

**L'indizione come controllo.** Se la clausola cita l'indizione, il modulo la confronta con quella attesa per la
data trovata, nello stile scelto nelle opzioni (bizantina dal 1° settembre, bedana dal 24 settembre, romana dal
1° gennaio: Cappelli 1930, pp. 6-8). Se concorda, la certezza è **alta**. Se discorda, la data si propone lo
stesso ma con certezza **bassa**, e si mostrano l'indizione citata e quella attesa: può essere un errore del
testo, dell'edizione o del modulo, e lo decide chi legge.

**Lo stile dell'anno.** L'anno scritto in lettere o in numeri romani si riconduce allo stile moderno (Natività,
Incarnazione, bizantino…) secondo il luogo o la cancelleria. Se lo stile resta incerto la data è un intervallo.
Regole, studi e limiti: `stili-anno.md` (REQ-ARR-15).

**Ciò che il modulo non fa.**

- Non converte lo stile dell'anno dove nessuno studio lo attesta: l'anno resta com'è scritto, e si dice.
- Non legge le datazioni per anni di regno o di pontificato.
- Non risolve le date relative («il giorno dopo», «nello stesso anno»).
- Scarta gli anni fuori dall'intervallo delle opzioni (500–1600 di base) e i giorni impossibili (31 febbraio).

**Decidere.** In Amministrazione → Proposte, con il tipo «Date» (`proposte-coda.md`), un amministratore vede ogni data nel
suo passo, con la data evidenziata, l'intervallo letto, la certezza e l'esito dell'indizione. Per accettare o
rifiutare serve una motivazione. Prima di accettare si possono correggere il tratto, la data o l'intervallo (REQ-UI-41). Accettare una data la assegna al passo, e le reti si ricalcolano.

**Più date nello stesso passo.** Un passo ha una data propria sola: la prima che si accetta, o la prima nel testo se si
accettano insieme. Le altre si accettano lo stesso: restano registrate come lette bene (`del_passo` falso), non cambiano la
data del passo, e la casella lo dice prima di decidere. Rifiutare serve solo per ciò che il modulo ha letto male.

**Rilanci.** Cancellano solo le proposte ancora da decidere: una data accettata o corretta non torna. La casella mostra le
date delle sole versioni in uso. Su un tratto con una data rifiutata si propone di nuovo solo una data diversa (un'altra lettura, per
esempio con un modulo aggiornato); la stessa data non torna. Il vincolo del database è uno per tratto e per data.

API: `GET /api/date-nel-testo/?stato=proposta&fonte=…&versione=…` e
`POST /api/date-nel-testo/{id}/decidi/` con `{"esito": "accettata" | "rifiutata", "motivazione": "…"}`, solo per
gli amministratori.

## Opzioni

| Opzione | Predefinito | Effetto |
|---|---|---|
| Cerca i nomi | sì | menzioni inferite dalle schede esistenti |
| Cerca anche nomi mai visti | sì | proposte di nomi che nessuna fonte ha marcato |
| Quota minima di nomi mai visti giusti | 0,7 | più alta: meno proposte, più sicure |
| Cerca le date | sì | date proposte dai passi |
| Anno minimo / massimo | 500 / 1600 | anni fuori dall'intervallo ignorati |
| Stile dell'indizione | bizantina | stile usato per il controllo |
| Stile dell'anno | dal luogo e dalla cancelleria | oppure nessuna conversione, o uno stile solo per tutto (`stili-anno.md`) |

## Misure su nomi noti e date (18 dicembre 2026)

Sulla base sintetica di prova (43.000 schede, 497.000 menzioni, 100.000 passi), il modulo impiega 12,4 s. Il
dizionario contiene 41.791 forme; ne scarta 34.840 perché nomi di battesimo nudi, 1.929 perché troppo corte e 369
perché ambigue. Il testo sintetico non contiene nomi fuori dalle marcature né clausole di datazione, quindi 0
menzioni e 0 date sono il risultato atteso: la misura riguarda i tempi, non la qualità. La qualità si misura sui
casi delle prove (`tests/unit/test_date_nel_testo.py`, `tests/unit/test_non_marcate.py`,
`tests/integration/test_non_marcati.py`). Per i nomi noti e le date non abbiamo ancora una misura di precisione e
richiamo su un'edizione reale; per i nomi mai visti è qui sopra.

## Codice

- `rfm/non_marcate.py`: il dizionario e la ricerca, senza Django.
- `rfm/nomi_nuovi.py`: apprendimento, prova e ricerca dei nomi mai visti, senza Django.
- `apps/sources/nomi_nuovi.py`: edizioni da cui imparare e proposte.
- `rfm/date_nel_testo.py`: lettura delle clausole di datazione, senza Django.
- `rfm/stili_anno.py` e `rfm/config/stili_anno.json`: conversione degli stili dell'anno e usi attestati.
- `apps/sources/non_marcate.py`: il lavoro sul database, le decisioni sulle date.
- `frontend/src/components/ProposteCoda.vue` e `VoceProposta.vue`: la decisione delle date, nella casella delle proposte.

## Riferimenti

- Cappelli, A. (1930). *Cronologia, cronografia e calendario perpetuo*. 2ª ed., Milano, Hoepli.
- Collins, M. (2002). Discriminative training methods for hidden Markov models: theory and experiments with perceptron
  algorithms. *Proceedings of EMNLP 2002*, 1-8.
  [doi:10.3115/1118693.1118694](https://doi.org/10.3115/1118693.1118694).
- Nadeau, D. e Sekine, S. (2007). A survey of named entity recognition and classification. *Lingvisticae
  Investigationes* 30(1), 3-26. [doi:10.1075/li.30.1.03nad](https://doi.org/10.1075/li.30.1.03nad).
- Torres Aguilar, S. (2022). Multilingual named entity recognition for medieval charters using stacked embeddings and
  BERT-based models. *Proceedings of LT4HALA 2022*, 119-128.
  [2022.lt4hala-1.17](https://aclanthology.org/2022.lt4hala-1.17/).
