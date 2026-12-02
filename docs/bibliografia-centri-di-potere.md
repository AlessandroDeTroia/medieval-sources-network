# Reti di potere oggi: cosa serve ai registri medievali

Bibliografia di metodo per REQ-ANA-12, letta il 2 dicembre 2026. Medieval Sources Network è opera di Alessandro De Troia (alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516).

La letteratura investigativa e giuridica recente serve al portale soprattutto per ciò che dice delle fonti, più che per formule nuove. Le reti criminali e di corruzione si ricostruiscono da documenti prodotti da un'istituzione per i propri scopi: intercettazioni, sentenze, ordinanze, registri societari. Questi documenti decidono chi compare, con quale legame e dove finisce la rete, esattamente come la cancelleria angioina decide chi entra nei registri. Gli strumenti che questa letteratura ha messo a punto per convivere con quel vizio d'origine sono quasi tutti trasferibili. Lo sono meno i modelli generativi e le simulazioni di smantellamento.

## La fonte istituzionale come problema

### Confini, lacune e semi dell'indagine

La rassegna più completa sulle reti ricostruite da atti giudiziari e di polizia, 72 studi, trova che il problema più segnalato sono i dati mancanti (46 studi), seguito dalla validità (41) e dai confini della rete (17) ([Bright, Brewer e Morselli 2021](https://doi.org/10.1016/j.socnet.2021.01.006)). Le lacune non sono casuali: mancano soprattutto gli attori periferici, e chi appare centrale può esserlo solo perché gli inquirenti ne sapevano di più. Il confine della rete lo fissa il fascicolo, non il gruppo. Lo stesso vale per un registro di cancelleria, che conserva ciò che passava per l'ufficio del re.

Le soluzioni proposte sono concrete:
- dichiarare il confine e la sua origine;
- distinguere confini «realisti», quelli percepiti dai membri, da quelli «nominalisti», fissati dal ricercatore;
- definire i legami con una tipologia esplicita;
- riportare centralità normalizzate, per confrontare reti diverse;
- confrontare la centralità dei «semi» dell'indagine, le persone da cui il fascicolo è partito, con quella degli altri.

Su quest'ultimo punto c'è un'avvertenza: il 79% degli studi usa la centralità come misura principale, e il 37% di questi come unica misura. È proprio la scelta più esposta al punto di vista di chi ha prodotto la fonte.

### Nomi, alias e centralità sottostimata

Gli errori di identità hanno un effetto preciso. Alias, omonimie e trascrizioni sbagliate dividono i contatti di una persona tra più identità, e ne sottostimano la centralità ([Bright, Brewer e Morselli 2021](https://doi.org/10.1016/j.socnet.2021.01.006)). Per le fonti medievali è il caso delle varianti di nome: le chiavi `brun` e `brunon` per lo stesso Bruno, o le persone marcate solo con `@key` nei registri angioini. Il portale ha già il controllo dei duplicati candidati. Questa letteratura suggerisce di misurare anche quanto cambia la classifica delle centralità quando le varianti vengono fuse.

## Eventi, ruoli e recidivi

### Ogni atto è una cricca

Lo studio comparativo su trent'anni di scandali di corruzione politica rappresenta ogni scandalo come una cricca: tutti i coinvolti sono legati tra loro ([Martins et al. 2022](https://doi.org/10.1038/s41598-022-10909-2)). È la stessa costruzione della rete per documento del portale. I dati riguardano 437 scandali e 2753 persone in Spagna, 65 scandali e 404 persone in Brasile.

La rete non cresce per accumulo uniforme. Cresce per coalescenza: pochi «recidivi», persone coinvolte in più di uno scandalo, saldano blocchi prima separati in una componente gigante. I recidivi crescono in modo lineare con il numero di persone, con tassi di 0,090 in Spagna e 0,142 in Brasile. Nel modello generativo degli autori, la componente gigante compare in modo brusco sopra un tasso critico di circa 0,065.

Lo studio ha limiti dichiarati: essere nominati in uno scandalo non equivale a una condanna, i paesi sono solo due, e il modello sottostima i gradi osservati.

Il trasferimento ai registri angioini è diretto e illumina un risultato già ottenuto. Nel volume IV la rete delle persone è un insieme di cricche documentarie senza legami tra atti. Nella logica di Martins e colleghi è il regime con un tasso di ricorrenza vicino a zero. Lì la frammentazione dice più sull'identificazione delle persone, assente nella marcatura attuale, che sulla società angioina.

### Ruoli come archi tipizzati

Sul caso Veracruz (2010-2016) l'analisi di 354 società fantasma e 356 persone tratta i ruoli come tipi di arco, non come attributi della persona ([Luna-Pla e Nicolás-Carlock 2020](https://doi.org/10.1007/s41109-020-00258-2)). I ruoli sono cinque: socio, rappresentante legale, amministratore, commissario, notaio. Così chi ha più ruoli in più società resta una sola persona.

Ogni strato preso da solo è povero di legami; uniti, formano una sola rete connessa. L'unico indicatore che gli autori giudicano informativo è il numero di coppie unite da più di un legame, che varia molto negli anni di massima creazione di società. Le misure classiche (diametro, cammino medio, grado) restano invece inconcludenti.

Per la cancelleria i ruoli sono quelli del formulario: destinatario, beneficiario, ufficiale esecutore, notaio, teste, giustiziere. La lezione è doppia:
- i ruoli vanno registrati sugli archi, il che prepara le reti multistrato del catalogo;
- le coppie legate da più ruoli in più atti sono un indicatore di clientela da provare.

Gli autori avvertono che si tratta di un solo caso: gli indicatori vanno verificati altrove.

## Misure e interventi

### Quale centralità per il potere

Le centralità non concordano, e la discordanza dipende dal tipo di nodo. Sulla rete dei Panama Papers (559.433 nodi tra società offshore, intermediari e funzionari), il confronto con correlazioni di rango di Spearman dà risultati divergenti ([Kejriwal 2021](https://doi.org/10.1371/journal.pone.0248573)):
- la centralità d'informazione è spesso correlata in modo negativo con le altre;
- closeness e betweenness di flusso concordano per gli intermediari e discordano per gli altri;
- alcune tendenze si invertono dentro le classi (paradosso di Simpson).

La betweenness è la misura più coerente tra i confronti. L'autore ne trae cautele operative:
- controllare la classe del nodo prima di concludere;
- usare più misure e aspettarsi che divergano;
- leggere la centralità come classifica più che come distanza assoluta.

Nel portale, che mette nella stessa rete persone, luoghi e gruppi, questo significa calcolare le classifiche dentro ciascun tipo di nodo e affiancare il τ di Kendall già usato per la robustezza.

### Smantellamento simulato

Le simulazioni di rimozione confermano il primato della betweenness come misura dei ponti ([Cavallaro et al. 2020](https://doi.org/10.1371/journal.pone.0236476)). Lo studio ricostruisce due reti della mafia dei Nebrodi da un'ordinanza del Tribunale di Messina del 2007: incontri, 101 nodi; telefonate, 100 nodi. Togliere il 5% dei nodi con betweenness più alta riduce la componente principale fino al 70%. La centralità di Katz è la meno efficace. Pesare gli archi cambia poco, perché pochi legami portano quasi tutto il peso. Arresti uno alla volta e retate a blocchi non danno differenze significative, che gli autori attribuiscono alla natura statica dei dati.

Per il portale la simulazione di rimozione è un controfattuale storiografico. Chiede quanto la tenuta di una rete documentaria dipenda da pochi nodi: nel volume IV, per esempio, Napoli ha betweenness 0,38 tra i luoghi. È la prova che più direttamente traduce in misura l'idea di centro di potere.

### Resilienza e soglie nei modelli

I modelli teorici di resilienza sono la parte meno trasferibile. Un modello di gioco evolutivo su agenti con ruoli complementari mostra isteresi ([van Elteren, Vasconcelos e Lees 2024](https://doi.org/10.1038/s41598-024-68445-0)): un'organizzazione già formata resiste fino a costi più alti di quelli che ne impedirebbero la nascita. La densità dei legami ne aumenta la robustezza, mentre l'assortatività dei ruoli la riduce. Gli stessi autori dichiarano però i limiti:
- nessuna rete empirica per calibrare o validare il modello;
- grafi sintetici ad anello di 150 agenti;
- agenti omogenei, senza gerarchia né fiducia;
- nessuna componente per i dati mancanti.

Va tenuto come cornice concettuale per discutere la persistenza delle clientele, non come strumento di misura.

## Cosa resta aperto

Restano tre punti scoperti.
- La letteratura criminologica ragiona su fonti prodotte per colpire i membri della rete; quelle di cancelleria sono prodotte da chi la governava. Il vizio di selezione è simile, l'intenzione opposta. Nessuno degli studi letti verifica le proprie misure su archivi amministrativi di lungo periodo.
- Il problema dell'identità delle persone, centrale per i registri angioini, è trattato solo come fonte d'errore e non con metodi di riconciliazione.
- La rassegna più recente sullo stato dell'analisi delle reti criminali ([von Lampe 2026](https://doi.org/10.1080/17440572.2026.2617567), non letto per intero) e la sintesi sulle strategie di smantellamento ([Jones, Bright e Whelan 2026](https://doi.org/10.21428/cb6ab371.39254b45), non letto per intero) potrebbero colmare in parte questi vuoti, ma non è stato possibile leggerle.

Per la sezione didattica del portale (REQ-UI-10), lo studio sulle ragioni per cui gli analisti di polizia usano poco l'analisi delle reti ([Robertson et al. 2025](https://doi.org/10.1080/15614263.2025.2574317), non letto per intero) è il riferimento più vicino. Di esso è nota solo la scheda bibliografica.

## Proposte per il portale

Sette proposte, in ordine di costo crescente:

1. **Confine dichiarato.** Ogni rete salvata dichiara il proprio confine (edizione, volume, periodo, chi ha prodotto la fonte) e riporta centralità normalizzate (Bright, Brewer e Morselli 2021).
2. **Tasso di ricorrenza.** Un indicatore della quota di persone presenti in più di un documento, con un confronto rispetto alla soglia di coalescenza; dice se la frammentazione è sociale o documentaria (Martins et al. 2022).
3. **Classifiche per tipo di nodo.** Classifiche separate per persone, luoghi e gruppi, con correlazione di rango tra misure e controllo del paradosso di Simpson (Kejriwal 2021).
4. **Semi della fonte.** Il confronto tra la centralità di chi la fonte mette al centro per costruzione (il re, gli ufficiali emittenti, i destinatari dei mandati) e quella degli altri (Bright, Brewer e Morselli 2021).
5. **Varianti di nome.** Una misura di quanto la fusione delle varianti cambia la classifica delle centralità (Bright, Brewer e Morselli 2021).
6. **Ruoli come archi.** I ruoli del formulario come archi tipizzati, con l'indicatore delle coppie legate da più ruoli (Luna-Pla e Nicolás-Carlock 2020).
7. **Rimozione simulata.** Una simulazione di rimozione per betweenness, letta come misura di dipendenza della rete da pochi centri (Cavallaro et al. 2020).

## Schede di lettura

### Bright, Brewer e Morselli 2021

[Bright, Brewer e Morselli 2021](https://doi.org/10.1016/j.socnet.2021.01.006), *Social Networks* 66, 50-64; ristampato nel 2022 come [Bright, Brewer e Morselli 2022](https://doi.org/10.1016/j.socnet.2022.01.008).

- **Tipo e dati.** Rassegna sistematica: 72 studi, ricerca dell'aprile 2019. Fonti: atti d'indagine (20), fascicoli dei tribunali (17), archivi di autori di reato (13), fascicoli dell'accusa (7), rapporti d'intelligence (5), commissioni d'inchiesta (2), fonti miste (8).
- **Risultati.** Problemi segnalati: dati mancanti 46, validità 41, confini 17, generalizzabilità 16, definizione dei legami 6, etica 5; 18 studi non ne segnalano nessuno.
- **Limiti.** Copre la letteratura fino al 2019; i conteggi degli studi non tornano in un punto del testo (72 o 75).
- **Cosa ci serve.** Confine dichiarato, legami tipizzati, confronto con i semi, triangolazione delle fonti, effetto degli alias sulla centralità, centralità normalizzate.

### Martins et al. 2022

[Martins et al. 2022](https://doi.org/10.1038/s41598-022-10909-2), *Scientific Reports* 12.

- **Dati.** Spagna: 437 scandali, 1989-2018, 2753 persone. Brasile: 65 scandali, 1987-2014, 404 persone. Fonti giornalistiche.
- **Metodo.** Una cricca per scandalo; reti cumulative per anno; comunità con Infomap; un modello generativo con scandali di dimensione esponenziale (circa 7 persone) e un tasso di recidiva α.
- **Risultati.** Clustering 0,91 e 0,93; assortatività 0,74 e 0,53; recidivi 0,090 e 0,142 per persona; coalescenza della componente gigante (Spagna 2011-2012, Brasile 2004-2005); soglia del modello α ≈ 0,065.
- **Limiti.** Nominare non è condannare; due soli paesi; il modello sottostima i gradi; i controlli di robustezza sono solo nel materiale supplementare.
- **Cosa ci serve.** Tasso di ricorrenza, soglia di coalescenza, rimozione casuale di documenti come prova di robustezza.

### Luna-Pla e Nicolás-Carlock 2020

[Luna-Pla e Nicolás-Carlock 2020](https://doi.org/10.1007/s41109-020-00258-2), *Applied Network Science* 5.

- **Dati.** Caso Veracruz: 354 società e 356 persone, da fonti ufficiali ottenute con la legge sulla trasparenza; dati anonimizzati.
- **Metodo.** Rete bipartita a più strati; cinque ruoli come archi; analisi per anno di creazione delle società (2008-2014).
- **Risultati.** Strati poco densi; rete connessa solo se unita; l'indicatore informativo è il numero di coppie legate più volte.
- **Limiti.** Un solo caso; associazione, non causalità; enti appaltanti esclusi.
- **Cosa ci serve.** Ruoli sugli archi, strati per ruolo, coppie multi-ruolo come indicatore.

### Kejriwal 2021

[Kejriwal 2021](https://doi.org/10.1371/journal.pone.0248573), *PLOS ONE* 16.

- **Dati.** Offshore Leaks dell'ICIJ: 559.433 nodi e 657.489 archi; società offshore, intermediari e funzionari.
- **Metodo.** Cinque centralità (grado, informazione, closeness, betweenness, betweenness di flusso); correlazioni di Spearman per classe; controllo del paradosso di Simpson; confronto tra 76 giurisdizioni.
- **Risultati.** Gli intermediari sono di norma più centrali; la betweenness massima appartiene però a un funzionario (0,320); la centralità d'informazione va spesso in senso opposto; segni invertiti dentro le classi.
- **Limiti.** Grafo non orientato e senza etichette; betweenness approssimata; rete molto frammentata.
- **Cosa ci serve.** Classifiche per tipo di nodo, più misure affiancate, correlazioni di rango.

### Cavallaro et al. 2020

[Cavallaro et al. 2020](https://doi.org/10.1371/journal.pone.0236476), *PLOS ONE* 15.

- **Dati.** Ordinanza del Tribunale di Messina del 14 marzo 2007 (operazione «Montagna», 2003-2007). Rete degli incontri: 101 nodi, 256 archi. Rete delle telefonate: 100 nodi, 124 archi. 47 nodi in comune.
- **Metodo.** Grado, betweenness, Katz, Collective Influence; rimozione sequenziale e a blocchi di cinque nodi; danno misurato sulla componente principale.
- **Risultati.** Betweenness la più efficace, Katz la meno; togliere il 5% dei nodi riduce la componente principale fino al 70%; pesi poco rilevanti.
- **Limiti.** Dati statici; intercettazioni limitate per legge; i capi evitano il telefono; un solo procedimento.
- **Cosa ci serve.** Rimozione simulata come misura di dipendenza da pochi nodi; confronto tra reti pesate e non pesate.

### van Elteren, Vasconcelos e Lees 2024

[van Elteren, Vasconcelos e Lees 2024](https://doi.org/10.1038/s41598-024-68445-0), *Scientific Reports* 14; letto nella versione arXiv 2403.03720.

- **Metodo.** Gioco evolutivo su una rete; ruoli complementari; costo e beneficio dell'agire criminale; errore decisionale.
- **Risultati.** Isteresi; soglia critica del rapporto costo/beneficio pari a 1/2^(R−1) con R ruoli; la densità dei legami aumenta la robustezza, l'assortatività dei ruoli la diminuisce.
- **Limiti.** Nessuna rete empirica; grafi sintetici; agenti omogenei; nessun dato mancante.
- **Cosa ci serve.** Solo come cornice concettuale sulla persistenza delle clientele.

### Da leggere per intero

- [von Lampe 2026](https://doi.org/10.1080/17440572.2026.2617567) (non letto per intero), *Global Crime*: rassegna sullo stato dell'analisi delle reti nel crimine organizzato.
- [Jones, Bright e Whelan 2026](https://doi.org/10.21428/cb6ab371.39254b45) (non letto per intero), CrimRxiv: sintesi sulle strategie di smantellamento.
- [Robertson et al. 2025](https://doi.org/10.1080/15614263.2025.2574317) (non letto per intero), *Police Practice and Research*: uso e mancato uso dell'analisi delle reti tra gli analisti; preprint su CrimRxiv.
- Il corso del Basel Institute on Governance, *Social network analysis in combating organised crime and trafficking*: non consultato.

Coverage: salvo dove indicato, gli articoli sono stati letti attraverso un riassunto automatico del testo integrale, non nel testo stesso; un numero va controllato sull'articolo prima di riusarlo. Il materiale supplementare di Martins et al. 2022 e le appendici di van Elteren et al. 2024 non erano compresi.
