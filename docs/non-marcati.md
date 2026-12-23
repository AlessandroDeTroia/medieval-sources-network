# Nomi e date non marcati

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Il modulo **«Nomi e date non marcati»** (`non-marcati`, REQ-ARR-10 e REQ-ARR-32) rilegge i passi di una fonte e
cerca due cose che l'edizione ha lasciato senza marcatura: i nomi di schede che esistono già e le date scritte nel
testo. Non cambia nulla da solo. I nomi diventano menzioni **inferite**, non verificate e fuori dalle reti finché
nessuno le include (REQ-RET-03, REQ-ARR-03). Le date restano proposte finché un amministratore non le decide.

Si avvia da Amministrazione → Moduli, scegliendo la fonte; si tara in Moduli → opzioni.

## Nomi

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
rifiutare serve una motivazione. Prima di accettare si possono correggere il tratto, la data o l'intervallo (REQ-UI-41). Accettare una data la assegna al documento del passo, e le reti si ricalcolano.
Si rifiuta se il documento ha già un'altra data accettata. I rilanci cancellano solo le proposte ancora da
decidere. Su un tratto con una data rifiutata si propone di nuovo solo una data diversa (un'altra lettura, per
esempio con un modulo aggiornato); la stessa data non torna. Il vincolo del database è uno per tratto e per data.

API: `GET /api/date-nel-testo/?stato=proposta&fonte=…&versione=…` e
`POST /api/date-nel-testo/{id}/decidi/` con `{"esito": "accettata" | "rifiutata", "motivazione": "…"}`, solo per
gli amministratori.

## Opzioni

| Opzione | Predefinito | Effetto |
|---|---|---|
| Cerca i nomi | sì | menzioni inferite dalle schede esistenti |
| Cerca le date | sì | date proposte dai passi |
| Anno minimo / massimo | 500 / 1600 | anni fuori dall'intervallo ignorati |
| Stile dell'indizione | bizantina | stile usato per il controllo |
| Stile dell'anno | dal luogo e dalla cancelleria | oppure nessuna conversione, o uno stile solo per tutto (`stili-anno.md`) |

## Misure (18 dicembre 2026)

Sulla base sintetica di prova (43.000 schede, 497.000 menzioni, 100.000 passi), il modulo impiega 12,4 s. Il
dizionario contiene 41.791 forme; ne scarta 34.840 perché nomi di battesimo nudi, 1.929 perché troppo corte e 369
perché ambigue. Il testo sintetico non contiene nomi fuori dalle marcature né clausole di datazione, quindi 0
menzioni e 0 date sono il risultato atteso: la misura riguarda i tempi, non la qualità. La qualità si misura sui
casi delle prove (`tests/unit/test_date_nel_testo.py`, `tests/unit/test_non_marcate.py`,
`tests/integration/test_non_marcati.py`). Non abbiamo ancora una misura di precisione e richiamo su un'edizione
reale.

## Codice

- `rfm/non_marcate.py`: il dizionario e la ricerca, senza Django.
- `rfm/date_nel_testo.py`: lettura delle clausole di datazione, senza Django.
- `rfm/stili_anno.py` e `rfm/config/stili_anno.json`: conversione degli stili dell'anno e usi attestati.
- `apps/sources/non_marcate.py`: il lavoro sul database, le decisioni sulle date.
- `frontend/src/components/ProposteCoda.vue` e `VoceProposta.vue`: la decisione delle date, nella casella delle proposte.

## Riferimenti

- Cappelli, A. (1930). *Cronologia, cronografia e calendario perpetuo*. 2ª ed., Milano, Hoepli.
- Nadeau, D. e Sekine, S. (2007). A survey of named entity recognition and classification. *Lingvisticae
  Investigationes* 30(1), 3-26. [doi:10.1075/li.30.1.03nad](https://doi.org/10.1075/li.30.1.03nad).
