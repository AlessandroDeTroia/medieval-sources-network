# Esportare ciò che si vede

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota di progetto per REQ-ESP-06…09 (previsti).

## Perché

Chi usa una rete in un articolo, una tesi o una lezione deve poter dire esattamente che cosa ha visto: quali fonti, in
quale versione, con quali scelte, in quale giorno. Un'immagine senza questi dati non si può verificare né rifare. I
principi FAIR chiedono che i dati siano reperibili, accessibili, interoperabili e riutilizzabili, con metadati ricchi e
identificativi persistenti ([Wilkinson et al. 2016](https://doi.org/10.1038/sdata.2016.18)). I principi per la
citazione del software chiedono che lo strumento usato sia citato con la sua versione
([Smith, Katz, Niemeyer 2016](https://doi.org/10.7717/peerj-cs.86)).

## Che cosa si esporta

Un pulsante **Esporta** in ogni vista di Esplora (grafo, mappa, linea del tempo), in modalità base e avanzata, anche
senza account e nella versione statica. Propone tre cose.

1. **Immagine** (REQ-ESP-06): la vista com'è disegnata, con posizioni, colori, dimensioni, livelli accesi, legenda ed
   evidenziazioni. PNG ad alta risoluzione per le diapositive, SVG per la stampa e per chi vuole ritoccare.
2. **Scheda** (REQ-ESP-07): un PDF, o un PNG composto, con l'immagine e accanto:
   - la domanda (modalità base) o un titolo;
   - data e ora dell'esportazione;
   - nome del portale, versione del software (rilascio e commit) e indirizzo citabile della vista;
   - fonti ed edizioni usate, ciascuna con portale d'origine, versione importata e impronta;
   - filtri attivi: periodo, persone, livelli e pesi, soglie, modalità, vista comune o personale;
   - numero di nodi e legami, letture in parole, misure principali;
   - avvertenze: rete «secondo l'autore», menzioni inferite, co-presenza accesa, rete ridotta per il disegno;
   - licenze: dati derivati CC BY-NC-SA, software AGPL-3.0-or-later;
   - attribuzione: «Medieval Sources Network, opera di Alessandro De Troia (ORCID 0009-0004-0661-6516)»;
   - citazione suggerita.
3. **Pacchetto** (REQ-ESP-08): uno ZIP con immagini, scheda, dati della rete visibile (nodi, legami e misure in CSV,
   GraphML e GEXF), descrizione in JSON (combinazione, impronta, versioni) e un LEGGIMI con la citazione.

La **citazione** (REQ-ESP-09) si copia in testo, BibTeX, RIS o CSL-JSON. Esempio in testo:

> Medieval Sources Network (versione X.Y.Z, commit abc1234), rete «Chi sta al centro», Pseudo-Iamsilla, *Historia*
> (Textor, edizione importata il …), 1250–1266, persone nella stessa frase, <indirizzo della vista>, consultata il
> 7 dicembre 2026.

## Principi

- **Ciò che si vede è ciò che si esporta.** Nessun ricalcolo: la stessa disposizione, gli stessi colori, gli stessi
  numeri del pannello.
- **Riproducibile.** L'indirizzo citabile e l'impronta nella scheda riaprono la stessa vista; se nel frattempo le
  edizioni sono state aggiornate, il portale lo dice e offre la versione di allora o quella attuale.
- **Calcolato nel browser** quando possibile, così funziona anche nella versione statica senza server.
- **Onesto.** Le avvertenze della vista finiscono nella scheda; una rete ridotta per il disegno lo dichiara.

Prima dell'esportazione serve un numero di versione del portale che cambi a ogni rilascio. Oggi il pacchetto
dell'interfaccia dichiara 0.0.1: va legato ai rilasci e al commit.
