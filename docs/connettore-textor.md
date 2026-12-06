# Connettore Textor (CESURA)

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Il connettore legge l'esportazione TEI di un'edizione di [Textor](https://www.cesura.info/textor/): un `teiCorpus` per edizione, scaricabile da `sito.php?e=<edizione>&data=tei`. La mappatura dichiarativa è in `backend/rfm/config/textor.json`; il catalogo delle edizioni e lo scaricamento sono descritti in `docs/installazione.md` («Importare una fonte»).

## Come sono fatte le esportazioni (dicembre 2026)

Sono state esaminate cinque esportazioni: Pseudo Iamsilla, Saba Malaspina, Pier della Vigna, Studium di Napoli e Annales Cavenses.

- **Che cosa contiene un `teiCorpus`:**
  - un `standOff` con persone, luoghi e, in Saba Malaspina, gruppi (`listOrg`);
  - le pagine dell'editore (introduzione, nota al testo, statistiche del cursus), con `text/@type="pagina"`;
  - i testi dell'edizione, con `text/@type="testo"`: uno per la Pseudo Iamsilla, dieci libri per Saba Malaspina, 33 documenti per lo Studium.
- **Dove stanno i nomi:** non sempre sono figli diretti del paragrafo. Si trovano anche dentro le clausole del cursus (`seg type="cursus"`), dentro il lemma dell'apparato (`app/lem`) e dentro un altro nome («Fridericus … et Sicilie rex» con «Sicilie» annidato).
- **Che cosa non è testo della fonte:**
  - l'apparato: varianti (`rdg`) e note (`note`);
  - i numeri di pagina;
  - il grassetto e il corsivo (`hi`), che contengono numeri di capitolo o sunti dell'editore.
- **Le lettere di Pier della Vigna:** sono `div type="epistola"`. Il regesto dell'editore sta in `ab rend="regesto"` (sunto, manoscritti, edizione, «Reg.: RI …», «Dat.: …»).
- **Provenienza e certezza:** i nomi non hanno `@cert`, `@resp` o `@ana`, perché tutta la marcatura è del curatore dell'edizione (provenienza «prov-editorial»). Se in futuro `@cert` e `@resp` comparissero, il connettore li importa.

## Che cosa legge il connettore

| | Prima (fino a dicembre 2026) | Ora |
| --- | --- | --- |
| Testi | il primo corpo con nomi (per lo Studium e Saba Malaspina era una pagina dell'introduzione o un solo libro) | tutti i testi di tipo «testo», nessuna pagina dell'editore |
| Nomi | solo figli diretti del paragrafo | anche annidati in `seg`, `lem`, `quote` o in un altro nome |
| Apparato | il testo delle varianti finiva nel testo | si tiene il lemma, varianti e note restano fuori |
| Gruppi | non letti | `orgName` → gruppo, dal `listOrg` con il suo `@role` |
| Lettere | non distinte | ogni `div` con paragrafi è un'unità; le lettere con regesto diventano documenti con titolo, tipo, regesto e datazione dell'editore |
| Date | nessuna | «Dat.: …» del regesto: giorno, mese o anno, «ante» e «post» (un solo estremo), «?» e «ca.» (certezza bassa), «estate/autunno 1251» (certezza media) |

Menzioni lette dalle esportazioni del 6 dicembre 2026, prima e dopo il cambiamento. «Attese» sono i nomi nei testi, fuori da note, varianti e rilievi.

| Edizione | Prima | Ora | Attese | Unità | Documenti datati |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pseudo Iamsilla | 2391 | 2966 | 2966 | 8 | – |
| Saba Malaspina | 173 | 2329 | 2329 | 181 | – |
| Pier della Vigna | 368 | 473 | 473 | 134 lettere | 94 su 134 |
| Studium di Napoli | 7 | 219 | 219 | 33 | – |
| Annales Cavenses | 441 | 693 | 693 | 2 | – |

Le etichette delle sezioni delle edizioni con un solo testo restano quelle di prima («book 3», «chapter 2»), quindi la regola di coreferenza della Pseudo Iamsilla vale ancora. Nelle edizioni con più testi l'etichetta comincia con il nome del testo: «liber01 3», «doc04bis 1».

Una data con un solo estremo («ante 26 aprile 1247») si colloca, nella linea del tempo di Esplora, all'estremo noto.

## Versioni già importate

I cambiamenti valgono per le versioni importate da ora in poi. Una versione già presente con lo stesso contenuto non viene rielaborata: per applicare la nuova lettura alla Pseudo Iamsilla della copia del 2 dicembre serve rieseguire l'elaborazione su quell'originale (REQ-ARR-05, ancora parziale).

## Riferimenti

- Library of Congress (2019). *Extended Date/Time Format (EDTF) Specification*.
- TEI Consortium. *TEI P5: Guidelines for Electronic Text Encoding and Interchange*, capp. 12 (apparato critico), 13 (nomi) e 16 (`standOff`).
