# Navigazione, notifiche e amministrazione a schede

Requisiti: REQ-UI-18 (notifiche), REQ-UI-19 (navigazione con icone, campanella, menu dell'utente),
REQ-UI-20 (amministrazione a schede, catalogo con panoramica, faccette e pagine).
Richiesta di Alessandro De Troia del 14 dicembre 2026: rendere usabile l'amministrazione con oltre mille edizioni,
dividerla in schede, e dare al portale un menu e una navigazione «simil social network», con notifiche e icone.

## Barra superiore

| Larghezza | Sezioni | Notifiche e utente |
|---|---|---|
| Da 900 px | icona con etichetta, al centro | campanella e avatar a destra |
| 641–899 px | solo icona, con nome accessibile e suggerimento al passaggio del mouse | campanella e avatar |
| Fino a 640 px | barra fissa in basso, solo icone, a portata di pollice | in alto |

La sezione attiva è sottolineata in rosso. Le icone sono di **Lucide** (licenza ISC, software libero).

Le etichette restano accanto alle icone dove c'è spazio. Icone con etichetta si imparano e si ricordano meglio delle
sole icone ([Wiedenbeck 1999](https://doi.org/10.1080/014492999119129)). Sugli schermi stretti, per scelta di
Alessandro, restano le sole icone, ma ognuna ha un nome accessibile e un suggerimento al passaggio del mouse.
Lo stato è sempre visibile: la sezione in cui ci si trova e il numero delle notifiche da leggere
([Nielsen e Molich 1990](https://doi.org/10.1145/97243.97281)).

Il **menu dell'utente** si apre dall'avatar, la lettera iniziale del nome. Contiene:
- il ruolo (amministratore o studioso);
- il tema tipografico, che prima stava nella barra;
- le preferenze delle notifiche;
- il pannello Django, solo per gli amministratori;
- «Esci».

Senza accesso compaiono «Accedi» e il tema.

## Notifiche

Arrivano solo a chi ha un account, e solo per il proprio ruolo.

| Tipo | Quando | A chi |
|---|---|---|
| Arricchimenti | un lavoro in coda è finito o è andato in errore | chi l'ha avviato (o gli amministratori) |
| Importazioni | nuova versione di una fonte; importazione dal catalogo non riuscita (una volta al giorno per edizione) | amministratori |
| Segnalazioni | uno studioso segnala una decisione su un'anomalia (non quando la modifica) | amministratori, tranne chi segnala |
| Anomalie gravi | un controllo trova anomalie nuove di gravità alta | amministratori |
| Proposte | proposta sulle schede ricevuta; proposta decisa | amministratori; chi l'aveva fatta |
| Versioni | una fonte con versione fissata ne riceve una più recente | amministratori |

**Come si comportano:**
- Ogni notifica porta al punto del portale che la riguarda: la Revisione già filtrata per versione e gravità o
  segnalazioni, la scheda giusta dell'amministrazione, la scheda della persona.
- La campanella mostra il numero delle non lette. Il numero si aggiorna ogni minuto, e solo con la pagina in primo
  piano.
- L'elenco si apre solo a richiesta, e niente si apre da solo. Le interruzioni costano tempo e concentrazione anche
  quando sono brevi ([Mark et al. 2008](https://doi.org/10.1145/1357054.1357072)).
- Chi riceve avvisi vuole poterli filtrare per tipo ([Iqbal e Horvitz 2010](https://doi.org/10.1145/1718918.1718926)):
  ogni tipo si spegne in **Amministrazione → Notifiche**.

**Come si conservano:**
- Ogni evento genera una sola notifica per persona (chiave unica).
- Per ogni utente si conservano al massimo 200 notifiche lette.

**API:**
- `GET /api/notifiche/` (ultime 50, `?solo=non-lette`);
- `GET /api/notifiche/conteggio/`;
- `POST /api/notifiche/segna-lette/` (`ids` o tutte);
- `GET/POST /api/notifiche/preferenze/`.

Codice: `backend/apps/notifications/` per modelli, segnali, servizi e API; `frontend/src/notifiche.ts`,
`CampanellaNotifiche.vue`, `MenuUtente.vue`, `PreferenzeNotifiche.vue`.

## Amministrazione a schede

La pagina mostra una scheda alla volta. La scheda aperta è nell'indirizzo (`/amministrazione?scheda=edizioni`),
quindi si può tornare e condividere. Le notifiche usano questi indirizzi.

Le schede seguono il modello ARIA: frecce, Home e Fine per spostarsi, con una sola scheda nel giro del tabulatore.
Ognuno vede solo le schede che il suo ruolo può usare:

| Scheda | Chi | Contenuto |
|---|---|---|
| Panoramica | amministratori | riquadri con che cosa chiede attenzione (edizioni importate e seguite, versioni fissate, arricchimenti in corso o in errore, proposte in attesa); ultime attività |
| Edizioni | tutti (il catalogo, solo amministratori) | catalogo delle edizioni |
| Versioni | tutti | versioni in uso (REQ-AGG-08) |
| Arricchimenti | tutti (l'avvio, solo amministratori) | moduli e registro (REQ-ARR-25) |
| Proposte | con accesso | decisioni personali e proposte (REQ-MOD-10) |
| Notifiche | con accesso | quali notifiche ricevere |
| Progetto | tutti | attribuzione, pannello Django, moduli installati |

## Catalogo delle edizioni

Con 1.234 edizioni (1.000 di Textor e 234 di Mezzogiorno medievale, 14 dicembre 2026) un elenco unico non si usa.
Il catalogo segue la sequenza panoramica, poi filtro, poi dettaglio su richiesta
([Shneiderman 1996](https://doi.org/10.1109/VL.1996.545307)):

- **Panoramica:** un riquadro per portale, con quante edizioni, quante importate e quante seguite. Un clic sceglie il
  portale.
- **Faccette:** stato (importate, seguite, da importare, non più elencate), portale, gruppo, tipo di fonte, secolo.
  Il secolo si ricava dal periodo dichiarato: «sec. XIII», «1266-1270». Ogni valore mostra quante edizioni restano
  scegliendolo, così non si finisce in un elenco vuoto ([Yee et al. 2003](https://doi.org/10.1145/642611.642681)).
  Un secondo clic toglie il filtro.
- **Filtri attivi** come etichette rimovibili, e «Togli tutti i filtri».
- **Ricerca** per titolo, sigla, curatore e fonte. Arriva anche dall'indirizzo (`&q=…`), per esempio dalla notifica
  di un'importazione non riuscita.
- **Ordine:** importate e seguite prima (predefinito), per titolo, per periodo.
- **Pagine da 25.**
- **Azioni come icone** rotonde con nome accessibile e suggerimento: segui ogni notte (campanella, premuta o no) e
  importa o aggiorna (freccia o giro). Si ripetono su ogni riga: per questo sono solo icone.

Codice: `frontend/src/catalogo.ts` per faccette, conteggi, secoli, ordine e pagine; `CatalogoEdizioni.vue`.

## Che cosa manca

- Notifiche per email: oggi solo nel portale.
- Verifica dell'usabilità con gli storici (REQ-CMP-11), anche per la nuova navigazione.
