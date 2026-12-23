# Solo persone in vita

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-ANA-35 (richiesta del 23 dicembre 2026). Le date vengono dai moduli descritti in
`docs/wikidata.md` e `docs/norman-sicily.md`; se non concordano decide l'ordine in `docs/gerarchia-archivi.md`.

## A che cosa serve

Una menzione dice che una persona è nominata, non che è viva. Federico II muore nel 1250, ma gli atti e le cronache
continuano a nominarlo. Di norma la rete lo tiene: di una persona si parla, e la sua influenza dura, anche dopo la morte.

Con «solo persone in vita» la rete mostra invece chi poteva agire in quegli anni. Spostando il periodo sulla linea del
tempo, i nodi compaiono e spariscono; quelli che restano non cambiano posto.

## La regola

Una persona conta in un documento solo se poteva essere in vita in almeno uno degli **anni del documento che cadono nel
periodo scelto**.

- **Si confronta il documento, non solo il periodo.** Con il periodo 1240–1260, Federico II resta nella rete, ma solo con
  gli atti fino al 1250. Un atto del 1255 che lo nomina non lo lega a nessuno.
- **Gli anni di nascita e di morte sono compresi.** Il confronto si fa sugli anni, non sui giorni.
- **Chi muore dentro il periodo resta, con un segno** (scelta del 23 dicembre 2026). Con il periodo 1265–1267 Manfredi,
  morto nel 1266, è nella rete: nel grafo ha un cerchio tratteggiato e l'anno accanto al nome. Contano gli atti datati fino
  al 1266; una cronaca con data ereditata conta per intero, perché non si sa a quale anno si riferisca ogni passo. Il segno
  c'è solo se la data di morte cade per intero nel periodo: con «morto tra il 1265 e il 1270» e il periodo fino al 1267 non
  si può dire.
- **Le date imprecise valgono per tutta la loro ampiezza.** «Morto nel XIII secolo» vale fino al 1300. Se un archivio ha più
  date dello stesso tipo, vale l'intervallo che le contiene tutte; tra archivi diversi vale il primo nell'ordine scelto. La modalità toglie solo chi le date escludono.
- **Una data aperta non chiude la vita.** «Morto dopo il 1267» dice che nel 1267 era vivo, non che morì quell'anno: vale il
  limite di 100 anni dalla nascita o, senza nascita, dal 1267. Lo stesso, al contrario, per «nato prima del 1200».
- **Con una sola data la vita si limita a 100 anni.** È una convenzione larga, non una stima: evita che chi ha solo la
  nascita resti in vita per sempre. Il floruit conta solo se mancano nascita e morte, con lo stesso limite prima e dopo.
- **Date che si contraddicono** (morte prima della nascita) non si usano: la persona è trattata come senza date.
- **Le date rifiutate** da un amministratore non contano.

## Chi non ha date

Molte persone delle fonti non sono identificate, o non hanno date in Wikidata: mancano soprattutto le persone attestate
una volta (Fantoli et al. 2026, in `docs/wikidata.md`). Toglierle vorrebbe dire mostrare solo i personaggi famosi.
Perciò **restano**, e la pagina dice quante sono. Togliendo la spunta «anche chi non ha date note» si vedono solo le
persone con date.

## Documenti senza data

- **Con un periodo** i documenti senza data restano fuori, come sempre. Con le date ereditate entrano, e la vita si
  confronta con la parte del periodo coperto dall'opera che cade negli anni scelti. In una cronaca questo toglie i legami
  tra persone di generazioni diverse descritti in `docs/date-ereditate.md`, ma solo tra chi ha date.
- **Senza un periodo** non c'è un tempo con cui confrontare: chi è citato in un documento senza data resta. La pagina
  avvisa e chiede di scegliere gli anni.
- **Gli anni in vista sulla linea del tempo non sono il periodo** (REQ-ANA-31): stringere la finestra non cambia la rete.
  «Usa questi anni» sceglie come periodo quelli in vista.
- **Un'opera senza data e senza periodo coperto** non entra in nessun periodo, nemmeno con le date ereditate: il periodo
  coperto si dichiara nel pannello di amministrazione (`docs/date-ereditate.md`).

## Dove vale

Co-presenza, livelli delle relazioni, legami persona–luogo, passi di un legame, e il confronto tra rete e documentazione
(`docs/rete-o-documentazione.md`), periodo per periodo. Una relazione conta se entrambe le persone
potevano essere in vita alla sua data; una parentela di Wikidata, che non ha data, si confronta con il periodo. Luoghi e
gruppi non cambiano. La linea del tempo e le menzioni della persona scelta nel tempo contano tutti i documenti.

Nell'indirizzo è `vita=possibili` (chi non ha date resta) o `vita=note`. Nelle reti salvate la scelta è nei filtri, e
un'impronta delle date usate (`date_di_vita`) è nei parametri: se Wikidata cambia, si vede che la rete poggia su altre date.

## Limiti

- Wikidata è un archivio di confronto, non una fonte: una data o un'identificazione sbagliata toglie la persona sbagliata.
  La pagina elenca chi è stato tolto e con quali date, e la scheda della persona ne mostra i riferimenti.
- Le date dei documenti possono seguire stili diversi: a cavallo dell'anno l'esito può essere incerto di un anno.
- Nella versione dimostrativa la modalità non c'è: le combinazioni sono precalcolate.
