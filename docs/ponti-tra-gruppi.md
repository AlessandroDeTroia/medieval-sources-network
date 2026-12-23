# Ponti tra gruppi e porte verso il centro

Richiesta del 23 dicembre 2026 (REQ-ANA-36): in Esplora i «ponti» erano pochi nodi, quasi sempre gli stessi con più
legami. A chi indaga interessano di più le figure che uniscono gruppi diversi, o che stanno a un passo dai nodi centrali.

## Perché la betweenness non bastava

La domanda «Chi fa da ponte» ordinava i nodi per betweenness. Un nodo con molti legami sta però quasi sempre su molti
cammini, e la classifica ripeteva quella dei centri. Everett e Valente (2016) distinguono per questo la centralità
dall'intermediazione: dividono la betweenness per il grado, perché chi ha molti legami la ottiene comunque. Il riquadro
«In evidenza» lo faceva già, ma i centri restavano in cima.

Guimerà e Amaral (2005) classificano i nodi secondo due domande separate: quanto sono collegati dentro il proprio
gruppo, e quanto i loro legami si distribuiscono tra gruppi diversi. I nodi che uniscono gruppi senza essere centri
(*non-hub connectors*) sono una categoria a sé. Nelle reti metaboliche studiate si conservano più dei centri interni a
un solo gruppo. È un risultato di biologia: qui se ne riprende il metodo, non la conclusione.

## Come si calcola

Il calcolo è nel browser (`frontend/src/ponti.ts`), sulla rete disegnata, quindi segue i filtri. I gruppi sono le
comunità di Louvain calcolate dal server.

1. **Nodi centrali.** Un nodo è centrale se il suo grado supera la media di almeno 2,5 deviazioni standard, dentro il
   proprio gruppo (la soglia degli hub di Guimerà e Amaral) o nell'intera rete. Il secondo criterio è un'aggiunta del
   portale: senza, Federico II con 44 legami non risulterebbe centrale, perché sta nel gruppo di Manfredi, che ne ha
   116. Se nessuno supera la soglia, il centro è il nodo con più legami.
2. **Ponti tra gruppi.** Per ogni nodo si contano le coppie di suoi vicini che stanno in gruppi diversi e non sono
   legate tra loro. Ogni coppia vale 1 diviso il numero di nodi che la mettono in contatto: 1 se c'è solo lui. È
   l'intermediazione parziale di Gould e Fernandez (1989), ristretta alle coppie di gruppi diversi e senza direzione.
   I centri restano fuori dall'elenco, ma contano come tramiti e come estremi delle coppie.
3. **Porte verso il centro.** Tra i nodi a un passo da un centro si cerca chi vi porta altri: i nodi che distano due
   passi dal centro più vicino. L'ordine segue quanti di loro non hanno altra via. Una porta può restare dentro un solo
   gruppo, e allora non è un ponte.

Oltre 20 milioni di passi (somma dei quadrati dei gradi) il conteggio delle coppie bloccherebbe la pagina. In quel caso
si usa la betweenness divisa per il grado, solo per i nodi che toccano altri gruppi.

## Che cosa si vede

- **Grafo**, domanda «Ponti»: in rosso i primi dieci ponti, scuri i nodi centrali, a tinte chiare i gruppi. I legami con
  cui un ponte passa a un altro gruppo hanno una punta di rosso. La grandezza segue il valore di ponte; i centri hanno
  una grandezza media e fissa, perché non schiaccino la scala.
- **Lettura**: il primo ponte, quanti ponti stanno a un passo da un centro, la prima porta, i centri esclusi, l'elenco
  con i gruppi uniti e i centri vicini.
- **Selezione**: per il nodo scelto, se fa da ponte o da porta.
- **Avanzata**: «ponte» tra le dimensioni e «ponti tra gruppi» tra i colori; la domanda «Ponti» li propone e, uscendo,
  tornano le scelte di prima. Schede «Ponti tra gruppi» e «A un passo dal centro» nell'analisi, elenco nel pannello
  «Misure», colonna nella tabella e nel CSV dei nodi. La betweenness resta tra le misure.

## Prova sui dati del portale

Rete di partenza del 23 dicembre 2026: persone, stessa frase, 781 nodi, 1.034 legami. Per betweenness i primi erano
Manfredi (116 legami), Federico II (44), Roberto il Guiscardo (26), Umberto d'Altavilla (9) e Carlo I (47). Con la nuova
misura i centri sono 15 e i primi ponti sono Folco di Calabria, Pietro da Vico, Simone di Brie, Giovanni di Brienne e
Giovanni di Sabello, con un numero di legami tra 9 e 16. I primi dieci stanno tutti a un passo da un nodo centrale.

## Limiti

- **I gruppi non sono fissi.** Louvain dà divisioni un po' diverse secondo il seme casuale. Rifacendo i gruppi con 50
  semi sulla stessa rete, i primi dieci hanno in comune con quelli mostrati da 4 a 10 nomi, con mediana 7,5. Pietro da
  Vico e Simone di Brie ci sono sempre, Folco di Calabria 45 volte su 50, Urbano IV solo 7. Il portale usa un seme
  fisso, quindi la stessa rete dà sempre lo stesso elenco; ma le posizioni basse vanno prese con cautela.
- **La soglia dei centri è netta.** Chi sta appena sopra esce dall'elenco dei ponti: Bertoldo di Hohenburg e Galvano
  Lancia, con 22 e 27 legami, qui sono centri.
- **I legami sono citazioni insieme**, non rapporti dichiarati: un ponte può dipendere da poche frasi.
- **La posizione non è potere.** Un intermediario può guadagnarne influenza o esserne esposto, e lo dicono le fonti
  (Lemercier 2005; `docs/bibliografia-medievalsna.md`).

## Riferimenti

- Everett, M. G., Valente, T. W. (2016). Bridging, brokerage and betweenness. *Social Networks* 44, 202–208.
  [doi:10.1016/j.socnet.2015.09.001](https://doi.org/10.1016/j.socnet.2015.09.001) (non letto per intero)
- Gould, R. V., Fernandez, R. M. (1989). Structures of mediation: a formal approach to brokerage in transaction
  networks. *Sociological Methodology* 19, 89–126. [doi:10.2307/270949](https://doi.org/10.2307/270949)
- Guimerà, R., Amaral, L. A. N. (2005). Functional cartography of complex metabolic networks. *Nature* 433, 895–900.
  [doi:10.1038/nature03288](https://doi.org/10.1038/nature03288) (non letto per intero)
