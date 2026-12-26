# Relazioni, livelli semantici e Wikidata

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota di progetto per i requisiti REQ-ARR-17…21, REQ-VAL-G7, REQ-ANA-15…17, REQ-UI-11, REQ-CMP-12 (lo stato di ciascuno è in `docs/requisiti.yml`).

## Perché i livelli

Oggi le reti del portale sono quasi tutte di **co-presenza** (stessa frase, paragrafo, atto). Dicono che due persone
compaiono insieme, non che rapporto hanno. Le fonti però dichiarano spesso il rapporto: «filius», «uxor»,
«fidelis noster», «iustitiarius», un pagamento, una concessione. Distinguere i tipi di legame è il punto da cui
parte la lettura del potere. Padgett e Ansell (1993) spiegano l'ascesa dei Medici proprio confrontando le reti
matrimoniali con quelle economiche: chi sta al centro su un livello può essere assente sull'altro, e la differenza
è il dato storico.

Il modello resta quello dei **fattoidi** (Bradley, Short 2005): ogni relazione è un'asserzione di una fonte, con passo,
provenienza e certezza. Un livello raggruppa i tipi di relazione del vocabolario gerarchico (REQ-MOD-05, `gerarchia-relazioni.md`). Tra i
livelli previsti ci sono parentela e matrimonio, politico-istituzionale, feudale e di dipendenza, economico e
patrimoniale, ecclesiastico, militare, giudiziario e conflittuale, corrispondenza; dalle cronache vengono influenza e
comunicazione ([relazioni-dalle-cronache.md](relazioni-dalle-cronache.md)). La **co-presenza** resta un
livello a sé, mai confuso con gli altri.

## Rete a più livelli

Una rete con più tipi di legame tra gli stessi nodi è una rete **multiplex**, caso particolare delle reti multilivello
(Kivelä et al. 2014). Se ne ricavano:

- misure per livello e sull'aggregato;
- la **sovrapposizione** dei legami tra livelli;
- il **coefficiente di partecipazione** di un nodo ai livelli (Battiston, Nicosia, Latora 2014), che separa chi
  agisce su un solo piano da chi tiene insieme più piani.

Per mostrarle servono (scelte del 6 dicembre):

- livelli sovrapposti sullo stesso grafo, ciascuno da accendere o spegnere, con misure, colori e dimensioni di nodi e
  archi ricalcolati sui livelli accesi e la disposizione dei nodi che resta ferma;
- un colore e un tratto per ogni livello;
- livelli uguali per tutte le fonti, con l'indicazione esplicita di quando un livello non si applica a una fonte.

Le domande che i livelli devono permettere di fare sono raccolte in `docs/domande-reti-storiche.md`.

MuxViz (De Domenico, Porter, Arenas 2014) è il riferimento per questi strumenti.

## Arricchimento delle relazioni

Il modulo (REQ-ARR-17…19) lavora in tre passi.

1. Legge le relazioni già dichiarate dalla fonte.
2. Riconosce le formule del testo e i ruoli.
3. Applica regole brevi e dichiarate: inversi, simmetrie, fratelli per genitore comune, affinità per matrimonio.

Tutto ciò che produce è un'inferenza (REQ-ARR-03). Ogni inferenza ha:

- la regola e la sua versione;
- una certezza mai superiore a quella delle premesse;
- la catena delle prove.

Le contraddizioni diventano anomalie, per esempio un ciclo genealogico o un padre più giovane del figlio.

## Wikidata

Wikidata è una base di conoscenza aperta, con dati in CC0, curata collettivamente (Vrandečić, Krötzsch 2014). Il
portale già la usa per le coordinate (modulo `geo-wikidata`). Il nuovo modulo (REQ-ARR-20) legge, per le schede con
un identificativo Wikidata:

- date di nascita e morte;
- floruit;
- cariche con inizio e fine;
- eventi e battaglie;
- parentele.

Per ogni dato conserva precisione, calendario e revisione letta.

Con questi dati il modulo fa tre cose:

- **linea del tempo nella scheda** (REQ-UI-11): le date esterne accanto alle menzioni datate delle fonti, con
  provenienza distinta;
- **controlli di coerenza** (REQ-VAL-G7): una menzione dopo la morte, o una carica fuori dal periodo, è un'anomalia.
  Spesso l'errore è un'identificazione sbagliata nella marcatura, non la fonte;
- **suggerimenti** (REQ-ARR-21): ciò che Wikidata ha e la base no diventa una proposta per l'amministratore.

Wikidata non è una fonte primaria. Le sue date per il XIII secolo sono spesso approssimate o contese. Per questo i suoi
dati restano sempre distinti da quelli delle fonti e non sostituiscono mai una marcatura.

Limite attuale: nei registri angioini quasi nessuna persona ha un identificativo Wikidata (0,04% nella demo). Il
modulo servirà soprattutto per le cronache (Pseudo-Iamsilla, Saba Malaspina) e per le figure maggiori. Le altre
persone ne beneficeranno solo dopo la riconciliazione degli identificativi.

## Ordine di lavoro proposto

Nei dati attuali le fonti non dichiarano relazioni marcate: nella base della demo, con Pseudo-Iamsilla, Registri
angioini IV e Saba Malaspina, i fattoidi di relazione sono zero. Un'Esplora a livelli costruita oggi non avrebbe
nulla da mostrare oltre la co-presenza. L'ordine è quindi:

1. **Progetto di Esplora a livelli**, solo come discussione e bozza: che cosa l'utente deve vedere e chiedere
   (REQ-ANA-15…17, REQ-CMP-12). Ne escono i dati che il modulo deve produrre, per esempio direzione, periodo,
   granularità dei livelli e certezza.
2. **Vocabolario dei tipi con livello** (REQ-ARR-18) e **modulo delle relazioni**: prima le formule del testo, poi le
   regole di inferenza (REQ-ARR-17, REQ-ARR-19). Si prova su una base temporanea, misurando quante relazioni trova
   e quante ne conferma uno studioso su un campione.
   *Avviato il 7 dicembre 2026:* vocabolario con livelli e modulo delle formule versione 0.2
   (`docs/relazioni-dalle-fonti.md`). *25 dicembre 2026:* relazioni marcate dalla fonte, gruppi, fedeltà e copertura misurata; possesso e presenza nei luoghi.
3. **Esplora a livelli** (REQ-ANA-15…17, REQ-RET-02) sui dati del passo 2.
   *Avviato il 18 dicembre 2026:* raccolta per livello, revisione e aggiunta a mano delle relazioni, misure per livello
   e tra livelli nel riquadro «Livelli» di Esplora, deduzioni di parentela (`docs/relazioni-multilivello.md`).
   *19 dicembre 2026:* livelli da accendere e spegnere sullo stesso grafo, con pesi, misure ricalcolate, avvertenza
   sulla co-presenza, profilo per livello, dettaglio del legame e disposizione ferma (REQ-ANA-15, REQ-ANA-17;
   `docs/esplora-interfaccia.md`).
4. **Modulo Wikidata**, linea del tempo, controlli e suggerimenti (REQ-ARR-20, REQ-UI-11, REQ-VAL-G7, REQ-ARR-21).
   È indipendente dagli altri passi e può procedere in parallelo.
   *Avviato il 7 dicembre 2026:* versione 0.1 (`docs/wikidata.md`).

## Riferimenti

I DOI sono verificati. I testi non sono stati riletti per intero per questa nota: servono da orientamento di metodo.

- Battiston F., Nicosia V., Latora V. (2014), Structural measures for multiplex networks, *Physical Review E* 89,
  [doi:10.1103/PhysRevE.89.032804](https://doi.org/10.1103/PhysRevE.89.032804).
- Bradley J., Short H. (2005), Texts into databases: the evolving field of new-style prosopography, *Literary and
  Linguistic Computing* 20, [doi:10.1093/llc/fqi022](https://doi.org/10.1093/llc/fqi022).
- De Domenico M., Porter M. A., Arenas A. (2014), MuxViz: a tool for multilayer analysis and visualization of
  networks, *Journal of Complex Networks*, [doi:10.1093/comnet/cnu038](https://doi.org/10.1093/comnet/cnu038).
- Kivelä M. et al. (2014), Multilayer networks, *Journal of Complex Networks* 2,
  [doi:10.1093/comnet/cnu016](https://doi.org/10.1093/comnet/cnu016).
- Padgett J. F., Ansell C. K. (1993), Robust action and the rise of the Medici, 1400–1434, *American Journal of
  Sociology* 98, [doi:10.1086/230190](https://doi.org/10.1086/230190).
- Vrandečić D., Krötzsch M. (2014), Wikidata: a free collaborative knowledgebase, *Communications of the ACM* 57,
  [doi:10.1145/2629489](https://doi.org/10.1145/2629489).
