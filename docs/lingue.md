# Portale in più lingue (REQ-UI-57, REQ-NF-22)

La parte pubblica del portale si legge in italiano, inglese, tedesco e francese: «Il progetto», Fonti e corpus, Qualità dei dati, lettore,
Schede, Esplora, Suggerimenti, Come citare, Note legali, Privacy e la pagina di accesso. Bibliografia, Revisione e Amministrazione
restano in italiano: sotto un indirizzo in un'altra lingua un avviso lo dice, e il contenuto è dichiarato in italiano ai
lettori di schermo. Restano in italiano anche i comandi di chi ha un account nelle sezioni tradotte (correggere, proporre,
decidere, raggruppare le fonti): un visitatore non li vede. Il riquadro per scaricare la rete, che un visitatore vede con il
lucchetto, è invece tradotto.

Le traduzioni sono state scritte da un sistema di intelligenza artificiale e **non sono ancora state riviste da studiosi
madrelingua**. Il glossario qui sotto è la base per la revisione.

## Come funziona

- **Indirizzo.** La lingua è il primo pezzo: `/en/esplora`, `/de/esplora`, `/fr/esplora`. Senza prefisso è italiano,
  quindi gli indirizzi di sempre restano validi. Un indirizzo condiviso apre sempre la lingua che dice.
- **Scelta.** Il menu della testata cambia lingua restando sulla stessa pagina con gli stessi filtri, e ricorda la scelta
  nel browser (`msn-lingua`). Chi ha già scelto e apre l'indirizzo nudo del portale ritrova la sua lingua. A chi ha il
  browser in un'altra lingua una riga in cima alla pagina propone la traduzione, senza cambiare pagina da sé; chiusa, non
  torna.
- **Testi.** Nel codice restano i testi italiani, dentro `tr('…')` (`frontend/src/lingua.ts`). Le traduzioni stanno in
  `frontend/src/lingue/en.json`, `de.json` e `fr.json`: la chiave è il testo italiano, i valori variabili sono tra graffe
  (`{0}`, `{n}`) e nella traduzione possono cambiare posto. Si scarica solo il vocabolario della lingua scelta. Un testo
  senza traduzione resta in italiano.
- **Testi del server.** Tipi di relazione, certezze, avvisi ed errori arrivano dall'API in italiano e si traducono nel
  browser (`frontend/src/lingue/server.ts`); l'elenco è in `server.json`. I valori che servono anche ai filtri, come gli
  stati e il tipo di fonte, restano in italiano nei dati e li traduce la pagina quando li mostra. L'API e le esportazioni in CSV non cambiano:
  colonne e nomi dei file restano in italiano, così chi li rielabora trova sempre le stesse intestazioni.
- **Numeri, date e ordine alfabetico** seguono la lingua scelta.
- **Motori di ricerca.** Titoli, descrizioni, versioni collegate e mappe del sito: [seo.md](seo.md).
- **Versione dimostrativa.** Non ha indirizzi propri e resta in italiano.

Non si traducono i testi delle fonti, le forme attestate, i nomi delle schede, i titoli delle edizioni e i nomi dei
progetti (REQ-CON-04).

## Cambiare o aggiungere un testo

1. Scrivere il testo italiano dentro `tr('…')`, una frase intera per volta: i pezzi di frase non si traducono bene.
2. Aggiungere la stessa chiave ai tre vocabolari. `frontend/tests/lingue.test.ts` si ferma se una traduzione manca, se ha
   valori diversi o se non serve più.
3. Titoli e descrizioni per i motori di ricerca stanno anche in `backend/config/lingue.py` (`TESTI`): un test verifica che
   coincidano. In `SOLO_SERVER` ci sono quelli che l'interfaccia non usa.
4. Se cambia la pagina «Il progetto», rifare la copia per chi legge senza JavaScript, nella cartella `frontend`:
   `npx vitest run tests/presentazione.test.ts -u`.

## Aggiungere una lingua

I testi e i componenti non si toccano: si aggiunge un vocabolario e si registra la lingua dove si elencano.

1. `frontend/src/lingue/<lingua>.json`, con le stesse chiavi degli altri.
2. `frontend/src/lingua.ts`: il tipo `Lingua`, una riga in `LINGUE` e una in `VOCABOLARI`.
3. `frontend/tests/lingue.test.ts` e `frontend/tests/presentazione.test.ts`: il vocabolario nell'elenco.
4. `backend/config/lingue.py`: `LINGUE` e i pochi testi di `TESTI`.
5. `frontend/nginx.conf`: la sigla nelle due `map` con `en|de|fr`.

## Glossario

Un termine ha una traduzione sola in tutto il portale.

| Italiano | Inglese | Tedesco | Francese |
|---|---|---|---|
| co-presenza | co-occurrence | Kookkurrenz | cooccurrence |
| legame | tie | Verbindung | lien |
| arco | edge | Kante | arête |
| nodo | node | Knoten | nœud |
| relazione (dichiarata) | (stated) relationship | (bezeugte) Beziehung | relation (déclarée) |
| menzione | mention | Erwähnung | mention |
| menzione inferita | inferred mention | erschlossene Erwähnung | mention inférée |
| scheda | record | Eintrag | fiche |
| (variante) ricondotta a | assigned to | zugeordnet zu | rattachée à |
| scheda di qualità | quality sheet | Qualitätsdatenblatt | fiche de qualité |
| archivio di autorità | authority file | Normdatei | référentiel d'autorité |
| curatore (di un'edizione) | editor | Herausgebende | éditeur |
| marcatura | tagging | Auszeichnung | balisage |
| regesto | regest | Regest | régeste |
| fonte | source | Quelle | source |
| fondo | fonds | Bestand | fonds |
| atto | deed | Urkunde | acte |
| ambito | selection | Auswahl | sélection |
| date ereditate | inherited dates | übernommene Datierungen | dates héritées |
| ponte (tra gruppi) | bridge | Brücke | pont |
| porta (verso il centro) | gateway | Tor | porte |
| livello | level | Ebene | niveau |
| signoria | lordship | Herrschaft | seigneurie |
| betweenness | betweenness | Betweenness | intermédiarité |
| impronta (di un file) | fingerprint | Prüfsumme | empreinte |
| Mezzogiorno (la regione) | southern Italy | Süditalien | Italie méridionale |

«Mezzogiorno medievale», quando è il progetto, resta com'è.

## Che cosa manca

- La revisione del glossario e delle traduzioni da parte di studiosi. L'informativa sulla privacy tradotta avverte che fa
  fede il testo italiano.
- Le sezioni oltre la parte pubblica: Bibliografia, Revisione e Amministrazione, e i comandi di chi ha un account.
- La nota sull'origine delle date di una fonte (nel suggerimento) e le cariche lette da Wikidata, che il server conserva
  già scritte in italiano.
- L'immagine di anteprima dei collegamenti condivisi, che porta il motto in italiano.
