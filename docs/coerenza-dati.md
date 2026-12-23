# Dati estratti che si contraddicono: relazioni, tempo e spazio

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*
REQ-VAL-21 e, per le contraddizioni tra relazioni, REQ-ARR-19. 24 dicembre 2026.

Fanno parte dei controlli dell'intera base. Non correggono nulla: ogni caso è un'anomalia in Revisione, con le schede
collegate e i passi da aprire. Le regole sono in `backend/rfm/coerenza.py`, la lettura dei dati in
`backend/apps/quality/coerenza.py`, gravità e decisione predefinita in `backend/rfm/config/policy.json`.

## Le regole

| Regola | Che cosa segnala | Gravità |
|---|---|---|
| `relazione_con_se_stessa` | una relazione di una scheda con se stessa, dopo le riconduzioni | media |
| `parentela_circolare` | due persone, ciascuna figlia dell'altra | alta |
| `genealogia_in_cerchio` | tre o più persone, ognuna figlia della successiva | alta |
| `relazioni_incompatibili` | tra le stesse due persone, relazioni che si escludono: figlio e coniuge, figlio e fratello, fratello e nipote… | media |
| `relazione_tra_tipi_sbagliati` | una relazione con una scheda di un tipo che il vocabolario non ammette, per esempio «figlio di» un luogo | media |
| `genitori_in_eccesso` | più genitori per la stessa persona | bassa con due, media da tre |
| `eta_incompatibili` | le date di vita di figlio e genitore, o di due coniugi, escludono la relazione | media |
| `date_di_vita_impossibili` | nascita dopo la morte, o più di 100 anni di vita, negli archivi esterni | media |
| `luogo_fuori_posto` | coordinate a più di 200 km da dove il nome o i passi mettono il luogo | media |

Le regole sulle date dei documenti (intervallo invertito, anno implausibile, arco dell'edizione, indizione, anno di
regno) stanno nei controlli di ogni edizione, quelle sulle menzioni fuori dalla vita nei controlli con gli archivi esterni.

**Quali relazioni contano.** Quelle dei passi delle versioni in uso, tranne le rifiutate, e le parentele di Wikidata o del
Norman Sicily Project solo se un amministratore le ha accettate. Ogni scheda si legge nella sua forma principale.

**Date a favore del dato.** Un intervallo largo o aperto («morto dopo il 1267») si legge nel modo che salva la relazione:
se un solo anno possibile la salva, non si segnala. Tra archivi discordi valgono le date del primo nell'ordine scelto
([gerarchia-archivi.md](gerarchia-archivi.md)). Tra genitore e figlio si chiedono almeno 12 anni; un figlio può nascere
fino all'anno dopo la morte del genitore. Sono convenzioni del portale, larghe apposta, non stime demografiche.

**Genitori.** «Filius» introduce quasi sempre il padre: due nomi diversi vogliono dire di solito due omonimi in una scheda
sola, o lo stesso padre in due schede, e il messaggio dice quale dei due è più probabile. Il genere non si deduce dal nome:
due genitori vanno bene se risultano sposati tra loro o se un archivio li dice padre e madre.

**Luoghi.** Due segni. Il nome indica un luogo vicino («Galca di Palermo») e le coordinate ne sono lontane. Oppure almeno tre
luoghi citati negli stessi passi stanno tutti entro 100 km tra loro e il luogo è a più di 200 km da lì. Regni, contee e
valli non hanno un punto, e il loro nome non conta. Un fiume può avere come punto la sorgente, lontana da dove lo si cita.

## Prova sui dati veri

24 dicembre 2026, base di prova con 37 edizioni scaricate dai portali (26 di Mezzogiorno medievale, 11 di Textor): 15.318
documenti, 42.078 persone, 920 relazioni dalle formule. Ogni caso è stato confrontato con il passo da Claude; va ripetuto
da uno storico.

| Regola | Casi | Esito |
|---|---:|---|
| `genitori_in_eccesso` | 11 | 8 omonimi in una scheda sola («Iohannes filius Pagani» e «Iohannes filius Geronimi» nella stessa carta di Terlizzi del 1169), 3 stesso padre in più schede |
| `luogo_fuori_posto` | 4 | 3 identificazioni da correggere (una chiesa di Roma a Basilea, la Galca di Palermo in Francia, Santa Maria di Roccamadore), 1 punto poco utile (il Tevere alla sorgente) |
| le altre | 0 | nessun caso, quindi nessun falso allarme |

Le regole sulle età hanno bisogno di date, rare nelle carte. Provate sull'intera genealogia del Norman Sicily Project (1.442
filiazioni) segnalano quattro casi, tutti da correggere: Bonifacio del Vasto nato intorno al 1160 e morto
intorno al 1131, le due filiazioni che ne dipendono (non segnalate nel portale: chi ha date impossibili non prova nulla
sui parenti) e un figlio nato negli stessi anni del padre. Con le date di Wikidata non sono state provate: durante la prova il sito
limitava le richieste.

Nella stessa base i controlli trovano in tutto 14.809 anomalie, quasi tutte possibili doppioni: le regole nuove ne aggiungono 15.

Costo: meno di un secondo e circa 30 MB. Di ogni relazione si tengono pochi numeri e di ogni luogo un riquadro, mai le
coppie (REQ-NF-19).

## Regole provate e scartate

- **Due luoghi di emissione lontani nello stesso giorno** nella stessa edizione: 64 casi oltre 60 km in 24 edizioni, quasi
  tutti normali, perché re, vicario e cancelleria scrivono da città diverse.
- **Luogo lontano da tutti quelli citati accanto**, senza chiedere che questi siano vicini tra loro: decine di casi veri, da
  Parigi alla Terra Santa.
- **Più coniugi**: le seconde nozze sono comuni, e senza date non dicono nulla.
- **Fratelli o nipoti di età lontane**: «nepos» vale nipote di zio e di nonno, e tra fratellastri possono passare molti anni.
- **Coordinate fuori dal mondo medievale**: nessun caso.

## Che cosa manca

- «Dividi» per la scheda con più padri: oggi si divide solo dove il controllo trova gruppi separati per anni
  ([schede-da-dividere.md](schede-da-dividere.md)).
- Uffici esclusivi tenuti da due persone insieme: servono gli uffici come attestazioni datate (REQ-ARR-33).
