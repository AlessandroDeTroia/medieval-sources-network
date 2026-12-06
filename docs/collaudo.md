# Strategia di collaudo

Medieval Sources Network – opera di Alessandro De Troia (alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516).

## Obiettivi

1. **Ogni requisito presente nel codice è verificato da almeno un test.** Il catalogo
   [`requisiti.yml`](requisiti.yml) assegna a ogni requisito del documento dei requisiti un
   identificativo stabile (`REQ-…`) e uno stato: *implementato*, *parziale*, *previsto*.
   Un requisito implementato o parziale senza un test superato fa fallire il collaudo.
2. **Copertura del codice**: soglia minima **70%**, traguardo **95%**, misurata sia sul backend
   sia sull'interfaccia. La soglia è un vincolo: sotto il 70% il collaudo fallisce.

## Livelli di test

| Livello | Dove | Cosa verifica | Strumenti |
| --- | --- | --- | --- |
| Unitario | `backend/tests/unit` | Moduli senza database: connettore, diagnosi, validazione, indicatori, misure di rete, plugin, catalogo, configurazione di distribuzione | pytest |
| Integrazione | `backend/tests/integration` | Importazione nell'archivio, riconciliazione, soglie e deroghe, reti ed esportazioni, API e permessi, pannello di amministrazione, comandi e lavori in coda | pytest, pytest-django, PostgreSQL |
| Componenti | `frontend/tests` | Le sette viste con API simulata, grafo e mappa con Sigma.js e Leaflet sostituiti, accesso ai dati in modalità server e dimostrativa | Vitest, Vue Test Utils, jsdom |
| Stack completo | GitHub Actions, `scripts/prova_installazione.sh` | Costruzione delle immagini, avvio con chiave segreta casuale e accesso riservato, verifica di salute, account di prova e accesso, API e interfaccia attraverso nginx, dati di prova, esplorazione, worker Celery, copia (pg_dump e archivio degli originali), azzeramento, ripristino e ricontrollo degli originali | Docker Compose |

## Collegare un test ai requisiti

Backend:

```python
@pytest.mark.req("REQ-VAL-D4", "REQ-NF-03")
def test_decisione_registra_autore_data_e_motivo(...):
    ...
```

Interfaccia: l'identificativo nel nome del test.

```ts
it('REQ-UI-06 REQ-VAL-D4 decide con motivazione obbligatoria', async () => { ... })
```

Un identificativo che non esiste nel catalogo fa fallire la raccolta dei test (backend) o il
rapporto di tracciabilità (interfaccia). Quando un requisito passa da *previsto* a *parziale* o
*implementato*, si aggiorna lo stato nel catalogo nello stesso commit che lo realizza, insieme ai test.

## Eseguire i collaudi

```sh
# backend (serve un PostgreSQL: DATABASE_URL)
cd backend && pytest --cov --cov-report=xml        # tutti
pytest -m unit                                       # solo unitari, senza database
pytest -m integration                                # solo integrazione

# interfaccia
cd frontend && npm run test:coverage

# rapporto requisiti → test (dopo i due comandi precedenti)
python scripts/tracciabilita.py                      # scrive reports/tracciabilita.md
```

Su GitHub il collaudo esegue tutto a ogni push e pull request, pubblica il rapporto nel riepilogo
dell'esecuzione e conserva i rapporti di copertura come artefatti.

## Percorso dal 70% al 95%

La soglia sale solo quando la copertura reale l'ha superata in modo stabile, così da non bloccare
il lavoro: a ogni aumento si aggiorna `fail_under` in `backend/.coveragerc` e `thresholds` in
`frontend/vitest.config.ts`.

| Fase | Soglia | Quando |
| --- | --- | --- |
| Avvio | 70% | ora |
| Consolidamento | 85% | con i connettori di Mezzogiorno medievale e le date |
| Maturità | 95% | prima dell'apertura al pubblico in sola lettura |

Al primo rilevamento la copertura è già sopra il traguardo (backend: righe 99%, rami 93%;
interfaccia: righe 100%, rami 91%, funzioni 90%). La soglia resta al 70% come concordato, ma il
rapporto mostra sempre il valore reale; è possibile alzarla subito all'85% senza rischi.

## Che cosa la copertura non dice

Una copertura alta non garantisce che i risultati siano corretti dal punto di vista storico. Per
questo, accanto ai test del codice, restano necessari i **campioni di verifica** previsti dal
documento dei requisiti: campioni casuali, stratificati per corpus e per modulo, controllati da uno
studioso, con precisione e richiamo dichiarati (per esempio le 908 menzioni di «princeps»
ricondotte a Manfredi).
