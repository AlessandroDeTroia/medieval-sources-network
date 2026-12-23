# Più persone in una scheda sola, e quanto cambia la rete dopo una correzione

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). REQ-VAL-22, 23 dicembre 2026.

Due omonimi nella stessa scheda fanno una persona che non è esistita, con i legami di entrambi: spesso un falso ponte
tra due ambienti. Nel fondo di Castelnau-Montratier un «Arnaud Escairac» attestato dal 1333 al 1481 è per forza più di
una persona, e gli autori avvertono che le centralità sono molto sensibili a questi errori
([Rossi, Villa-Vialaneix, Hautefeuille 2014](https://core.ac.uk/download/50533644.pdf)). L'errore opposto, una persona
divisa in più schede, è in [abbinamento.md](abbinamento.md).

## Che cosa cerca il controllo

Fa parte dei controlli dell'intera base. Segnala una persona in due casi:

| Regola | Che cosa vuol dire | Gravità |
|---|---|---|
| `arco_oltre_una_vita` | tra la prima e l'ultima attestazione passano più di 70 anni | media |
| `attestazioni_separate` | le attestazioni formano gruppi lontani negli anni e senza un luogo o una persona in comune | bassa |

- **Arco.** Una datazione larga si legge a favore della scheda: conta la distanza più piccola possibile. I gruppi si
  ottengono tagliando dove il vuoto di anni è più lungo. Se nessun vuoto supera 15 anni la scheda si segnala, ma non si
  propone dove dividerla.
- **Gruppi separati.** Due documenti stanno insieme se distano al più 15 anni, o se citano accanto alla scheda una stessa
  persona o uno stesso luogo. Ogni gruppo deve tenersi da sé, con almeno due documenti legati da una persona o un luogo:
  un documento isolato non prova nulla.
- **Che cosa non lega.** Chi compare in più del 5% dei documenti di una fonte (il re in un registro), e il luogo scritto
  dentro il nome: «Riccardus de Barulo» cita Barletta in ogni documento, qualunque Riccardo sia.
- **Che cosa non conta.** Documenti senza data propria, menzioni di un defunto («quondam», «olim»), menzioni fuori dalla
  vita nota da un archivio esterno (hanno i loro controlli, REQ-VAL-G7), menzioni rifiutate o rinviate, schede escluse.
- **Data sospetta.** Se un solo documento separa almeno tre schede, è più facile che sia sbagliata la sua data. L'anomalia
  lo dice, nomina il documento e scende a gravità bassa: conviene controllare la data prima di dividere.

70 e 15 anni sono gli stessi valori del controllo delle schede doppie; 5% e tre schede sono scelte dichiarate, non
misurate. Il controllo si limita al solo arco, o si spegne, nel pannello «Moduli» (*abbinamento-persone*, «Più persone
in una scheda sola»).

## Dividere

L'anomalia mostra i gruppi con anni, persone e luoghi citati accanto e i primi documenti da aprire. Un amministratore
sceglie «Dividi», con la motivazione:

- il gruppo con più menzioni resta sulla scheda, con gli identificativi e i dati degli archivi esterni: se sono
  dell'altra persona vanno spostati a mano;
- ogni altro gruppo va a una scheda sua. Se è fatto di una variante unita per errore, si annulla quell'unione; altrimenti
  nasce una scheda con lo stesso nome e gli anni, per esempio «Iohannes Citus (1152–1163)»;
- le relazioni lette negli stessi passi seguono le menzioni; i documenti isolati e quelli senza data restano;
- se le attestazioni sono cambiate dall'ultimo controllo la divisione si rifiuta: si divide solo ciò che si è visto;
- la divisione resta dopo una rilettura della fonte e passa alle versioni nuove. Nessun confronto ripropone di unire le
  schede divise, nemmeno l'unione automatica;
- cambiando decisione le schede tornano una sola.

«Dividi» si decide una scheda alla volta, non in blocco. Se i gruppi non sono quelli giusti, le citazioni si correggono
una per una dal Lettore.

## Quanto cambia la rete

Dopo «Unire» o «Dividi», la riga dell'anomalia offre «Quanto cambia la rete». Il confronto è tra la rete di oggi e la
stessa rete senza quella sola correzione: co-presenza nella stessa frase, nelle fonti che citano le schede (al più le
cinque che le citano di più). Se le schede vengono da menzioni riconosciute in automatico la rete le comprende, e lo dice.

- **Centralità.** Legami e posto in classifica, per numero di legami e come intermediario (betweenness, Freeman 1977),
  prima e dopo; poi le altre schede tra le prime cinquanta che cambiano più posti. Oltre mille schede la betweenness è una
  stima (Brandes e Pich 2007) con **gli stessi punti di partenza** nelle due reti: con punti diversi si vedrebbe la
  differenza dei campioni.
- **Comunità.** L'algoritmo di Louvain dà risultati un po' diversi a ogni avvio, quindi una partizione prima e una dopo
  non bastano. Si fanno cinque avvii per ciascuna rete e si confrontano con l'indice di Rand corretto (Hubert e Arabie
  1985): i gruppi «cambiano» se prima e dopo si somigliano meno (oltre 0,05) di quanto si somiglino tra loro quelli di
  prima.

La risposta dell'API (`GET /api/anomalie/<id>/effetto-rete/`) contiene anche il tau di Kendall e la quota dei primi dieci
che restano.

## Prova su edizioni vere

Diciannove edizioni in una base temporanea: diciotto di Mezzogiorno medievale (Codice diplomatico barese e pugliese,
Registri angioini IV e XXXVIII, regesti di Montevergine e altre) e lo Pseudo Iamsilla.

| | |
|---|---:|
| Persone | 42.853 |
| Schede oltre una vita | 93 |
| Schede con gruppi separati | 2 |
| di cui con un documento dalla data sospetta | 57 |
| Tempo e memoria del controllo | 0,6 secondi, 102 MB in tutto |

- **Date sospette.** 42 schede dipendono da un solo documento «1488» di Schulz, IV, e 6 dal censo di Canne datato 1380
  nel Codice diplomatico barese, VIII: lì le stesse persone compaiono altrove tra il 1246 e il 1285. Sono le date da
  controllare, non le persone.
- **Effetto.** Dividendo «Robbertus de Argentera» (1278–1280 e 1299–1304) la scheda passa dal quinto posto al 177º come
  intermediario nella rete delle pergamene di Barletta: era un ponte tra due ambienti che forse non si toccavano.
- **Tempo del confronto.** Tra 3 e 4 secondi su una o due edizioni; 21 secondi e 324 MB nel caso più pesante provato, cinque
  edizioni con 19.000 persone.

## Limiti

- Quante schede sfuggono non è misurato: manca un campione marcato a mano. Due omonimi vissuti negli stessi anni non si
  trovano, nemmeno se in luoghi diversi.
- Le 38 schede senza data sospetta non sono state verificate sui testi: servono uno storico e i passi.
- Una scheda senza documenti datati, come quelle delle cronache, non si può giudicare.

## Codice e test

`rfm/unite.py` (giudizio), `apps/quality/unite.py` (lettura e anomalie), `apps/prosopography/divisioni.py` (dividere e
riunire), `rfm/correzione.py` e `apps/networks/correzioni.py` (effetto sulla rete). Test in `tests/unit/test_unite.py`,
`tests/unit/test_correzione.py`, `tests/integration/test_unite.py` e `frontend/tests/correzione.test.ts`.
