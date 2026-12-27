# Quanto dura un legame

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-RET-10. Un omaggio del 1240 non lega due persone solo nel 1240, e non le lega prima. Quando in Esplora si
sceglie un periodo contano i legami che esistevano in quegli anni: non quelli già finiti, mai quelli futuri.

## Le regole di partenza

| Regola | Da quando | Fino a quando | Tipi |
|---|---|---|---|
| **solo gli anni attestati** | data del fatto | la stessa, o l'anno dopo se lo si chiede | co-presenza, azioni, uffici, signorie, possessi, presenze, gruppi, eredi |
| **fino alla morte o alla rottura** | data del fatto | morte del primo dei due, o rottura | fedele o vassallo, cavaliere, giura fedeltà |
| **finché sono in vita entrambi** | nascita | morte del primo dei due | parentele, origine («de») |

Le durate seguono Rosé (2011), che data un anno le interazioni puntuali, la fedeltà dall'omaggio alla morte o alla rottura, la
parentela per tutta la vita, e avverte che possono sembrare arbitrarie. **Sono convenzioni, non dati delle fonti.** Uffici,
signorie e possessi non hanno una durata in quello studio: qui restano agli anni attestati, la scelta più prudente.

Dettagli:

- **Data del fatto**: quella del passo o dello studioso, altrimenti quella del documento ([tre-date.md](tre-date.md)).
- **Date di vita**: dagli archivi esterni, nell'ordine scelto ([gerarchia-archivi.md](gerarchia-archivi.md)). Le date larghe
  valgono per tutta la loro ampiezza. Per «figlio di» basta la nascita del figlio; per gli altri parenti servono tutte e due,
  altrimenti si parte dall'attestazione.
- **Matrimonio e affinità** cominciano alla data del fatto. Se nessuno la dà, come in molte parentele degli archivi, si parte
  dalla nascita del più giovane: è un limite, perché prima delle nozze il legame non c'era.
- **Rottura**: «si ribella a» o «rifiuta la fedeltà a», della stessa persona verso la stessa, non prima dell'omaggio. Le
  inferenze non riviste contano solo se sono incluse nella rete.
- **Data scritta da uno studioso su più anni**: dice da quando a quando, e vale più della regola. Un anno solo è l'inizio.

## Ciò che non si sa

- **Fine ignota**: il legame conta fino all'ultima volta che la stessa relazione è attestata nelle fonti scelte, non oltre.
- **Inizio ignoto**: conta solo nell'ultimo anno in cui si sa che c'era. Lo stesso se un testo ne parla quando era già finito
  («fedele del fu imperatore»).
- **Nessuna data**: resta fuori da ogni periodo, e si conta.

## In Esplora

«Durata dei legami», accanto al periodo, dice quante relazioni restano fuori e perché, e permette di:

- cambiare la regola di un tipo, o contare tutto solo negli anni attestati (`durate=fedele-di:interazione`, `durate=nessuna`);
- far valere le interazioni **anche nell'anno seguente** (`interazioni=2`), come prova Rosé (2016). Vale allo stesso modo per
  atti e cronache, e per la co-presenza;
- guardare solo i legami **attivi** o solo quelli **potenziali**, cioè le parentele (`legami=attivi`, `legami=potenziali`): una
  parentela è una riserva di relazioni, non un incontro provato (Rosé 2011 e 2017). Con le sole parentele la co-presenza è
  spenta.

Scelto un legame, si leggono i suoi anni e da dove vengono («dal 1240 (dalle fonti) al 1250 (morte di uno dei due)»), e se
viene da un passo o da un archivio moderno.

Le regole valgono per rete, misure, mappa e analisi per livelli. Senza un periodo la rete non cambia.

## Reti salvate

Con un periodo e un livello acceso le regole usate stanno nei filtri della rete (`durate`), e gli anni dei legami nell'impronta
(`anni_dei_legami`): se cambia una data di vita, si vede. Le reti salvate prima non hanno `durate` e si ricalcolano come allora.

## Limiti

- Se di una sola persona si sa la morte, vale quella: l'altra può essere morta prima.
- Una ribellione non sempre rompe una fedeltà, e una riconciliazione si vede solo se un altro passo la attesta.
- Un ufficio attestato nel 1240 e nel 1244 non risulta nel 1242, se non si cambia la regola.
- «Rete o documentazione» conta sempre un anno per atto.
- I file esportati non riportano ancora gli anni di ogni legame.
- Gli anni avanti Cristo sono numeri negativi, come in Wikidata. Un legame finito prima dell'anno 1 non entra in nessun
  periodo; senza un periodo resta, anche con «solo persone in vita», perché non c'è con che confrontarlo.

## Codice e prove

Regole in `rfm/config/durata.json` e `rfm/durata.py`; raccolta in `apps/networks/durata.py`. Nessuna migrazione. Prove:
`tests/unit/test_durata.py`, `tests/integration/test_durata_legami.py`, `frontend/tests/durata-legami.test.ts`.

## Riferimenti

- Rosé 2011, 2016 e 2017: voci complete in [bibliografia-medievalsna.md](bibliografia-medievalsna.md).
- Lemercier C., «Formal network methods in history: why and how?», in G. Fertig (a cura di), *Social Networks,
  Political Institutions, and Rural Societies*, Turnhout, Brepols, 2015, 281–310,
  [doi:10.1484/M.RURHE-EB.4.00198](https://doi.org/10.1484/M.RURHE-EB.4.00198).
