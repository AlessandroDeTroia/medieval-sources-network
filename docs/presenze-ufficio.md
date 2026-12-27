# Presenze d'ufficio

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-RET-13. Un notaio è in molti atti perché li scrive, un giudice perché vi presiede, il re perché li emana o
perché il documento si data dai suoi anni. In una rete di co-presenza finiscono al centro, anche se con le persone nominate
non avevano altro rapporto. Nei contratti agrari di Castelnau-Montratier nobili e notai sono stati tolti dalla rete per
questo ([Boulet et al. 2008](https://arxiv.org/abs/0801.0848)). Qui toglierli è una scelta di chi guarda, mai del portale.

## Che cosa fa Esplora

- **All'inizio non cambia nulla.** La rete comprende tutti.
- Nella **modalità base** c'è solo il filtro «+ senza presenze d'ufficio». Acceso, una riga nella lettura nomina chi è
  fuori e porta all'avanzata.
- Nella **modalità avanzata**, nella lettura di «Centro», «Chi è al centro per la sua funzione negli atti?» elenca le persone riconosciute, ognuna con i
  numeri che lo dicono, e mette a confronto la stessa rete con e senza di loro.
- «Togli dalla rete» fa ciò che fa il filtro. La scelta sta tra i filtri attivi,
  nell'indirizzo, nella citazione e nel foglio esportato; i nomi di chi manca si leggono sotto il grafo.
- Sempre nell'avanzata, ogni persona si può **tenere**. Una che le regole non riconoscono si può **togliere a mano**: con il comando acceso si
  sceglie nel grafo e si preme «Togli come presenza d'ufficio».
- Le persone scelte per la rete ego restano sempre.

Il confronto riguarda la rete intera, prima di ridurla ai nodi più legati: nodi, legami, densità, parti separate, chi resta
senza legami, i primi dieci per legami con il loro posto prima e dopo, chi entra tra i primi dieci. Il posto come ponte
viene dalla betweenness; nelle reti grandi è una stima su un campione di nodi, e lo si dice.

## Le regole

Si leggono solo le fonti non narrative, nel periodo e nella vista scelti. Una persona è riconosciuta per il primo di questi
motivi che vale:

| Motivo | Regola |
|---|---|
| **ruolo** | giudice, notaio o scrittore, cancelliere o datario in almeno 3 atti, e in almeno metà degli atti in cui ha un ruolo noto |
| **autore** | emana gli atti con le stesse due soglie, e compare in almeno un quarto dei documenti di un'edizione |
| **titolo** | imperatore, re, papa, giudice, notaio, cancelliere, protonotaro in almeno metà dei documenti che la nominano (minimo 3), e in almeno un quarto dei documenti di un'edizione |
| **frequenza** | compare in almeno metà dei documenti di un'edizione |

Le frequenze si misurano edizione per edizione, e solo dove almeno 20 documenti nominano persone. I ruoli vengono da
[titoli-e-ruoli.md](titoli-e-ruoli.md) e contano anche se nessuno li ha rivisti: riconoscono una funzione, non creano legami.

**Le soglie sono scelte del portale, non della letteratura.** Stanno in `backend/rfm/ufficio.py` e sono scritte nei filtri
di ogni rete calcolata senza presenze d'ufficio.

## Prove

Le regole sono state scritte guardando cinque edizioni, poi provate senza modifiche su altre nove. Le letture sono di
Claude, sui testi importati, **e vanno ripetute da uno storico**. Sigle come in Mezzogiorno medievale.

| Edizione | Riconosciute | Con → senza (legami) |
|---|---|---|
| st30 | Henricus Romanorum (titolo «re» in 108 documenti su 124; nominato in 124 su 303), Procopii de Matera (notaio) | 8.718 → 8.146 |
| dg01 | Roberto de Baro (cancelliere o datario in 8 atti su 8) | 5.903 → 5.821 |
| cd91 | Johannes Comite (notaio) | 4.342 → 4.317 |
| ra29 | Raynaldo Cugnecto (giudice; in 37 documenti su 106) | 1.549 → 1.422 |
| cd82 | Robbertus Faramonis e Iohanne de Kurico (giudici), Laurentium, Philippus e Armannum Dragonarie (notai) | 10.122 → 9.207 |

In cd82 escono il primo e il quarto per numero di legami. In st30 il primo aveva 543 legami, il secondo 221.

Nelle nove di controllo (cd45, cd83, cd32, cd53, cd62, ca01, cd23, st42, dg11) ne riconosce sei, tutte plausibili, in tre
edizioni; nelle altre sei nessuna. Mancano di sicuro Egidius de Pusano, notaio nel 18% dei documenti di ca01, sotto la
soglia, e i sovrani divisi tra più schede: Carlo I d'Angiò in cd53 e dg11, Enrico in st42. Per questi c'è la scelta a mano.

## Limiti

- **I ruoli letti sono circa un terzo di quelli presenti.** Chi manca dall'elenco può essere comunque lì per ufficio.
- **Schede divise**: un sovrano ripartito su più schede non raggiunge le soglie. Vanno prima unite in Revisione.
- **Schede che uniscono omonimi**: un «Pietro» che raccoglie più persone può essere riconosciuto per errore.
- **Esce la persona, non la funzione.** Chi è notaio in un atto e venditore in un altro scompare da entrambi, e da tutte le
  fonti scelte, cronache comprese. Se i suoi affari contano, va tenuto.
- Conti, vescovi e abati non si riconoscono dal titolo, perché compaiono negli atti anche per altro. Un signore che emana
  gran parte degli atti di un'edizione si riconosce come autore.
- Cambiando periodo o fonti cambia chi è riconosciuto. Una rete già calcolata conserva i numeri delle persone tolte.
- La rete senza di loro non è più vera dell'altra: risponde a una domanda diversa.

## Dove sta nel codice

Regole in `backend/rfm/ufficio.py`; lettura dei dati, filtro e confronto in `backend/apps/networks/ufficio.py`;
`GET /api/esplora/?ufficio=senza&ufficio_tieni=…&ufficio_togli=…` e `GET /api/esplora/ufficio/`, con gli stessi parametri.
Interfaccia in `frontend/src/components/PresenzeUfficio.vue`. Prove: `tests/unit/test_ufficio.py`,
`tests/integration/test_ufficio.py`, `frontend/tests/presenze-ufficio.test.ts`.
