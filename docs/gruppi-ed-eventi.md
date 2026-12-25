# Appartenenze ai gruppi ed eventi con più partecipanti

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

Nota per REQ-MOD-04. Dire che qualcuno faceva parte di un ordine, di una famiglia o di una fazione è un'interpretazione.
Il portale la registra come tale: la scrive uno studioso, con un ruolo, un periodo e i passi che la sostengono. **Nessun
modulo ne crea**, e il portale non la propone mai a partire dalla co-presenza o da una comunità calcolata.

## Quanto è sostenuta

Ogni passo aggiunto a un'appartenenza è un **indizio**, con il suo tipo e una nota che dice che cosa prova.

| Tipo di indizio | Basta da solo? |
|---|---|
| il passo lo dice («frater de ordine Predicatorum») | sì |
| agisce per il gruppo | no |
| servizio prestato | no |
| titolo | no |
| giuramento o omaggio | no |
| altro indizio, da spiegare | no |

Dai soli indizi a favore il portale ricava quattro casi:

- **detta da un passo**: almeno un passo lo dice in modo esplicito;
- **più indizi concordi**: nessun passo lo dice, ma ci sono indizi di natura diversa in passi diversi;
- **un solo tipo di indizio**: lo stesso titolo in dieci atti resta un titolo;
- **senza indizi**: nessun passo delle versioni in uso la sostiene.

La certezza può essere alta solo nei primi due casi, e solo se nessun passo la contraddice. Un indizio **contrario** si
aggiunge allo stesso modo, si vede accanto all'appartenenza e riporta a media una certezza alta.

La struttura viene dalla prova dell'appartenenza nel diritto penale: ruolo, periodo, più indizi, nessun automatismo
([Cass. pen., Sez. Un., n. 33748/2005](https://www.lumsa.it/sites/default/files/UTENTI/u1502/Giurisprudenza_Concorso%20esterno.pdf);
n. 36958/2021, letta attraverso [Apollonio 2021](https://www.giustiziainsieme.it/print/articolo_pdf?id=1999)). Dalla
criminologia viene la distinzione tra gruppi e comunità calcolate
([Campana e Varese 2022](https://doi.org/10.1016/j.socnet.2020.03.002)). Si prende la struttura, non la soglia: il
giudice decide una colpa, lo storico la spiegazione più probabile
([bibliografia-centri-di-potere.md](bibliografia-centri-di-potere.md)). La regola «natura diversa, in passi diversi» è una
scelta del portale, non della giurisprudenza, e va discussa con gli storici.

## Ruolo e periodo

I ruoli sono quattro: membro, guida, chi ha un ufficio nel gruppo, chi contribuisce dall'esterno (un alleato, un
prestatore). Accanto si scrive il nome che usa la fonte («magister»).

Il periodo può restare aperto da un lato e vuole una nota che dica da dove viene. Se manca, si mostra l'arco dei passi a
favore, con le parole «attestata nei passi»: dice quando se ne parla, non quanto durò.

## Registrare, modificare, ritirare

Lo fa un amministratore.

- **Dal Lettore**: si sceglie una menzione, poi «Registra l'appartenenza a un gruppo». Se l'appartenenza c'è già, il passo
  le si aggiunge come indizio.
- **Dalla scheda**, sezione Relazioni: si vedono le relazioni «appartiene a» e «è re, duca o capo di» già lette nei passi
  ([relazioni-dalle-fonti.md](relazioni-dalle-fonti.md)). Registrarne una la convalida anche come relazione. Rifiutata in
  seguito la relazione, l'indizio non conta più.

Un'appartenenza sbagliata si **ritira** con il motivo: resta scritta e si può ripristinare. Ogni passaggio sta nella sua
storia. L'ultimo indizio a favore non si toglie.

## Gli eventi

Una battaglia, un assedio, un'assemblea, un concilio, un giuramento collettivo, una congiura, un trattato, una cerimonia o
un processo si registrano dal Lettore, scegliendo i partecipanti tra le persone e i gruppi citati nel passo. Di ciascuno si
dicono il ruolo e, se il testo lo dice, da che parte sta. Un altro passo, anche di un'altra fonte, può aggiungere
partecipanti allo stesso evento.

Ogni partecipazione è l'affermazione di un passo, come nel modello a fattoidi
([Bradley e Short 2005](https://doi.org/10.1093/llc/fqi022)). Gli atti sono eventi a parte, con i loro ruoli
([titoli-e-ruoli.md](titoli-e-ruoli.md)). Partecipare allo stesso evento non è un indizio di appartenenza.

## Che cosa si vede

Nella scheda di una persona ci sono i suoi gruppi, in quella di un gruppo i membri; gli eventi sono nelle schede di chi vi
partecipa e del luogo. Chi non ha un account legge le appartenenze attive e sostenute da almeno un passo, senza note e senza
nomi di chi le ha scritte.

Quando una fonte si rilegge o ne arriva una versione nuova, indizi e partecipazioni seguono il loro passo
([versioni-e-schema.md](versioni-e-schema.md)). Se il passo non c'è più, l'indizio resta scritto con il testo di allora, non
conta, e gli amministratori ricevono una notifica.

## Attivazione

La base di dati va migrata (`prosopography/0011`, poi `factoids/0011`). Le appartenenze scritte prima
dall'amministrazione restano, e risultano «senza indizi» finché non se ne aggiunge uno.

## Limiti

- Appartenenze ed eventi **non creano legami** nelle reti e non stanno nell'API pubblica.
- Un gruppo non può essere membro di un altro gruppo.
- Dal Lettore si registrano solo partecipanti marcati nel passo.
- Una scheda di gruppo nuova si crea proponendo una marcatura, non da qui.
- Due passi che copiano la stessa notizia contano come due: l'indipendenza delle fonti la giudica chi registra.
- Le definizioni di ruoli, indizi ed eventi sono del portale; le traduzioni aspettano la revisione di studiosi.

## API

- `GET /api/appartenenze/?scheda=<id>`, `possibili/?scheda=<id>`, `vocabolario/`;
- `POST /api/appartenenze/`, `PATCH /api/appartenenze/<id>/`, e `indizi/`, `togli-indizio/`, `ritira/`, `ripristina/`;
- `GET /api/eventi/?scheda=<id>` o `?q=<nome>`; `POST /api/eventi/`, `PATCH /api/eventi/<id>/`, `partecipanti/`,
  `togli-partecipante/`.

## File

- `backend/rfm/appartenenze.py`, `backend/rfm/config/appartenenze.json`: regola e vocabolario;
- `backend/apps/factoids/appartenenze.py`, `eventi.py`; `backend/config/gruppi_ed_eventi.py`: servizi e API;
- `frontend/src/components/AppartenenzeScheda.vue`, `EventiScheda.vue`, `NuovaAppartenenza.vue`, `NuovoEvento.vue`;
- prove: `test_appartenenze.py` (unitarie e di integrazione), `frontend/tests/gruppi-ed-eventi.test.ts`.
