# Menzioni tra schede omonime

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Lo stesso nome può portare a più schede: «Sicilie» è l'isola o il Regno, «Troia» è in Puglia o in Asia Minore,
«Karolus rex» è Carlo I o Carlo II. Il modulo **«Menzioni tra schede omonime»** (`disambiguazione`, REQ-ARR-11)
guarda ogni menzione di questo tipo e dice quale scheda indica il contesto, con quale certezza e con quali prove. Vale
per ogni fonte, per persone, luoghi e gruppi. Non cambia nulla da solo: ogni scelta è una proposta da decidere.

Si avvia da Amministrazione → Moduli, scegliendo la fonte. Le proposte arrivano in Amministrazione → Proposte, tipo
«Citazioni» (`proposte-coda.md`).

Le decisioni già prese, le unioni e le divisioni valgono per tutti i moduli: [decisioni-e-moduli.md](decisioni-e-moduli.md).

## Che differenza c'è con gli altri moduli

| Modulo | Domanda |
|---|---|
| Confronto di una fonte con le schede (`abbinamento.md`) | queste due **schede** sono la stessa persona o lo stesso luogo? |
| Nomi e date non marcati (`non-marcati.md`) | questo nome non marcato è l'**unica** scheda che si chiama così? |
| Menzioni tra schede omonime | questa **menzione** è l'una o l'altra scheda con lo stesso nome? |

L'ordine consigliato è questo: prima il confronto, e si uniscono le schede doppie; poi i nomi non marcati; poi questo.

## Il metodo

È il passo di disambiguazione del collegamento di entità (Shen, Wang e Han
[2015](https://doi.org/10.1109/TKDE.2014.2327028) (non letto per intero)): prima le schede candidate, dal nome; poi
un punteggio per ciascuna, dal contesto; e sempre la possibilità che non sia **nessuna** di quelle note.

**Le candidate.** Sono le schede con lo stesso nome, ricondotto come nell'abbinamento («Thomasius de Aquino» e
«Thomasio de Aquino»). Per i luoghi contano tutte le parole: «Terra Idronti» è la provincia, «Idrontum» la città. Un nome
di battesimo da solo, anche con «dominus» o «magister», **non si disambigua mai** (REQ-ARR-28). Con più di 12 schede
per lo stesso nome il modulo rinuncia.

**Le prove.** Ognuna ha un peso (logaritmo naturale del rapporto di verosimiglianza). I pesi sono valori editoriali
dichiarati, non stimati dai dati, come quelli dell'abbinamento.

| Prova | Quando | Peso |
|---|---|---:|
| data | il documento cade nella vita della persona (nascita e morte da Wikidata) | +1,5 |
| | dopo la morte o prima della nascita; «quondam», «olim» e simili tolgono la prova | −4,0 |
| | vita ignota, ma attestata altrove entro 15 anni / solo a più di 70 anni | +1,0 / −3,0 |
| stesso documento | la scheda vi è citata anche con un nome solo suo (Gale, Church e Yarowsky [1992](https://aclanthology.org/H92-1045/) (non letto per intero)) | +2,0 |
| schede citate accanto | nello stesso passo ci sono schede che altrove accompagnano solo questa candidata: due o più / una (Bhattacharya e Getoor [2007](https://doi.org/10.1145/1217299.1217304) (non letto per intero)) | +1,8 / +0,7 |
| titolo o ufficio | scritto accanto al nome, uguale a uno della scheda | +1,5 |
| che cosa è il luogo | la parola prima del nome («ducatus», «insulam», «rex») e il nome della scheda («Ducato di…», «Regno di…») concordano / discordano | +2,5 / −2,0 |
| distanza | il più vicino degli altri luoghi citati è entro 30 km / entro 100 / oltre 400 | +2,0 / +0,5 / −2,5 |
| marcatura attuale | dall'edizione / da un'inferenza | +1,5 / +0,5 |
| frequenza della forma | quota delle menzioni con quel nome già su quella scheda | da −1,5 a 0 |
| nessuna di queste | | −0,5 |

Le prove non vengono mai dal documento che si sta giudicando, tranne «stesso documento»: altrimenti la marcatura
attuale confermerebbe se stessa. La distanza vale solo se tutte le candidate hanno coordinate e nessuna è un regno,
un ducato, un principato o una contea: il punto sulla mappa di un territorio non dice dov'è.

**La certezza.**

- **alta**: probabilità di almeno 0,90 e almeno due prove diverse dal contesto;
- **media**: probabilità di almeno 0,75 e almeno una prova dal contesto;
- **bassa**: il resto. Con la soglia predefinita non si propone.

## Le cautele

- **Due schede forse doppie non si scambiano le menzioni.** Una menzione già marcata si propone di spostarla solo se
  il contesto parla contro la scheda attuale (data, che cosa è il luogo, distanza), o se si sa che le due schede sono
  cose diverse: identificativi diversi nello stesso archivio, o un'unione rifiutata. Gli altri casi si contano come
  «forse schede doppie»: lì serve un'unione. Se l'unione è già proposta, si aspetta quella decisione.
- **Ciò che è deciso resta.** Le menzioni convalidate, corrette, rifiutate o messe da uno studioso non si toccano.
- **I nomi ambigui non marcati** diventano proposte e non menzioni inferite. Si saltano quelli attaccati a un'altra
  parola maiuscola, che sono pezzi di un nome più lungo («Petrus Capuanus», «Principatus Capue»).
- **Rilanci.** Le proposte del modulo ancora in attesa si rifanno. Una rifiutata torna solo verso un'altra scheda. Dove
  c'è già una proposta di qualcuno, il modulo non ne aggiunge una sua.
- **Una notifica sola**, quella del modulo finito, e non una per proposta.

## Che cosa si vede

Nella casella delle proposte la voce mostra la certezza con la probabilità, la marcatura di prima e tutte le schede
omonime, ciascuna con la sua probabilità, le sue prove e il collegamento alla scheda. L'ultima riga dice quanto è
probabile che non sia nessuna di queste.

L'esito del modulo conta le menzioni ambigue, le proposte per certezza, le incerte, le forse doppie e l'**accordo con
la fonte**: per le menzioni ambigue già marcate il modulo sceglie anche senza guardare la marcatura, e conta quante
volte arriva alla stessa scheda.

## Prova su edizioni vere (23 dicembre 2026)

Sette edizioni di Mezzogiorno medievale, scaricate dal portale in una base di prova: Registri della Cancelleria
angioina III, IV, VI, XXXVIII e XLIV, e i due volumi sullo *Studium* di Napoli. Senza dati da Wikidata, quindi senza
date di nascita e di morte.

| | Totale |
|---|---:|
| Menzioni marcate con più schede omonime | 6.431 |
| Nomi ambigui non marcati | 458 |
| Proposte | 113 (13 a certezza alta, 100 media) |
| di cui correzioni di una marcatura / nomi non marcati | 11 / 102 |
| Accordo con la fonte: scelte uguali / diverse / forse schede doppie / nessuna scelta | 1.396 / 17 / 157 / 4.861 |
| Tempo per edizione | circa 1 secondo |

- **Le correzioni.** Sono tutte dello stesso tipo: «Regni Sicilie», «rege Sicilie», «rex Ierusalem set sic Sicilie»
  marcati come l'isola e proposti come il Regno di Sicilia. Lette una per una, sono tutte giuste.
- **I nomi non marcati.** Quasi tutti sono «Karolus secundus» nell'intitolazione, proposto come Carlo II d'Angiò. Due
  sono sbagliati o dubbi: «Capuani quod…» (un etnico) e «platea Capuana», proposti come Castel Capuano.
- **L'accordo** misura quanto il modulo ritrova ciò che la conversione aveva già deciso, non la verità. Nelle
  persone è alto anche perché molte «omonime» sono la stessa persona in due edizioni, che finché non si uniscono
  restano ambigue.
- **Le incerte** sono molte, ed è voluto: in un registro spesso il passo non dice nulla che distingua due omonimi.

Il giudizio è preliminare e va rifatto con uno storico, come per l'abbinamento. La prima versione, prima di questa
prova, sbagliava tutte e quattro le correzioni che proponeva («ducatus Apulie» verso Apulia, «insulam Sicilie» verso il
Regno): da lì vengono la prova «che cosa è il luogo» e i limiti sulla distanza.

## Limiti

- Un nome di battesimo da solo resta com'è, anche quando il contesto lo direbbe. Fanno eccezione le regole di
  contesto del connettore di Mezzogiorno medievale (`connettore-mezzogiorno.md`).
- La riduzione delle desinenze può confondere due luoghi diversi: «Scalee» (Scalea) e «Scale» (Scala).
- Le date sono quelle proprie del passo o del documento: una data ereditata dalla fonte non è una prova.
- Titolo e ufficio cambiano nella vita: un titolo diverso non pesa contro.

## Opzioni

| Opzione | Predefinito | Effetto |
|---|---|---|
| Probabilità minima per proporre | 0,75 | sotto, la menzione si conta tra le incerte |
| Cercare anche i nomi ambigui non marcati | sì | quelli che «Nomi e date non marcati» scarta |

## Codice

- `backend/rfm/disambiguazione.py`: chiavi, prove, probabilità e certezza, senza Django;
- `backend/apps/sources/disambiguazione.py`: il lavoro sul database e le proposte;
- `frontend/src/components/VoceProposta.vue`: candidate e prove nella casella;
- test: `backend/tests/unit/test_disambiguazione.py`, `backend/tests/integration/test_disambiguazione.py`,
  `frontend/tests/proposte-coda.test.ts`.

## Riferimenti

- Bhattacharya, I. e Getoor, L. (2007). Collective entity resolution in relational data. *ACM Transactions on
  Knowledge Discovery from Data* 1(1), 5. [doi:10.1145/1217299.1217304](https://doi.org/10.1145/1217299.1217304).
- Gale, W. A., Church, K. W. e Yarowsky, D. (1992). One sense per discourse. *Speech and Natural Language:
  Proceedings of a Workshop Held at Harriman, New York*. [H92-1045](https://aclanthology.org/H92-1045/).
- Shen, W., Wang, J. e Han, J. (2015). Entity linking with a knowledge base: issues, techniques, and solutions. *IEEE
  Transactions on Knowledge and Data Engineering* 27(2), 443-460.
  [doi:10.1109/TKDE.2014.2327028](https://doi.org/10.1109/TKDE.2014.2327028).
