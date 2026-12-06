# Laboratorio delle simulazioni

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota di progetto per i requisiti REQ-SIM-01…10 (previsti). I riferimenti sono di metodo: i DOI sono verificati, i
testi non sono stati riletti per intero per questa nota, tranne Lemercier 2015.

## A che cosa serve

Il laboratorio è lo spazio in cui l'analista fa domande del tipo «che cosa succederebbe se…» su una rete del portale,
senza mai toccare i dati. Le simulazioni hanno nella ricerca storica un ruolo preciso: sono una specie di storia
controfattuale («come sarebbe la rete se…»), e servono soprattutto a non scambiare per significativo ciò che il caso
o la lacuna delle fonti potrebbero produrre da soli ([Lemercier 2015](https://doi.org/10.1484/m.rurhe-eb.4.00198)).

Il portale ha già due verifiche sulle reti salvate, che il laboratorio estende:

- la **robustezza**: varianti della rete e rete senza una sezione o senza una fonte, con il confronto delle
  classifiche;
- il **modello nullo**: reti casuali che conservano quante persone ha ogni unità e in quante unità compare ogni
  persona, con lo scarto della rete osservata.

## Le domande e i metodi

### Che cosa succede se tolgo una persona o un gruppo

Si tolgono persone singole, gruppi (una famiglia, un ufficio, chi compare in una sola fonte) o persone scelte per
criterio, e si guardano componenti, distanze, centralità e comunità. Il confronto classico è tra rimozione mirata dei
nodi più connessi e rimozione casuale: molte reti reggono alla seconda e si spezzano con la prima
([Albert, Jeong, Barabási 2000](https://doi.org/10.1038/35019019) (non letto per intero)). Una domanda vicina è quali
poche persone, tolte insieme, frammenterebbero di più la rete, o quali raggiungono più persone
([Borgatti 2006](https://doi.org/10.1007/s10588-006-7084-x) (non letto per intero)). In Esplora la rimozione rapida è
REQ-ANA-19; il laboratorio aggiunge gruppi, criteri, curve e ripetizioni.

### Che cosa succede se aggiungo o tolgo un legame

Si aggiunge un legame ipotetico (un matrimonio, un'alleanza, un'ambasceria) o se ne toglie uno, e si vede chi diventa
ponte, come cambiano le comunità e l'equilibrio tra legami positivi e negativi. Il laboratorio può anche proporre i
legami più probabili tra quelli mancanti, per esempio tra chi ha molti vicini in comune: è il problema della
previsione dei legami ([Liben-Nowell, Kleinberg 2007](https://doi.org/10.1002/asi.20591) (non letto per intero)). Un
legame proposto resta un'ipotesi. Diventa un dato solo se lo studioso lo trova in una fonte.

### Quanto reggono i risultati se mancano fonti

È la domanda più importante per le fonti medievali. Si simula la perdita di documenti, sezioni, anni o di una quota di
nodi e legami a caso, e si misura quanto restano stabili le classifiche. Gli studi sui dati imperfetti mostrano che la
stabilità delle misure di centralità cala in fretta con l'errore
([Borgatti, Carley, Krackhardt 2006](https://doi.org/10.1016/j.socnet.2005.05.001) (non letto per intero)). Mostrano
anche che effetti diversi dipendono dal tipo di dato mancante
([Kossinets 2006](https://doi.org/10.1016/j.socnet.2005.07.002) (non letto per intero)); per le fonti storiche
frammentarie la stessa verifica è in [Düring 2016](https://doi.org/10.1093/oso/9780198748519.003.0011) (non letto per
intero).

### È caso o struttura

Si confronta la rete con reti casuali che conservano alcune sue proprietà, per dire se una caratteristica (molti
triangoli, matrimoni dentro lo stesso gruppo, fazioni nette) va oltre il caso. Il modello di base conserva i gradi
([Newman, Strogatz, Watts 2001](https://doi.org/10.1103/PhysRevE.64.026118) (non letto per intero)). In modalità
avanzata si possono stimare modelli che spiegano la rete con meccanismi espliciti (reciprocità, chiusura dei triangoli,
somiglianza), i modelli a grafo casuale esponenziale
([Robins et al. 2007](https://doi.org/10.1016/j.socnet.2006.08.002) (non letto per intero)). Lemercier dà un esempio
storico: sposarsi tra parenti in una piccola comunità può dipendere da quante persone erano disponibili, non da una
strategia ([Lemercier 2015](https://doi.org/10.1484/m.rurhe-eb.4.00198)).

### Fin dove arriva una notizia, un ordine, un'ostilità

Si fa partire qualcosa da una persona e si vede chi raggiunge e in quanti passi. I modelli di diffusione più semplici
fanno passare il contagio lungo ogni legame con una probabilità
([Pastor-Satorras et al. 2015](https://doi.org/10.1103/RevModPhys.87.925) (non letto per intero)). Per comportamenti che
richiedono più conferme (aderire a una parte, ribellarsi) servono modelli a soglia, in cui i legami lunghi contano meno
([Centola, Macy 2007](https://doi.org/10.1086/521848) (non letto per intero)). Con legami datati la diffusione deve
rispettare l'ordine nel tempo: un ordine del 1270 non può passare per un legame del 1275
([Holme, Saramäki 2012](https://doi.org/10.1016/j.physrep.2012.03.001) (non letto per intero)).

### Che cosa succede nel tempo

Si ripercorre la rete per finestre e si costruiscono scenari: «se Manfredi non fosse morto nel 1266», cioè la rete con
una persona tolta solo da una data in poi. In modalità avanzata si stimano i meccanismi che spiegano il passaggio da un
periodo all'altro (reciprocità, chiusura dei triangoli, somiglianza) con i modelli orientati all'attore
([Snijders, van de Bunt, Steglich 2010](https://doi.org/10.1016/j.socnet.2009.02.004) (non letto per intero)). Questi
modelli chiedono osservazioni ripetute delle stesse persone, che le fonti medievali danno di rado. Il laboratorio deve
dire quando i dati non bastano.

### Dove intervenire

Una domanda più contemporanea, ma utile per leggere le scelte del passato, è quale persona o quale legame avrebbe
cambiato di più la rete ([Valente 2012](https://doi.org/10.1126/science.1217330) (non letto per intero)). Per esempio:
un matrimonio dinastico, una nomina, un'alleanza. Nel laboratorio è la versione sistematica delle domande precedenti:
quale aggiunta o rimozione, tra quelle possibili, sposta di più una misura.

## Principi

- **Mai sui dati.** Gli scenari sono personali, come le decisioni sulle schede; si condividono con l'indirizzo e non
  entrano nella base comune.
- **Riproducibili.** Ogni scenario registra rete di partenza, operazioni, parametri, seme casuale e versione del
  modulo, come le reti salvate.
- **Ipotetici e incerti.** Ogni risultato è detto «simulato», con più ripetizioni e un intervallo, mai come dato delle
  fonti.
- **Base e avanzata.** In modalità base ci sono domande pronte con la risposta in parole e il prima/dopo sul grafo; in
  avanzata parametri, modelli e curve.
- **Calcolo in coda.** Le simulazioni pesanti girano nel lavoratore in coda, con avanzamento, limiti dichiarati e
  annullamento.
