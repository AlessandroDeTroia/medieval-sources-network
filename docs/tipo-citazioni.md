# Gruppi, luoghi e persone nelle citazioni

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Requisito: REQ-ARR-36 (richiesta di Alessandro De Troia, 27 dicembre 2026).

In un'edizione «Gallicorum», i Francesi, può essere marcato come il luogo Francia, accanto a «Francie» che è davvero la
Francia. Il modulo **«Gruppi, luoghi e persone nelle citazioni»** (`tipo-citazioni`) guarda ogni citazione da sola e dice
se il nome indica un popolo, un luogo o una persona. Dove la scheda è di un altro tipo, propone quella giusta per quella
citazione. Le altre citazioni della scheda restano dove sono.

Si avvia da Amministrazione → Moduli, scegliendo la fonte. Le proposte arrivano in Amministrazione → Proposte, tipo
«Citazioni» ([proposte-coda.md](proposte-coda.md)). Nulla cambia prima della decisione.

Le decisioni già prese, le unioni e le divisioni valgono per tutti i moduli: [decisioni-e-moduli.md](decisioni-e-moduli.md).

## Perché Wikidata da solo non basta

L'identificativo sta sulla scheda, ed è lo stesso per tutte le sue citazioni: Q142 è uno Stato sia per «Francie», dove è
giusto, sia per «Gallicorum», dove non lo è. Servono due letture:

| Domanda | Risponde |
|---|---|
| Che cosa è la **scheda**? | l'elemento Wikidata: persona (P31 = Q5), popolo o famiglia (P31 in una lista dichiarata), luogo (coordinate P625, GeoNames P1566 o P31) |
| Che cosa indica **questa citazione**? | la forma latina e le parole vicine |

Se non vanno insieme, c'è una proposta. Da Wikidata viene anche il nome degli abitanti (P1549), che dà il nome al gruppo
nuovo: «Francesi», «Messinesi».

Se è Wikidata a dire che la **scheda** è di un altro tipo (una scheda «luogo» con l'identificativo di un popolo), le
citazioni non si spostano: l'esito elenca le schede da guardare, e il tipo si cambia dalla scheda (REQ-MOD-12).

## Come si legge una citazione

| Nel testo | Lettura | Che cosa succede |
|---|---|---|
| «Gallicorum», «Gallicos», «Messanenses», «Messanensium», «Messanensibus» | popolo: la desinenza basta | proposta, certezza alta |
| «Gallici», «Gallicis» | popolo, se l'etnico è già noto: compare altrove con una desinenza sicura o è nella tavola | alta con un verbo al plurale o dopo «cum», «contra», «omnes»…; altrimenti media |
| «milites Gallicos», «gens Gallica», «populus Messanensis» | popolo: aggettivo di persone o di un nome collettivo | proposta, certezza media |
| «rex Francorum», «Romanorum imperator» | popolo in un titolo: indica il regno | si conta e basta, salvo l'opzione |
| «Gallicus», «civis Romanus» | uno solo: il testo non dice quale persona | si conta e basta |
| «ecclesie Romane», «equos Gallicos» | aggettivo di una cosa | si conta e basta |
| «Francie», «Franciam» marcati come il gruppo dei Franchi | luogo: nelle fonti la forma è il nome di un luogo | proposta verso il luogo |
| «Manfredus» marcato come un luogo senza identificativo | persona, se nell'edizione una persona sola è citata così | proposta, certezza media |
| «Boyani» marcato come una persona di cui ogni forma è un nome di luogo | luogo, se Wikidata lo conferma e non è un nome di battesimo noto | proposta, certezza media |

La tavola degli etnici, dei titoli e delle altre parole è in `backend/rfm/config/tipo_citazione.json`. Le grafie si
riconducono come nell'abbinamento (th/t, y/i, u/v, doppie).

## Quale scheda di gruppo

1. il gruppo già nato per quello stesso luogo;
2. il gruppo che le fonti citano con lo stesso etnico («Francorum» → Franci);
3. il gruppo che si chiama come gli abitanti in Wikidata;
4. altrimenti una scheda nuova, con il nome italiano degli abitanti o, se manca, il nominativo plurale latino («Tusci»).

La scheda nuova nasce **con la prima citazione accettata** e vale per tutte le altre proposte dello stesso gruppo, anche
decise in blocco: cento citazioni dei Francesi danno una scheda. Due luoghi con identificativi diversi e lo stesso etnico
restano distinti: «Romani» e «Romani (Impero bizantino)». Se i gruppi possibili sono più d'uno, non si propone e si conta.

## Le cautele

- Le citazioni convalidate, corrette, rifiutate o messe da uno studioso non si toccano.
- Un tipo rifiutato in un punto non torna in quel punto. Le proposte in attesa del modulo si rifanno a ogni avvio.
- Dove c'è già una proposta di qualcuno, il modulo non ne aggiunge una sua.
- Se Wikidata non risponde, si usa ciò che si è letto e l'esito lo dice; i gruppi nuovi prendono il nome latino.

## Opzioni

| Opzione | Predefinito | Effetto |
|---|---|---|
| Certezza minima per proporre | media | sotto, la citazione si conta tra le incerte |
| Proporre anche i popoli nei titoli | no | «rex Francorum» passa al gruppo |
| Leggere gli elementi Wikidata delle schede | sì | senza, si guarda solo il testo |

## Prova su edizioni vere (27 dicembre 2026)

Quattro edizioni scaricate dai portali in una base di prova.

| Edizione | Citazioni | Proposte | da luogo a gruppo | da persona a gruppo | da gruppo a luogo | da luogo a persona | da persona a luogo |
|---|---:|---:|---:|---:|---:|---:|---:|
| Saba Malaspina | 2.329 | 662 | 575 | 29 | 25 | 33 | 0 |
| Pseudo Iamsilla | 2.967 | 3 | 3 | 0 | 0 | 0 | 0 |
| Goffredo Malaterra | 806 | 78 | 77 | 1 | 0 | 0 | 0 |
| Registri della Cancelleria angioina, IV | 4.254 | 52 | 1 | 4 | 0 | 0 | 47 |

- **Saba Malaspina.** 139 citazioni della Francia vanno al gruppo nuovo «Francesi» e 2 al gruppo «Franci», che c'è già. Al
  contrario, 18 «Francie» e «Franciam» marcati come i Franchi vanno alla Francia. Le 33 «persone» sono «Manfredus»,
  marcato come un luogo «Manfreds».
- **Controllo a campione.** Lette 90 proposte estratte a caso dalle quattro edizioni: 88 giuste e 2 sbagliate, tutte e due
  a certezza media («Petrus vero Romani», un cognome; «Romani nominis», un aggettivo). Il giudizio è di chi ha scritto il
  modulo e va rifatto con uno storico.
- **Confronto con un curatore.** In Goffredo Malaterra l'edizione marca già molti popoli come gruppi: su 120 citazioni che
  l'edizione dà a un gruppo il modulo ne legge 100 come popoli (81 a certezza alta, 17 media, 2 bassa), 9 come titoli
  («dux Normannorum»), 4 come singolari e 7 non le riconosce. Di queste 7, quattro sono «Graecia» e «Graeciam».
- **Registri angioini.** Le 47 «persone» che passano a un luogo sono nomi come «Horie», «Romanie» e «Laboris», che il
  portale aveva preso per persone («terram Horie», «in partibus Romanie»).

## Limiti

- Legge il latino. Per le edizioni in volgare o in italiano riconosce poco, e i nomi di più parole si saltano.
- «Gallici» senza un verbo al plurale vicino può essere un genitivo singolare: per questo la certezza è media.
- Il gruppo nuovo nasce senza identificativo: quello di Wikidata resta al luogo, e l'elemento del popolo va cercato a mano.
- «Franci» e «Francesi» restano due schede finché qualcuno non decide di unirle; dopo, le proposte vanno alla scheda unita.
- Le persone si riconoscono solo nei casi stretti detti sopra: «Gallicus» da solo non dice chi è.

## La causa nell'importazione (REQ-ARR-37)

Fino al 27 dicembre 2026 l'importazione riconosceva una scheda dal solo elemento Wikidata, senza guardare il tipo. In
Goffredo Malaterra l'edizione marca «Greci (Bizantini)» come gruppo, ma con l'elemento dell'Impero bizantino: dove quel
luogo c'era già, le 36 citazioni finivano sul luogo. Nelle quattro edizioni narrative di Textor controllate (anche Amato di Montecassino) è l'unico elemento con due tipi.

Ora una persona, un luogo e un gruppo non si uniscono mai per l'elemento Wikidata. Un'istituzione può ancora essere
ricondotta a un luogo o a un gruppo: un'abbazia è l'una o l'altra cosa secondo l'edizione.

- **Schede già unite.** Restano unite, anche rileggendo la fonte o importandone una versione nuova: la voce dell'edizione
  è già legata a quella scheda. Le citazioni si riportano al gruppo con le proposte di questo modulo.
- **Decisioni già prese a mano.** Non cambiano. La correzione vale solo quando una voce dell'edizione entra per la prima
  volta; unioni, divisioni, citazioni riviste e regole di mappatura vengono prima.
- **Voci nuove.** Un gruppo che prima sarebbe finito su un luogo nasce ora come scheda sua, con lo stesso elemento Wikidata.

## Codice

- `backend/rfm/tipo_citazione.py`: la lettura della citazione e dell'elemento Wikidata, senza Django;
- `backend/apps/sources/tipo_citazioni.py`: schede, forme e proposte;
- `backend/apps/factoids/citazioni.py`: la scheda di gruppo unica;
- test: `backend/tests/unit/test_tipo_citazione.py`, `backend/tests/integration/test_tipo_citazioni.py`,
  `frontend/tests/proposte-coda.test.ts`.

## Riferimenti

- TEI Consortium. *TEI P5: Guidelines for Electronic Text Encoding and Interchange*, cap. 13 (nomi di persone, luoghi e
  organizzazioni).
- Che cosa ci si può aspettare da Wikidata: [wikidata.md](wikidata.md).
