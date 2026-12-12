# Regesta Imperii: dove si trovava il sovrano

Il modulo `regesta-imperii` porta nelle schede dei sovrani le loro **presenze datate**: il luogo e i giorni in cui un
atto è stato emesso secondo i [Regesta Imperii](https://www.regesta-imperii.de/) (Akademie der Wissenschaften und der
Literatur Mainz). Il luogo di emissione dice dove si trovava la corte; messe in ordine di data, le presenze danno
l'itinerario (REQ-CON-06, REQ-ARR-23, REQ-ANA-24).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

## Da dove vengono i dati

Il sito dei Regesta oggi non si lascia leggere da un programma: ogni richiesta automatica incontra una verifica
anti-robot, e l'interfaccia di dati descritta da Westrich e Weber (2018) non risponde più. Il portale non aggira la
verifica.

Usa invece i regesti già raccolti, datati e localizzati da Müller-Crepon, Neupert-Wentz, Kokkonen e Møller per il loro
studio sugli itinerari dei sovrani dal 919 al 1519 ([2025](https://doi.org/10.1111/ajps.70047)). Sono pubblicati come
dati di replica sul Dataverse della rivista ([doi:10.7910/DVN/PZ2VKQ](https://doi.org/10.7910/DVN/PZ2VKQ)), file
`regesta_raw.rds`: 115.258 regesti letti dal sito dei Regesta il 14 gennaio 2022. Per ognuno ci sono:

- il sovrano;
- il primo e l'ultimo giorno possibili;
- il luogo normalizzato, con coordinate e identificativo GeoNames;
- il codice del regesto, che dà il collegamento `https://www.regesta-imperii.de/id/<codice>`.

Gli autori hanno verificato i dati e il codice presso il Cornell Center for Social Sciences, come richiede la rivista.

**Licenza.** I Regesta Imperii sono sotto CC BY 4.0. Il dataset di replica invece non dichiara una licenza, e il
Dataverse invita a contattare gli autori prima di usarlo. Il file resta quindi fuori da git (come tutte le fonti) e
fuori dalla versione dimostrativa, che non mostra presenze; prima di ridistribuire le presenze serve il permesso
degli autori.

**Limiti.**

- Ci sono solo i re e gli imperatori studiati dagli autori: per il XIII secolo Ottone IV, Federico II e Rodolfo I.
  Corrado IV, Manfredi e Corradino non compaiono come emittenti.
- Non ci sono le persone nominate nei regesti, né il testo del regesto.

## Che cosa fa il modulo

1. **Legge i regesti** (`rfm.regesta.leggi_righe`). Le date restano quelle scritte nel regesto, nel calendario
   della fonte: il file R contiene giorni contati dal 1° gennaio 1970, e il modulo fa il conto all'indietro con la
   stessa aritmetica, così `1292-05-10` torna `1292-05-10`. La precisione si ricava dall'ampiezza:
   - giorno, mese, anno, se l'ampiezza è esattamente uno di questi;
   - intervallo, in tutti gli altri casi.

   Un regesto senza luogo non è una presenza: si conta e si scarta (18.934 su 115.258).
2. **Collega il sovrano alla scheda** che ha lo stesso elemento Wikidata. La corrispondenza tra il nome nei dati e il
   QID è in `rfm/config/regesta.json`. I QID sono stati verificati attraverso le pagine «… (HRR)» della Wikipedia
   tedesca e l'authority GND su lobid.org.
3. **Collega il luogo a una scheda luogo** del portale, in quest'ordine:
   - *GeoNames*: lo stesso identificativo. Il comando con `--geonames` aggiunge prima ai luoghi con un QID gli
     identificativi GeoNames di Wikidata (P1566). Li mette accanto a quelli della fonte, che non tocca, e in una nuova
     lettura toglie solo quelli che aveva aggiunto lui. Wikidata ne dà spesso più d'uno per lo stesso luogo, per
     esempio il comune e la città.
   - *Nome e distanza*: lo stesso nome normalizzato (o una variante della scheda), entro 10 km.
   - *Vicinanza*: un solo luogo del portale entro 1,5 km. Serve perché i Regesta scrivono i nomi in tedesco o in latino
     («Syrakus», «Reate», «Florenz»). Non basta da sola quando il regesto nomina una regione: «Kampanien» ha le
     coordinate del centro della Campania, lontane da ogni città, e infatti non si collega per vicinanza.

   Il metodo usato e la distanza restano scritti nel dato. Senza collegamento, la presenza conserva il nome e le
   coordinate del regesto.
4. **Segnala i regesti incompatibili**: due regesti dello stesso sovrano datati allo stesso giorno in luoghi a più di
   60 km. Il modulo non sceglie quale sia giusto, perché la causa può essere diversa:
   - un errore di data;
   - un atto emesso a nome del sovrano altrove;
   - una data d'azione diversa dalla data di emissione;
   - un luogo geolocalizzato male.
5. **Costruisce le tappe** (`rfm.regesta.tappe`), seguendo la ricostruzione degli itinerari di Opitz, Born, Nastase e
   Pultar ([2019](https://doi.org/10.1145/3322905.3322921)).
   - Unisce i regesti consecutivi nello stesso luogo: la scheda luogo collegata, altrimenti GeoNames o il nome.
   - Una tappa va dal primo all'ultimo giorno attestato e si interrompe dopo 30 giorni senza regesti, perché di quel
     tempo non si sa nulla.
   - Un regesto datato solo al mese, all'anno o a un intervallo rende la tappa incerta.

## Dove si vede e chi decide

Le presenze sono **dati esterni informativi** (`DatoEsterno` di tipo `presenza`, archivio `regesta-imperii`), distinti
dalle fonti: non entrano nella base comune e non diventano fattoidi.

Nella scheda del sovrano la sezione «Dove era, secondo i Regesta Imperii» le mostra per anno, in tappe. Ogni tappa
riporta:

- le date;
- il luogo del portale, oppure il nome del regesto;
- i collegamenti ai regesti;
- le avvertenze: data incerta, luogo per vicinanza, regesti in contrasto.

Un amministratore può rifiutare una presenza con una motivazione. Le presenze rifiutate non compaiono, e una nuova
importazione conserva le decisioni (REQ-ARR-20).

L'API dà `GET /api/entita/<id>/presenze/` (presenze e tappe); `GET /api/entita/<id>/esterni/` resta per i dati di
Wikidata.

## Come si avvia

Dalla pagina **Amministrazione**, sezione «Arricchimenti» (solo amministratori, REQ-ARR-25):

1. si legge l'avviso sulla licenza dei dati e sui limiti;
2. si carica `regesta_raw.rds` (o il CSV) e si scelgono gli anni;
3. si avvia: il lavoro va in coda e il registro mostra i conteggi, o l'errore.

Il file resta nell'archivio delle fonti, in `_archivi-esterni/regesta-imperii/`, con il nome dato dall'impronta
SHA-256.

Dal terminale:

```
python manage.py importa_regesta data/regesta_raw.rds --da 1190 --a 1270 --geonames
```

Il file `.rds` si legge senza dipendenze in più con `rfm/rds.py`, un lettore minimo del formato di serializzazione di R
(manuale «R Internals», sezione 1.8) limitato a ciò che serve per una tabella: sui due file dei dati di replica dà gli
stessi valori, cella per cella, del pacchetto `rdata`. Si può passare anche un CSV con le stesse colonne.

## Prova sui dati veri

Prova fatta il 12 dicembre 2026 su una copia temporanea della base dimostrativa, poi cancellata. Anni 1190–1270.

**Presenze importate: 3.726.** 3.281 sono di Federico II, 445 di Ottone IV. Gli altri sovrani del periodo non hanno
una scheda nel portale.

**GeoNames da Wikidata.** Identificativi aggiunti a 142 luoghi; 114 avevano già quelli della fonte; 45 non ne hanno.

**Collegamento dei luoghi.**

| Metodo | Regesti | Coppie diverse luogo del regesto–scheda |
|---|---|---|
| GeoNames | 272 | 18 |
| Nome e distanza | 977 | 47 |
| Vicinanza | 90 | 11 |
| Non collegati | 2.387 | — |

- *GeoNames*: tutte giuste, anche tra nomi diversi («Rom»–Roma, «Neapel»–Napoli, «Apulien»–Puglia).
- *Nome e distanza*: tutte giuste; le distanze vanno da 0,1 a 2,9 km.
- *Vicinanza*: 10 giuste su 11 («San Germano»–San Germano/Cassino, «Syrakus»–Siracusa, «Reate»–Rieti,
  «Florenz»–Firenze). Una è sbagliata: il regesto dice Treviso e il portale ha solo la Marca Trevigiana, con le
  coordinate di Treviso. Per questo la vicinanza si mostra sempre come avvertenza.
- *Non collegati*: quasi tutti luoghi che il portale non ha (Hagenau, Augsburg, Parma, Speyer, Norimberga), più alcuni
  con nomi e identificativi diversi da quelli del portale (per esempio «Tarent»).

**Capitanata.** 207 regesti a Foggia, 25 a Lucera, 40 ad Apricena, 43 a Orta Nova, 10 a Troia, 5 a Castel Fiorentino.

**Regesti incompatibili: 69.** Un esempio istruttivo: il 3–4 ottobre 1220 alcuni regesti mettono Federico II presso il
fiume Reno e altri a Bologna. Nei dati il «Rhein» del 3 ottobre è stato geolocalizzato sul Reno nei Paesi Bassi, e il
«Reno» del 4 ottobre in un punto del fiume a più di 70 km da Bologna. Con ogni probabilità si tratta del Reno presso
Bologna. La segnalazione non corregge, ma porta lo studioso a guardare.

## Riferimenti

- Westrich V., Weber Y. (2018), Der Weg zu den Forschungsdaten. Ein Beispielguide für die Nutzung der REST-Schnittstelle
  der Regesta Imperii mithilfe von Python, *Mittelalter. Interdisziplinäre Forschung und Rezeptionsgeschichte* 1,
  pp. 67–87, https://mittelalter.hypotheses.org/11794.
- Opitz J., Born L., Nastase V., Pultar Y. (2019), Automatic Reconstruction of Emperor Itineraries from the Regesta
  Imperii, *Proceedings of DATeCH 2019*, ACM, https://doi.org/10.1145/3322905.3322921.
- Müller-Crepon C., Neupert-Wentz C., Kokkonen A., Møller J. (2025), Rulers on the road: Itinerant rule in the Holy
  Roman Empire, AD 919–1519, *American Journal of Political Science*, https://doi.org/10.1111/ajps.70047; dati di
  replica https://doi.org/10.7910/DVN/PZ2VKQ.
- Schulz J. (2017), Regesta Imperii online, *RIDE* 6, https://doi.org/10.18716/ride.a.6.5.

Letti per intero: la guida di Westrich e Weber; il README e il codebook dei dati di replica. Degli altri ho letto la
pagina dell'editore e il riassunto.
