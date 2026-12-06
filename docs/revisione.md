# Revisione delle fonti

*Medieval Sources Network – opera di Alessandro De Troia (ORCID [0009-0004-0661-6516](https://orcid.org/0009-0004-0661-6516)).*

La coda di revisione raccoglie le anomalie trovate dai controlli, edizione per edizione o sull'intera base
(REQ-VAL-G4). Ogni anomalia ha una decisione predefinita applicata quando il controllo la trova.

## Chi vede, chi segnala, chi decide (REQ-VAL-G5)

| Azione | Chiunque | Con un account | Amministratore |
|---|:-:|:-:|:-:|
| Vedere edizioni, anomalie, segnalazioni, statistiche, controlli | sì | sì | sì |
| Segnalare che cosa fare di un'anomalia (decisione + motivazione), cambiarla o ritirarla | | sì | sì |
| Decidere un'anomalia, decidere in blocco | | | sì |
| Rieseguire i controlli (tutti o di una sola edizione) | | | sì |
| Decidere l'esito dell'edizione | | | sì |
| Importare fonti e aggiornarle dai portali (REQ-CON-09) | | | sì |

Ogni persona ha al più una segnalazione per anomalia: inviarla di nuovo la aggiorna. Le segnalazioni restano anche
dopo la decisione, come storia. L'amministratore filtra la coda su «segnalate, da decidere» e con «Usa» parte da una
segnalazione: stessa decisione, motivazione che cita chi l'ha proposta. La decisione registra chi l'ha presa.

API: `POST /api/anomalie/<id>/segnala/` con `{decision, reason}` o `{ritira: true}` (accesso richiesto);
`POST /api/anomalie/<id>/decide/`, `POST /api/anomalie/decidi-in-blocco/`, `POST /api/versioni/<id>/ricontrolla/`,
`POST /api/controlli/` solo amministratori; `GET /api/anomalie/?segnalate=true`.

## Statistiche di qualità di un'edizione (REQ-VAL-G6)

Scegliendo un'edizione, sotto il suo esito compare «Qualità della fonte»
(`GET /api/versioni/<id>/statistiche/`, calcolata una volta e tenuta finché l'edizione non si rielabora):

- **indicatori della valutazione** con il loro livello;
- **documenti**: quanti, quanti datati, anni coperti, frasi;
- **menzioni**: per documento, quante lette nel testo e quante inferite, certezza, quante riviste;
- **persone, luoghi, gruppi**: schede, quota identificata con un archivio di autorità (le chiavi interne della
  fonte non contano), luoghi con coordinate, schede citate una sola volta, provvisorie, le più citate;
- **relazioni**: quelle dichiarate dalla fonte e la rete delle persone per co-presenza nella frase (legami,
  densità, parti separate, quota nella parte maggiore, persone senza legami);
- **archivi di autorità** usati e ciò che il **connettore** ha registrato all'importazione.

Sopra le schede, avvertenze a frasi fisse quando un valore passa una soglia dichiarata in
`frontend/src/qualita.ts` (per esempio meno della metà dei documenti datati, più della metà delle menzioni
inferite, meno del 20% delle persone identificate, più del 70% citate una sola volta, parte maggiore della rete
sotto il 30%). Non sono un giudizio sull'edizione: dicono che cosa le reti possono dire con questi dati.

Le dimensioni seguono la distinzione tra qualità intrinseca e qualità per l'uso (Wang, Strong 1996,
[doi:10.1080/07421222.1996.11518099](https://doi.org/10.1080/07421222.1996.11518099)); l'attenzione a
frammentazione e schede citate una volta viene dalla verifica dell'affidabilità delle misure di centralità con fonti
storiche frammentarie (Düring 2016, [doi:10.1093/oso/9780198748519.003.0011](https://doi.org/10.1093/oso/9780198748519.003.0011)).
