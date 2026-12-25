# Relazioni a più livelli: raccolta, revisione, misure

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-ARR-17, 19, 21, REQ-RET-02 e REQ-ANA-16 (18 dicembre 2026). È il passo 3 dell'ordine di lavoro di
`docs/livelli-semantici.md`: le relazioni estratte dalle formule (`docs/relazioni-dalle-fonti.md`) e le parentele di
Wikidata (`docs/wikidata.md`) si raccolgono per livello e si misurano insieme alla co-presenza.

## Che cosa si raccoglie

Nello stesso ambito di Esplora (fonti, portale, raccolta, periodo, tipi di scheda, vista personale):

| Da dove | Che cosa | Quando entra |
|---|---|---|
| fonte | relazioni marcate dalla fonte | sempre |
| formule | relazioni del modulo delle formule (`rfm.relazioni`) | se convalidate o corrette; le altre solo con «inferenze» (REQ-RET-03) |
| studioso | relazioni lette in un passo e aggiunte dal Lettore | sempre: sono interpretazioni dichiarate, con il nome di chi le ha registrate |
| Wikidata, Norman Sicily Project | parentele (padre, madre, figli, coniuge, fratelli) verso altre schede del portale | se un amministratore le ha accettate; su richiesta anche quelle da decidere |
| co-presenza | chi è citato con chi, nell'unità scelta (frase, paragrafo, atto) | come livello a sé, spegnibile |

Le relazioni rifiutate non entrano mai. Ogni scheda è letta nella sua forma canonica, e le schede escluse dalle reti
restano fuori.

Con un ambito di fonti, una parentela di Wikidata entra solo se le due schede sono citate in quelle fonti. Con un
periodo, contano le relazioni attestate in documenti datati in quel periodo. Quelle non datate si contano a parte,
come nella co-presenza.

Ogni tipo di relazione appartiene a uno o più livelli del vocabolario comune (`rfm/config/relazioni.json`). Per
esempio «ha un ufficio in» sta in «politico-istituzionale» e in «persone e luoghi», «erede di» in «parentela» e in
«economico e patrimoniale». Il vocabolario ha un tipo nuovo, «affine di», che oggi nasce solo dalle deduzioni.

## Revisione e raccolta a mano

- **Amministrazione → Proposte**, con il tipo «Relazioni», elenca le relazioni dei passi, con filtri per stato,
  livello, origine, fonte e scheda, e ne mostra il passo con soggetto e oggetto evidenziati (`proposte-coda.md`). Un amministratore può:
  - convalidarle;
  - correggerne il tipo, scegliendo tra i tipi con lo stesso oggetto (persona o luogo);
  - rifiutarle.

  Per correggere o rifiutare serve una nota, e chi ha deciso e quando resta visibile a tutti.
- **Lettore**: scelta una menzione, un amministratore aggiunge una relazione verso un'altra scheda citata nello stesso
  passo, con tipo, certezza e nota. La relazione entra come interpretazione dello studioso (`prov-interpretation`),
  già convalidata. Il server rifiuta:
  - un oggetto del tipo sbagliato (un luogo per «figlio di»);
  - due schede uguali;
  - due schede di cui nessuna è citata nel passo.

  Esempio delle prove: «Riccardus, heredes Iacobi». La formula non legge «heredes» dopo una virgola, perché negli
  elenchi apre di solito un'altra voce; lo studioso che legge il passo può aggiungere la relazione.

API: `GET /api/relazioni/` (filtri `stato`, `livello`, `tipo`, che comprende i più specifici, `fonte`, `entita`, `origine`), `POST /api/relazioni/`
e `POST /api/relazioni/{id}/decidi/` (solo amministratori), `GET /api/livelli/` per il vocabolario.

## Le misure

`GET /api/multilivello/` accetta gli stessi parametri di Esplora, più:

- `livelli`;
- `esterni` (`no`, `accettati`, `tutti`);
- `deduzioni`;
- `copresenza`.

In Esplora, in modalità avanzata, i risultati compaiono nel riquadro **Livelli**, accanto a Lettura, Selezione e Misure.
La risposta contiene anche l'elenco delle relazioni dichiarate, una per coppia e tipo (`legami`, al più 5000, con
`legami_totale` e le etichette dei tipi). Sul grafo di Esplora le relazioni arrivano invece con l'esplorazione stessa:
`GET /api/esplora/?livelli=…&copresenza=0&pesi=…` restituisce la rete unita dei livelli accesi, `livelli` (accesi,
pesi, disponibili con il motivo di quelli spenti, avvertenze) e `strati.archi` (per ogni legame con relazioni: peso per
livello, tipi, origini, certezze, convalida) (`docs/esplora-interfaccia.md`). La raccolta è la stessa
(`dichiarate()` in `apps/factoids/multilivello.py`).

- **Per livello:** nodi, legami, densità, componenti, chi ha più legami e da dove vengono i legami (fonte,
  formule, studioso, Wikidata, deduzione).
- **Rete aggregata:** le stesse misure sull'unione dei livelli scelti.
- **Sovrapposizione:** per ogni coppia di livelli, le coppie di schede collegate in entrambi. C'è anche la
  sovrapposizione media di Battiston, Nicosia e Latora (2014): per ogni coppia collegata, la quota dei livelli in cui
  lo è. Vale 1/M se ogni coppia sta in un solo livello e 1 se sta in tutti.
- **Partecipazione:** per ogni scheda, P = M/(M−1) · (1 − Σ (kᵅ/o)²), dove kᵅ sono i legami nel livello α e o è
  la loro somma (stessi autori). P vale 0 se tutti i legami stanno in un livello e 1 se sono divisi in parti uguali.
  M conta solo i livelli con almeno un legame, perché un livello vuoto non deve abbassare la partecipazione di tutti.
- **Contrasti:** chi è tra i cinque più collegati in un livello (con almeno tre legami e almeno due per la scheda) e
  non ha legami in un altro. È la domanda di Padgett e Ansell (1993). Accanto si dice sempre quanti legami ha l'altro
  livello: l'assenza in un livello povero di dati non dice nulla.

- **Comunità per livello confrontate:** i gruppi di Louvain (Blondel et al. 2008) di ogni livello con legami, con
  il seme fisso: stessi dati, stessi gruppi. Ogni gruppo prende il nome della sua scheda più collegata. Due livelli si
  confrontano solo sulle schede presenti in entrambi, con due indici:
  - l'informazione mutua normalizzata (Danon et al. 2005): 0 se i gruppi di un livello non dicono nulla di quelli
    dell'altro, 1 se coincidono;
  - l'indice di Rand corretto per il caso (Hubert, Arabie 1985): 0 come per gruppi casuali, 1 se coincidono,
    negativo se si accordano meno del caso.

  Per i gruppi più grandi di ogni livello (almeno tre schede in comune con l'altro) si dice in quanti gruppi
  dell'altro livello si dividono i loro membri, per esempio una famiglia divisa tra più fazioni. Le frasi usano soglie
  indicative (0,7 e 0,3 per l'informazione mutua, 0,5 e 0,1 per il Rand corretto) e hanno sempre i numeri accanto.
  Con molti gruppi piccoli l'informazione mutua sale anche per caso (Vinh, Epps, Bailey 2010), quindi la frase segue
  il più prudente dei due indici. Sotto le dieci schede in comune il confronto si dà, ma si
  dice che non si legge. Un livello con più di 30.000 legami (di solito la co-presenza di un ambito grande) non si
  divide qui: costerebbe secondi, e i suoi gruppi sono già quelli del grafo di Esplora.

## Deduzioni (REQ-ARR-19)

Si applicano solo se si chiedono, e partono solo da relazioni non dedotte, quindi non c'è nessuna catena:

| Regola | Premesse | Produce |
|---|---|---|
| `fratelli-per-genitore-comune` | A figlio di P, B figlio di P | A fratello o sorella di B |
| `affinita-per-matrimonio` | A coniuge di B; B figlio di P o fratello di S | A affine di P (o di S) |

- **Certezza:** la più bassa delle premesse.
- **Prove:** le premesse (`f…` fattoidi, `w…` dati di Wikidata).
- **Quando non si deduce:**
  - se tra le due schede c'è già una parentela;
  - per le schede con più di 20 figli o coniugi, che si contano a parte: più probabilmente sono più persone in una
    scheda sola che una famiglia così numerosa.
- **Che cosa non fanno:** le deduzioni non si salvano. Si calcolano a ogni analisi, sono inferenze dichiarate
  (regole `rfm.multilivello 0.1`) e si elencano, le prime 200, con il totale.

## Limiti

- **Applicabilità dei livelli:** le fonti non dichiarano ancora quali livelli le riguardano (REQ-ARR-18). Un livello
  senza legami può quindi essere non applicabile oppure senza relazioni trovate, e il portale lo dice accanto ai
  risultati.
- **Grafo di Esplora:** i livelli si accendono uno per uno e le misure del grafo seguono la somma pesata dei livelli
  accesi (REQ-ANA-15). Il peso di un livello conta le attestazioni, non le fonti indipendenti (REQ-RET-04).
- **Comunità:** i gruppi di Louvain dipendono dai legami raccolti. Un livello con pochi legami dà gruppi fragili, e
  due livelli con poche schede in comune non si confrontano davvero.
- **Periodo:** manca il periodo di validità dei legami (REQ-RET-10). Una parentela conta nel periodo del documento
  che la attesta, non per tutta la vita.
- **Dati veri:** nei dati veri le relazioni sono ancora poche. Nella prova del 7 dicembre il modulo delle formule ne
  ha prodotte 89 su tre fonti (`docs/relazioni-dalle-fonti.md`). La co-presenza resta di gran lunga il livello più
  grande, e il riquadro lo segnala.

## Tempi (base sintetica grande, 18 dicembre 2026)

La base sintetica ha 43.000 schede, 497.000 menzioni e 100.000 passi.

| Prova | Prima volta | Dalla cache |
|---|---|---|
| solo co-presenza (530.000 legami), prima dell'ottimizzazione | 13,7 s | — |
| solo co-presenza, con il grafo della co-presenza usato com'è e l'aggregata contata dalle coppie | 5,4 s | 0,0 s |
| 40.000 relazioni sintetiche casuali, con deduzioni, senza co-presenza | 5,0 s | — |
| le stesse con la co-presenza di persone e luoghi (875.000 legami) | 12,9 s | — |

Le relazioni sintetiche sono casuali e producono molte più deduzioni di una base vera: le prove misurano i tempi, non
la qualità. Il risultato si conserva nella cache delle esplorazioni. La cache si rinnova quando cambiano fattoidi,
dati esterni, menzioni, schede o versioni.

## Codice e prove

- `rfm/multilivello.py`: strati, deduzioni e misure, senza Django.
- `apps/factoids/multilivello.py`: raccolta, revisione e aggiunta.
- `config/api.py`: le API.
- `apps/networks/livelli.py`: i livelli sopra la co-presenza in Esplora, la loro disponibilità e i passi di un legame.
- `frontend/src/comunita.ts`: le frasi sui gruppi a confronto.
- `frontend/src/components/`: `LivelliRelazioni.vue`, `ProposteCoda.vue` e `VoceProposta.vue` (revisione), `NuovaRelazione.vue`, `LivelliLegenda.vue`, `ProfiloLivelli.vue`.
- Prove: `tests/unit/test_multilivello.py`, `tests/integration/test_multilivello.py`, `tests/integration/test_livelli_esplora.py`, `frontend/tests/relazioni.test.ts`, `frontend/tests/comunita.test.ts`, `frontend/tests/viste.test.ts`, `frontend/tests/grafo.test.ts`.

## Riferimenti

I DOI sono verificati (vedi `docs/livelli-semantici.md`).

- Blondel V. D., Guillaume J.-L., Lambiotte R., Lefebvre E. (2008), Fast unfolding of communities in large
  networks, *Journal of Statistical Mechanics: Theory and Experiment* P10008,
  [doi:10.1088/1742-5468/2008/10/P10008](https://doi.org/10.1088/1742-5468/2008/10/P10008).
- Danon L., Díaz-Guilera A., Duch J., Arenas A. (2005), Comparing community structure identification, *Journal of
  Statistical Mechanics: Theory and Experiment* P09008,
  [doi:10.1088/1742-5468/2005/09/P09008](https://doi.org/10.1088/1742-5468/2005/09/P09008).
- Hubert L., Arabie P. (1985), Comparing partitions, *Journal of Classification* 2,
  [doi:10.1007/BF01908075](https://doi.org/10.1007/BF01908075).
- Vinh N. X., Epps J., Bailey J. (2010), Information theoretic measures for clusterings comparison: variants,
  properties, normalization and correction for chance, *Journal of Machine Learning Research* 11, 2837–2854 (senza
  DOI), [jmlr.org/papers/v11/vinh10a.html](https://jmlr.org/papers/v11/vinh10a.html).
- Battiston F., Nicosia V., Latora V. (2014), Structural measures for multiplex networks, *Physical Review E* 89,
  [doi:10.1103/PhysRevE.89.032804](https://doi.org/10.1103/PhysRevE.89.032804).
- Kivelä M. et al. (2014), Multilayer networks, *Journal of Complex Networks* 2,
  [doi:10.1093/comnet/cnu016](https://doi.org/10.1093/comnet/cnu016).
- Padgett J. F., Ansell C. K. (1993), Robust action and the rise of the Medici, 1400–1434, *American Journal of
  Sociology* 98, [doi:10.1086/230190](https://doi.org/10.1086/230190).
- Bradley J., Short H. (2005), Texts into databases: the evolving field of new-style prosopography, *Literary and
  Linguistic Computing* 20, [doi:10.1093/llc/fqi022](https://doi.org/10.1093/llc/fqi022).
