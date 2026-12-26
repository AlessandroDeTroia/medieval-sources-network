# Comprensione delle reti: modalità base e avanzata

Progetto dei requisiti REQ-CMP-01…11. Lo scopo è che chi usa il portale capisca le dinamiche di potere, i luoghi
centrali e le date cardine e di rottura. Lo deve poter fare senza essere esperto di analisi delle reti (modalità
base) e con tutti gli strumenti, se lo è (modalità avanzata). Sono requisiti, non ancora codice: il riquadro
«In evidenza» di Esplora è il primo passo (REQ-CMP-02 parziale).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

## Due modalità, una sola rete (REQ-CMP-01)

Le due modalità sono due modi di guardare la stessa rete, con lo stesso indirizzo citabile. Non sono due programmi.

- **Base** parte da domande («chi conta?», «chi collega?», «dove?», «quando cambia?»). Risponde in parole, mostra poche
  scelte e rimanda ai passi delle fonti.
- **Avanzata** offre tutti i parametri, le misure per nodo e l'esportazione.

Si passa da una modalità all'altra senza perdere la rete aperta. Lo schema è quello di Shneiderman (1996): prima la
visione d'insieme, poi lo zoom e i filtri, infine i dettagli a richiesta.

## Modalità base: quattro letture

Le letture della modalità base sono quattro, più quella dei luoghi descritta sotto.

**Strutturale e di potere (REQ-CMP-02).** Chi sta al centro (grado, forza, eigenvector) e chi fa da ponte tra gruppi
(Burt 1992; il calcolo, che tiene da parte i centri, è in `docs/ponti-tra-gruppi.md`). La lettura dice anche che ruolo di intermediazione ha un nodo, per esempio
se collega persone della stessa comunità o di comunità diverse (Gould e Fernandez 1989).

L'esempio storico di riferimento è l'analisi dell'ascesa dei Medici (Padgett e Ansell 1993). Lì il potere viene dalla
posizione tra gruppi che non comunicano tra loro, non dal numero di legami.

**Gerarchica (REQ-CMP-03).** Nucleo e periferia (Borgatti ed Everett 2000) e livelli di coesione, cioè i k-core
(Seidman 1983). La lettura confronta questa struttura con i titoli e gli uffici dichiarati dalle fonti: chi ha
l'ufficio più alto è anche al centro della rete?

**Multilivello (REQ-CMP-04).** Le persone stanno dentro gruppi, istituzioni e luoghi: per esempio un giustiziere dentro
la sua provincia, un monastero dentro la sua diocesi. La lettura confronta la posizione di una persona con quella del
suo gruppo (Lazega et al. 2008).

**Relazionale (REQ-CMP-05).** Distingue il legame dichiarato dalla fonte (parentela, ufficio, dipendenza,
corrispondenza) dalla sola co-presenza nella stessa unità. La pagina dice sempre quale dei due si sta guardando. Sui
limiti e sugli usi dei metodi formali di rete in storia: Lemercier (2015).

## Luoghi e tempo

**Luoghi centrali, modalità base (REQ-CMP-06).** I luoghi più citati e quelli che collegano più persone o più luoghi.
Compaiono sulla mappa con una dimensione proporzionale alla centralità e una frase che dice perché sono centrali.

**Date cardine e di rottura, modalità base (REQ-CMP-07).** Sulla linea del tempo si segnalano gli anni in cui la rete
cambia di più: chi entra e chi esce dal centro, quanto si rinnovano i legami. Accanto stanno gli eventi noti, come
riferimento dichiarato e modificabile, per esempio la morte di Federico II (1250), Benevento (1266), Tagliacozzo (1268)
e il Vespro (1282). Ogni rottura è accompagnata dal cambiamento che la giustifica.

**Modalità avanzata nel tempo (REQ-CMP-08).** Comprende:

- finestre mobili, con le misure calcolate per ogni finestra;
- il ricambio di nodi e legami tra una finestra e l'altra;
- la rilevazione dei punti di rottura con un metodo dichiarato, come PELT (Killick et al. 2012) applicato alle serie
  delle misure;
- le traiettorie dei singoli nodi;
- la stabilità delle comunità nel tempo, con diagrammi alluvionali (Rosvall e Bergstrom 2010).

L'incertezza delle date aoristiche si propaga alle misure di ogni finestra.

**Modalità avanzata nei luoghi (REQ-CMP-09).** Reti persona–luogo e luogo–luogo, centralità dei luoghi e itinerari,
per esempio quelli della corte. Si confronta la distanza geografica con l'intensità dei legami (Barthélemy 2011) e si
seguono i centri che cambiano nel tempo. Per l'uso dei metodi di rete sui luoghi del passato: Brughmans (2013).

## Verificabilità e prova con gli utenti

**Verificabilità (REQ-CMP-10).** Ogni frase della modalità base rimanda alla misura, alla soglia usata e ai passi
delle fonti. Le incertezze si dicono accanto alla frase, non in nota: menzioni inferite, date aoristiche, nodi nascosti
dai filtri. In Esplora, e in «In evidenza» della modalità avanzata, sotto la frase si leggono:

- la **misura** con il suo valore;
- la **soglia** che ha scelto le parole, con la scala vicina: «densità 0,05: «rada» da 0,03, «abbastanza densa» da 0,10»;
- le **menzioni inferite** delle persone nominate e, in «Relazioni», le coppie che hanno solo relazioni da rivedere;
- **«Passi delle fonti»**: i legami da cui viene la frase, al più tre o quattro, dal più forte, ognuno con i primi due
  passi e il collegamento al lettore. I passi si chiedono all'apertura, con le stesse fonti, periodo e unità della rete. Un
  passo lungo si accorcia attorno alle due menzioni. Dove la frase conta menzioni c'è il collegamento alla scheda.

Ciò che rende incerta l'intera lettura sta subito dopo le frasi: nodi nascosti dai filtri o dalla riduzione della rete,
menzioni inferite, date che cadono solo in parte nel periodo (peso aoristico, Ratcliffe 2000), documenti senza data.

| Frase | Soglie |
|---|---|
| densità | molto densa da 0,30; abbastanza densa da 0,10; rada da 0,03; sotto, molto rada |
| centralizzazione | accentrata da 0,50; raccolta attorno ad alcuni centri da 0,20; sotto, diffusa |
| modularità | gruppi ben separati da 0,40; riconoscibili da 0,30; sotto, poco separati |
| transitività | molti triangoli chiusi da 0,50; una parte da 0,20; sotto, pochi |
| il primo «stacca» gli altri | almeno 2,5 volte i legami del secondo |
| nodo centrale | z del grado almeno 2,5 (Guimerà e Amaral 2005); se nessuno la supera, il nodo con più legami |

Salvo l'ultima sono scelte del portale, non test statistici, e il portale lo scrive. Stanno in `SOGLIE`
(`frontend/src/rete.ts`) e `STACCO_CENTRO` (`frontend/src/esplora.ts`); i legami da cui viene ogni frase in
`frontend/src/prove.ts`. Le frasi si fermano ai livelli statistico e degli andamenti (Lundgard e Satyanarayan 2022): che
cosa una posizione voglia dire nella storia spetta allo studioso.

Limiti: le frasi sul numero dei documenti non hanno passi propri; un legame che viene da un archivio esterno, come una
presenza dei Regesta Imperii, non ha un passo nelle fonti, e lo si dice; la versione dimostrativa non contiene i passi;
di una rete salvata si leggono i passi nei dati attuali.

**Prova con gli utenti (REQ-CMP-11).** Le prove si fanno con storici che svolgono compiti reali, per esempio «chi
faceva da tramite tra la corte e le province nel 1270?», ragionando ad alta voce. Per ogni modalità si usa anche il
questionario SUS (Bangor et al. 2008). Le prove si ripetono a ogni versione importante e i risultati si pubblicano qui.

## Riferimenti

- Bangor, A., Kortum, P. T., Miller, J. T. (2008). An empirical evaluation of the System Usability Scale.
  *International Journal of Human–Computer Interaction* 24(6), 574–594.
  [doi:10.1080/10447310802205776](https://doi.org/10.1080/10447310802205776)
- Barthélemy, M. (2011). Spatial networks. *Physics Reports* 499(1–3), 1–101.
  [doi:10.1016/j.physrep.2010.11.002](https://doi.org/10.1016/j.physrep.2010.11.002)
- Borgatti, S. P., Everett, M. G. (2000). Models of core/periphery structures. *Social Networks* 21(4), 375–395.
  [doi:10.1016/S0378-8733(99)00019-2](https://doi.org/10.1016/S0378-8733(99)00019-2)
- Brughmans, T. (2013). Thinking through networks: a review of formal network methods in archaeology. *Journal of
  Archaeological Method and Theory* 20(4), 623–662. [doi:10.1007/s10816-012-9133-8](https://doi.org/10.1007/s10816-012-9133-8)
- Burt, R. S. (1992). *Structural Holes: The Social Structure of Competition*. Cambridge (MA), Harvard University Press.
- Gould, R. V., Fernandez, R. M. (1989). Structures of mediation: a formal approach to brokerage in transaction
  networks. *Sociological Methodology* 19, 89–126. [doi:10.2307/270949](https://doi.org/10.2307/270949)
- Guimerà, R., Amaral, L. A. N. (2005). Functional cartography of complex metabolic networks. *Nature* 433, 895–900.
  [doi:10.1038/nature03288](https://doi.org/10.1038/nature03288)
- Killick, R., Fearnhead, P., Eckley, I. A. (2012). Optimal detection of changepoints with a linear computational cost.
  *Journal of the American Statistical Association* 107(500), 1590–1598.
  [doi:10.1080/01621459.2012.737745](https://doi.org/10.1080/01621459.2012.737745)
- Lazega, E., Jourda, M.-T., Mounier, L., Stofer, R. (2008). Catching up with big fish in the big pond? Multi-level
  network analysis through linked design. *Social Networks* 30(2), 159–176.
  [doi:10.1016/j.socnet.2008.02.001](https://doi.org/10.1016/j.socnet.2008.02.001)
- Lemercier, C. (2015). Formal network methods in history: why and how? In G. Fertig (a cura di), *Social Networks,
  Political Institutions, and Rural Societies*, Turnhout, Brepols, 281–310.
  [doi:10.1484/M.RURHE-EB.4.00198](https://doi.org/10.1484/M.RURHE-EB.4.00198)
- Lundgard, A., Satyanarayan, A. (2022). Accessible visualization via natural language descriptions: a four-level model of
  semantic content. *IEEE Transactions on Visualization and Computer Graphics* 28(1), 1073–1083.
  [doi:10.1109/TVCG.2021.3114770](https://doi.org/10.1109/TVCG.2021.3114770)
- Padgett, J. F., Ansell, C. K. (1993). Robust action and the rise of the Medici, 1400–1434. *American Journal of
  Sociology* 98(6), 1259–1319. [doi:10.1086/230190](https://doi.org/10.1086/230190)
- Ratcliffe, J. H. (2000). Aoristic analysis: the spatial interpretation of unspecific temporal events. *International
  Journal of Geographical Information Science* 14(7), 669–679.
- Rosvall, M., Bergstrom, C. T. (2010). Mapping change in large networks. *PLoS ONE* 5(1), e8694.
  [doi:10.1371/journal.pone.0008694](https://doi.org/10.1371/journal.pone.0008694)
- Seidman, S. B. (1983). Network structure and minimum degree. *Social Networks* 5(3), 269–287.
  [doi:10.1016/0378-8733(83)90028-X](https://doi.org/10.1016/0378-8733(83)90028-X)
- Shneiderman, B. (1996). The eyes have it: a task by data type taxonomy for information visualizations. *Proceedings
  1996 IEEE Symposium on Visual Languages*, 336–343. [doi:10.1109/VL.1996.545307](https://doi.org/10.1109/VL.1996.545307)
