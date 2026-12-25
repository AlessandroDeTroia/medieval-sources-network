# Chi fa che cosa a chi nelle cronache

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-ARR-22. «Relazioni dalle formule» legge nelle fonti narrative le azioni tra due persone o gruppi: chi agisce, che cosa
fa, verso chi. Sono **inferenze da rivedere**, e sono **un minimo**: le regole trovano una piccola parte di ciò che la cronaca racconta.

## Che cosa si registra

Per ogni azione: soggetto, azione, oggetto (la direzione), il segno, il passo, la certezza («media») e la versione del modulo.

| Relazione | Livello | Segno | Azioni lette |
|---|---|---|---|
| agisce contro | giudiziario e conflittuale | ostilità | cattura, vittoria, uccisione, attacco, battaglia, campagna, cacciata, deposizione, scomunica, condanna, tradimento, resistenza, abbandono |
| si ribella a, o rompe con | giudiziario e conflittuale | ostilità | ribellione, rottura della fedeltà |
| rifiuta la fedeltà a | giudiziario e conflittuale | ostilità | giuramento o omaggio non prestato |
| giura fedeltà o si sottomette a | feudale e di dipendenza | aiuto o accordo | giuramento, omaggio, resa |
| aiuta o favorisce | politico-istituzionale | aiuto o accordo | aiuto, liberazione, assoluzione, incoronazione, accoglienza, concessione, nomina |
| si accorda con | politico-istituzionale | aiuto o accordo | pace, tregua, alleanza |
| consiglia, chiede o ordina a | **influenza** | nessuno | consiglio, ammonimento, persuasione, richiesta, convocazione, ordine, costrizione, istigazione |
| si rivolge a | **comunicazione** | nessuno | lettera, ambasceria, risposta, notizia, parole, colloquio, saluto |

I primi tre tipi stanno sotto il generale «si oppone a» ([gerarchia-relazioni.md](gerarchia-relazioni.md)). L'azione e il segno si
leggono nella scheda della persona, tra le proposte da rivedere e tra i passi di un legame in Esplora. Chi corregge il tipo di una
relazione ne cambia anche il segno.

Scelte che vengono dagli studi sulle cronache (Rosé 2016, in [bibliografia-medievalsna.md](bibliografia-medievalsna.md)):

- **I gruppi restano collettivi.** «Panormitani» è una scheda sola, e non diventa un legame con singole persone. Un gruppo che la
  fonte non marca («quidam barones») non dà nulla. Il popolo di un titolo («rex Anglorum») non agisce.
- **Un giuramento rifiutato** è un tipo a sé, mai una fedeltà. Le altre azioni volute e non dette compiute («capere voluit») portano
  «tentativo».
- **Una rottura** dice solo la rottura. Non se ne ricava una fedeltà precedente, né una data d'inizio.
- **Le opposizioni non si sommano.** Se in Esplora il livello «giudiziario e conflittuale» è acceso insieme ad altri, o alla
  co-presenza, un avviso lo dice. Tenerle del tutto fuori dalle misure è REQ-RET-15, ancora da fare.
- **La co-presenza** resta disponibile accanto, come livello a sé, con la sua unità di testo dichiarata.

Una relazione di cronaca vale «secondo l'autore»: dice che cosa la fonte racconta, non che sia avvenuto.

## Da dove viene il metodo

- La terna soggetto–azione–oggetto, con le negazioni e i soggetti collettivi, è quella di Franzosi (1998). Franzosi avverte anche
  che le azioni non si dividono in classi che si escludono: i raggruppamenti della tabella sono scelte del portale.
- «Influenza» e «comunicazione» vengono da Fernández-Aceves (2017), che ha codificato a mano 1174 interazioni in 420 eventi del *Liber de
  Regno Sicilie*, dirette e con nodi collettivi come la *plebs* di Palermo. Le voci del portale riprendono le sue solo in parte.
- Opitz, Born e Nastase (2018) hanno estratto relazioni dai *Regesta Imperii* in modo automatico, partendo dal verbo.

Di questi tre studi si sono consultati i passi utili al metodo, non il testo intero.

## Come legge

Le regole usano solo i nomi marcati dalla fonte, e parlano se tra due nomi ci sono le sole parole dell'azione, i titoli e pochi
avverbi. Guardano i casi latini («Heinricus Sclavos subiugavit»), il passivo («Boamundus a Turchis captus est»), il numero del verbo
(«Fridericus et Karolus ceperunt» non è un'azione del solo Carlo), le grafie medievali («uicit», «precepit»). Una negazione, un'ipotesi o un
secondo nome che potrebbe fare da soggetto le fanno tacere. I verbi sono in `backend/rfm/config/azioni.json`, il codice in
`backend/rfm/azioni.py`.

Si applicano alle sole fonti di tipo «narrativa»: negli atti le stesse parole («concessit», «mandamus») sono formule, e vanno lette con altre regole.

## Quanto è affidabile

Prova del 25 dicembre 2026 su edizioni di Textor. Regole scritte su 17 cronache; ha letto i passi Claude, e la lettura **va ripetuta da uno
storico**.

| Prova, su edizioni non usate per scrivere le regole | Edizioni | Azioni trovate | Giuste |
|---|---|---|---|
| prima | 35 | 15 | 13 |
| seconda, dopo aver corretto i due errori della prima | 15 | 9 | 8 |
| **insieme** | 50 | 24 | **21 (88%)** |

- Ventiquattro casi sono pochi: la precisione vera può stare tra il 69 e il 96% (intervallo di Wilson al 95%).
- I tre errori: «Templarii nee Hospitalarii voluerunt Francos adiuvare», con «nec» letto male nella scansione; «Heraclius occiso Foca a Sergio … coronatus»,
  dove il coronato è Eraclio; «Severum constituit Cesares», dove «Cesares» è la carica. Sono stati corretti dopo la lettura, quindi le due
  prove non misurano più la versione di oggi.
- Diverse azioni vengono da compilazioni e raccontano fatti antichi (Erode, Foca, Dario): sono lette bene, ma non parlano del Medioevo.

**Copertura.** Sono stati estratti a sorte 88 passi, lunghi al più 500 caratteri e con almeno due nomi marcati, dalle edizioni della prima
prova. Vi si leggono 12 azioni tra due nomi marcati; le regole ne trovano **1 (8%**, intervallo tra l'1 e il 35%).

- Sfuggono soprattutto: il soggetto lontano o sottinteso («Hic … cum Fridericum cepisset»), le subordinate, i verbi rari
  («exierunt Agareni … per Francos»), gli oggetti in elenco.
- Molto si perde prima delle regole: spesso una delle due persone non è marcata, o è detta solo «rex» o «papa».
- Che due persone non siano legate non vuol dire che la cronaca non lo dica. Con numeri così bassi le azioni servono a trovare passi da
  leggere, non a misurare una rete.

## Limiti

- Solo latino: i testi in volgare non danno azioni.
- La data è quella del passo, se ne ha una, o del documento; l'ordine degli eventi nello stesso anno non si ricostruisce.
- Il segno dipende dal verbo, non dal contesto: una «concessione» può essere forzata, un'«accoglienza» ostile.
- La certezza è «media» per tutte: non distingue una regola dall'altra.

## Dopo l'aggiornamento

Va riavviato «Relazioni dalle formule» in Amministrazione → Arricchimenti. Nessuna migrazione.

## Prove

`backend/tests/unit/test_azioni.py`, `backend/tests/integration/test_azioni.py`, `frontend/tests/azioni.test.ts`.

## Riferimenti

- Fernández-Aceves H. (2017), Social network analysis and narrative structures: measuring communication and influence in a medieval source
  for the Kingdom of Sicily, *Intersticios Sociales* 14, 125–153, [doi:10.55555/is.14.148](https://doi.org/10.55555/is.14.148).
- Franzosi R. (1998), Narrative as data: linguistic and statistical tools for the quantitative study of historical events,
  *International Review of Social History* 43 (suppl. 6), 81–104, [doi:10.1017/S002085900011510X](https://doi.org/10.1017/S002085900011510X).
- Opitz J., Born L., Nastase V. (2018), Induction of a large-scale knowledge graph from the Regesta Imperii, *LaTeCH-CLfL 2018*,
  [aclanthology.org/W18-4518](https://aclanthology.org/W18-4518/).
- Rosé I. (2016), À quelles sources se vouer ?, [reshist.hypotheses.org/913](https://reshist.hypotheses.org/913).
