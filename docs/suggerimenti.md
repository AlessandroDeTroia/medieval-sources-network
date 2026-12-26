# Suggerimenti di chi consulta il portale (REQ-UI-67)

Richiesta di Alessandro De Troia del 26 dicembre 2026. La pagina `/suggerimenti` è aperta a tutti, in ogni installazione
e nelle quattro lingue. I visitatori la trovano nel menu; chi ha un account, che ha
il menu già pieno, e chi arriva a un portale del tutto riservato la trovano nel piè di pagina.

Si indicano nome, cognome, indirizzo email e testo (5000 caratteri al più); l'istituto è facoltativo.

## Chi li legge

Gli amministratori ricevono una notifica sulla campanella, senza i dati di chi scrive, e leggono i suggerimenti in
Amministrazione → Suggerimenti. Da lì li segnano come letti, rispondono con il proprio programma di posta e li
cancellano. **Il portale non spedisce email**: né un avviso agli amministratori né una conferma a chi scrive.

Sono dati personali: si cancellano a mano quando non servono più. Con il suggerimento se ne va anche la notifica; nelle
copie di sicurezza resta fino alla loro scadenza ([privacy.md](privacy.md)).

## Contro lo spam

Nessuna immagine da riconoscere e nessun servizio esterno, che riceverebbe i dati di chi consulta il portale. Ci sono
quattro difese:

1. **Un calcolo del browser.** Al momento dell'invio il server dà l'impronta SHA-256 di un numero scelto a caso sotto
   200.000 e il browser lo cerca provandoli uno per uno. Il numero trovato vale una volta sola e per dieci minuti. È la
   «prova di lavoro» proposta contro la posta indesiderata da Dwork e Naor (1993,
   [doi:10.1007/3-540-48071-4_10](https://doi.org/10.1007/3-540-48071-4_10)). I CAPTCHA visivi sono spesso difficili anche
   per le persone (Bursztein et al. 2010, [doi:10.1109/SP.2010.31](https://doi.org/10.1109/SP.2010.31)).
2. **Una casella trappola**, nascosta alle persone: chi la riempie è un programma.
3. **Un limite per indirizzo IP**: 10 invii all'ora, anche se rifiutati, modificabili con `MSN_LIMITE_SUGGERIMENTI` in
   `.env`. L'indirizzo si conta in memoria e non si conserva.
4. **Il token CSRF**, come per l'accesso: un altro sito non può inviare al posto di chi lo visita.

**Limiti.** Ferma i programmi generici che compilano i moduli dei siti, non una persona che scrive a mano né un programma
fatto apposta per questo portale, che resta contenuto dal limite per indirizzo. Senza JavaScript non si può inviare, come
per il resto del portale.

## API

| Indirizzo | Chi | Che cosa |
|---|---|---|
| `GET /api/suggerimenti/prova/` | tutti | una prova nuova: sale, impronta, massimo e gettone firmato |
| `POST /api/suggerimenti/invia/` | tutti | i dati, con `gettone` e `numero` |
| `GET /api/suggerimenti/ricevuti/` | amministratori | l'elenco, 50 per pagina; `?da_leggere=1` |
| `PATCH`, `DELETE /api/suggerimenti/ricevuti/<id>/` | amministratori | `{"letto": true}` o cancellazione |

Codice: `backend/apps/feedback/`; `frontend/src/antispam.ts`, `SuggerimentiView.vue`, `SuggerimentiRicevuti.vue`.
