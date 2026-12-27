# Informativa sulla privacy e note legali

Il piè di pagina ha una riga sola (REQ-UI-52). A sinistra c'è la citazione del portale per esteso (REQ-UI-55): se non ci
sta si accorcia alla vista, e l'icona accanto la copia intera negli appunti (`CITAZIONE_TESTO` in
`frontend/src/crediti.ts`). Sotto i 760 px ha una riga sua, sopra i collegamenti. A destra ci sono CESURA, Suggerimenti (`/suggerimenti`, [suggerimenti.md](suggerimenti.md); solo quando non è nel menu), Come citare (`/come-citare`), Note legali (`/note-legali`, con
crediti e licenze) e Privacy (`/privacy`). Le quattro pagine si leggono sempre senza accesso, anche con il portale del tutto
riservato, e non entrano negli indici dei motori di ricerca. I crediti restano anche nella banda in cima a ogni pagina.

## L'informativa

Richiesta del 23 dicembre 2026 (REQ-UI-51). Il testo è in `frontend/src/views/PrivacyView.vue`; titolare, contatto e data in `frontend/src/crediti.ts`
(`PRIVACY`). È una bozza ricavata dal codice, da far verificare a chi segue la privacy. Le versioni in inglese, tedesco e
francese dicono che fa fede il testo italiano.

Chi cambia una di queste cose aggiorna anche il testo e la data:

| Che cosa dice | Da dove viene |
|---|---|
| Registro delle richieste senza indirizzi IP (REQ-NF-21) | `log_format senza_indirizzi` in `frontend/nginx.conf`; sta nei registri di Docker. Gunicorn non registra le richieste. Caddy lo fa solo se nel Caddyfile c'è `log`: non aggiungerlo, o cambiare il testo |
| Indirizzo IP contato per un minuto, e per un'ora per i suggerimenti | `config/accesso.py`, `apps/feedback/api.py`, `DEFAULT_THROTTLE_RATES` in `config/settings.py` |
| `csrftoken` (un anno), `sessionid` (due settimane), `messages` | valori predefiniti di Django |
| `msn-tema` | `frontend/src/tema.ts` |
| `msn-lingua` | `frontend/src/lingua.ts`, [lingue.md](lingue.md) |
| `msn-esplora` | `frontend/src/spazi.ts`: scritta solo quando si trascina un bordo o si apre o chiude un pannello |
| Account e ciò che resta dopo l'eliminazione | `CASCADE` e `SET_NULL` verso l'utente nei modelli; nome utente scritto in `resp` e nella storia delle schede |
| Notifiche | `TENERE` in `apps/notifications/servizi.py` |
| Chiavi dell'API | `apps/publicapi/models.py`, [api-pubblica.md](api-pubblica.md) |
| Suggerimenti: che cosa si conserva, chi li legge, cancellazione a mano | `apps/feedback/models.py`, [suggerimenti.md](suggerimenti.md) |
| OpenStreetMap | `frontend/src/components/PlacesMap.vue` |
| Copie su Google Drive | `scripts/copia_notturna.sh`, [installazione.md](installazione.md) |
| Server di Aruba in Italia | [installazione.md](installazione.md), «Aruba Cloud VPS»: chi installa altrove cambia il testo |
