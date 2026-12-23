# Cambia la rete o cambia la documentazione

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-CMP-13 e REQ-QUA-10, realizzati in Esplora nelle domande «Tempo» e «Centro».

## Perché

Un fondo ricco dà a chi vi compare un rilievo che dice la ricchezza del fondo e non l'importanza della persona: è il caso
delle carte di Coldingham ([Hammond, Jackson 2017, p. 361](https://poms.kdl.kcl.ac.uk/documents/112/WHOLE_BOOK_Pt3.pdf)).
Ruffini-Ronzani chiama «nidi documentari» i periodi in cui gli atti vengono da un solo ente
([Ruffini-Ronzani 2016](https://pure.unamur.be/ws/files/13902158/2016_L_analyse_de_r_seaux_Res_Hist.pdf)). Prima di
leggere un cambiamento della rete bisogna quindi sapere se è cambiato ciò che si è conservato.

## Che cosa si vede

- **Tempo.** Prima della lettura, una frase per ogni coppia di periodi vicini. A richiesta una tabella: documenti, anni,
  persone per documento, tipo e fondo principale, nodi con legami e legami. I confini si spostano, si aggiungono (fino a
  sei periodi) e si tolgono; il portale dice se il risultato è rimasto lo stesso.
- **Centro.** Quanto rete e persone più legate dipendono da un solo fondo, e la stessa rete senza il fondo principale, con
  il posto di ciascuno prima e dopo.

Contano ambito, filtri, periodo e vista di Esplora. La rete è quella di sola co-presenza, intera: può avere più nodi di
quella disegnata, che si riduce ai più legati. Con persone scelte contano i documenti che le citano. Non vale per le reti
salvate né per la versione dimostrativa. I confini scelti non entrano nell'indirizzo della vista.

## Da dove viene un documento

1. «Registri perduti», se l'edizione dichiara un registro perduto (`lostRegister`);
2. l'archivio nominato nella segnatura: ciò che precede la prima virgola, per esempio «Archivio di Montevergine»;
3. altrimenti l'edizione che lo pubblica, sempre detta come tale.

Il 23 dicembre 2026 si sono guardate 46 edizioni di Mezzogiorno medievale. Dieci danno la segnatura; in otto questa nomina
l'archivio, per esempio Montevergine, in due è solo un numero («2648», «C-450») e non lo dice. Altre dodici, soprattutto
registri angioini, dichiarano un registro perduto. Per le restanti 24 conta l'edizione. I registri perduti contano come una serie sola. Lo stesso archivio
scritto in due modi conta come due. La biblioteca che conserva una copia non conta: non dice da dove viene l'atto.

## Come si confrontano due periodi

Senza confini scelti i periodi sono tre, con un numero simile di documenti. Con periodi di uguale durata poche date isolate
lascerebbero periodi quasi vuoti. Un documento datato a un intervallo si ripartisce tra i periodi (peso aoristico); le
edizioni concordanti di uno stesso atto contano una volta.

| Voce | Misura, da 0 a 1 |
|---|---|
| documenti, persone per documento, nodi, legami | differenza relativa: \|a − b\| / max(a, b) |
| tipi di documento, fondi | distanza di variazione totale tra le proporzioni |
| chi ha più legami | quota dei primi dieci che non si ritrova nell'altro periodo |

La voce documentaria che cambia di più si confronta con la maggiore tra nodi e legami:

- sotto 0,3 la documentazione si dice simile;
- da 0,3 in su, se cambia almeno quanto la rete, l'avviso dice che il cambiamento può venire da lì; se cambia meno, che va
  tenuta in conto;
- con meno di 5 documenti in un periodo non si confronta.

Il ricambio dei primi si dice ma non entra nel paragone: tra due generazioni è quasi sempre totale e coprirebbe un cambio
d'archivio. La durata si mostra, e si segnala se uno dei due periodi dura almeno il doppio dell'altro.

Un fondo «domina» dall'80% dei documenti o dei legami; una persona dipende da un fondo se ne vengono almeno l'80% dei suoi
legami. Tutte le soglie sono scelte del progetto, indicative, senza valore di prova statistica. Un avviso dice che la
documentazione *può* spiegare il cambiamento, non che lo spiega.
