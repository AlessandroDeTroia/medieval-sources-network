# Date ereditate: una linea del tempo piena, e che cosa costa

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

## Il requisito (REQ-ARR-26)

Ogni frase, paragrafo e documento ha una data. Se non ne ha una propria, la eredita dal livello sopra:

| Livello | Da dove viene la data |
|---|---|
| segmento (frase o paragrafo) | data propria, quando il testo la dà e un amministratore l'accetta; vale anche per i fatti detti nel passo ([tre-date.md](tre-date.md)) |
| documento | data dell'atto o della sezione, dalla fonte |
| fonte | periodo coperto dall'opera: i fatti narrati o gli atti registrati |
| raccolta | periodo coperto dalla raccolta; con più raccolte, l'intervallo che le contiene tutte |

Si prende il primo livello che ha una data. La data dice sempre da dove viene («propria», «dalla fonte», «dalla
raccolta») e chi dichiara il periodo.

**Che cosa non si eredita mai.**

- **La data di redazione dell'opera.** Dice quando l'autore scriveva, non quando accadeva ciò che racconta. Saba
  Malaspina finisce di scrivere il 29 marzo 1285 e racconta gli anni dal 1250 al 1285; la redazione si conserva e si
  mostra, ma non passa ai capitoli.
- **L'anno della pubblicazione moderna dell'edizione e la data d'importazione nel portale.** Non sono date storiche.
- **Un periodo indovinato.** Il periodo coperto viene dal catalogo del portale (per esempio «1266-1270» per il
  quarto volume dei Registri angioini) oppure si scrive nel pannello Django, Fonti → «Datazione dell'opera», sempre con
  chi lo dice. Un «sec. XIII» non diventa 1201–1300 da solo.

## Perché farlo: le date che mancano

Nella base dimostrativa:

- **Cronache.** Lo Pseudo-Iamsilla e Saba Malaspina non hanno nessun capitolo datato.
- **Registri.** Nel quarto volume dei Registri angioini ha una data propria il 15% dei documenti (192 su 1.261).

Non è un'anomalia del portale. Tra la conquista normanna e il 1307 meno del 10% delle carte inglesi superstiti porta una
data ([Tilahun et al. 2012](https://doi.org/10.1214/12-AOAS566), che stimano la data dal testo). Per lo stesso motivo,
nel progetto sulla Scozia medievale non si è potuta studiare la diffusione di una clausola attraverso la rete nel
tempo (Hammond 2014). Con le date ereditate la linea del tempo si riempie: ogni menzione ha un posto, anche se largo.

## I problemi per l'analisi

Il portale li rende visibili invece di nasconderli. Sono sei.

### 1. La data di un'opera si spalma uniforme su tutti i suoi anni

Il periodo si pesa con il peso aoristico: un intervallo di n anni pesa 1/n in ciascuno
([Ratcliffe 2000](https://doi.org/10.1080/136588100424963); [Crema 2012](https://doi.org/10.1007/s10816-011-9122-3)).
Il peso aoristico ricostruisce bene la distribuzione d'insieme. Ashby e Bowers lo confrontano con le alternative e
trovano che, con la scelta casuale, è il metodo più vicino al vero, mentre prendere il primo o l'ultimo giorno è
«attivamente fuorviante» ([Ashby e Bowers 2013](https://doi.org/10.1186/2193-7680-2-1)). Ma lo stesso studio ricorda
due cose: più l'intervallo è largo, più il peso di ciascun caso si avvicina a zero; e già con intervalli oltre quattro
unità la scelta del metodo pesa sul risultato.

Una data ereditata è l'intervallo più largo che ci sia. **Esempio:** i 1.069 documenti non datati del quarto volume dei
Registri prendono «1266–1270» e mettono circa 214 documenti in ognuno dei cinque anni. Nei documenti con data propria
il picco è nel 1270 (158 documenti contro 8 nel 1266 e 7 nel 1268); con le ereditate sopra, la linea è quasi piatta.

**Nel portale:** nella linea del tempo le ereditate stanno sopra i datati, nello stesso colore ma più chiare e
tratteggiate. Un valore più chiaro, la trasparenza e la sfocatura si leggono come «meno certo»; un colore diverso no
([MacEachren et al. 2012](https://doi.org/10.1109/TVCG.2012.279)).

### 2. Legami fuori dal tempo

Chi è citato insieme nell'opera finisce nello stesso periodo anche se è vissuto in tempi diversi. Un'opera che copre
cinquant'anni mette in ogni anno le stesse persone e gli stessi legami: le reti di due anni lontani diventano uguali.

**Esempio (prova sui dati veri, sotto):** lo Pseudo-Iamsilla eredita «1210–1258», e la rete del 1255–1258 conta 266
persone. Di quelle con le date di vita su Wikidata, 19 su 54 erano già morte prima del 1255: Innocenzo III (1216),
Ottone IV (1218), Gregorio IX (1241).

Aggregare una rete temporale in finestre perde già l'ordine dei contatti
([Holme e Saramäki 2012](https://doi.org/10.1016/j.physrep.2012.03.001)), e la scelta delle finestre cambia ciò che si
vede ([Moody, McFarland e Bender-deMoll 2005](https://doi.org/10.1086/421509)). Una data ereditata è una finestra
imposta dall'opera, non scelta dallo studioso.

### 3. Il tempo del racconto, il tempo della scrittura, gli strati del testo

Il periodo coperto è il tempo dei fatti secondo il curatore o il catalogo. Dentro un'opera:

- un passo può raccontare anni prima o dopo (antefatti, ricordi, profezie);
- l'opera stessa può avere strati di tempi diversi.

**Esempio:** la «Historia» dello Pseudo-Iamsilla porta nel titolo tradizionale gli anni 1210–1258. Secondo Delle Donne
(2015), però, è una silloge elaborata all'inizio del Trecento che mette insieme tre cronache precedenti:

- una che arrivava all'estate del 1255;
- una databile all'inizio del 1257;
- l'opera di Saba Malaspina, riscritta.

Dare a ogni capitolo «1210–1258» tace tutto questo. È lo stesso problema che i progetti di basi di carte medievali
affrontano quando modellano date imperfette ([De Tré e Deploige 2016](https://doi.org/10.1515/itit-2015-0031)).

**Nel portale:** copertura e redazione sono due campi separati; si eredita solo la copertura; la nota dice chi la
dichiara.

### 4. Le date larghe decidono la forma della rete

Le date proprie sono poche e strette, le ereditate molte e larghe. Quando si mescolano, la rete del periodo è quasi
tutta fatta di ereditate.

**Esempio:** nel 1268 la rete con le sole date proprie ha 4 persone; con le ereditate 2.120, e il 98,5% del peso viene
da date ereditate. Nel 1270, dove le date proprie abbondano, la quota scende al 48%.

**Nel portale:** accanto alla rete si scrive la quota del peso che viene da date ereditate, con i documenti e
l'origine. Oltre la metà l'avviso diventa rosso: «è soprattutto la forma delle opere, non del periodo». La quota entra
anche nella scheda esportata.

### 5. Il rischio di circolarità

Una data ereditata non può servire a datare né a controllare.

- Il controllo «menzione dopo la morte» confronta la data del documento con Wikidata. Con le ereditate darebbe falsi
  allarmi: la cronaca datata «1270–1280» solo per eredità non dice che Manfredi era vivo nel 1270.
- La concordanza tra documenti di edizioni diverse confronta le date. Con le ereditate troverebbe coppie che hanno solo
  lo stesso volume in comune.

**Nel portale:** i controlli e le proposte di concordanza leggono solo le date proprie (un test lo verifica).

### 6. Il doppio conteggio

Due edizioni della stessa opera ereditano lo stesso periodo e mettono due volte le stesse menzioni negli stessi anni.
Vale anche senza date ereditate, ma con esse si vede in ogni anno. Le concordanze accettate serviranno a contarle una
volta sola (REQ-VAL-32).

## Come si usano

- **Linea del tempo:** le ereditate ci sono sempre, in chiaro e tratteggiate, con la spiegazione nella didascalia.
- **Periodo:** entrano solo se si sceglie «+ date ereditate», sopra la linea del tempo (parametro `date=ereditate` nell'indirizzo e
  nell'impronta delle reti salvate), oppure da sole quando nell'ambito sono più delle date proprie e si sceglie un periodo:
  un avviso lo dice e permette di toglierle (REQ-UI-65). Con la scelta accesa, i cinque problemi si leggono accanto alla scelta.
- **Rete calcolata:** accanto alla rete, la quota del peso ereditato e da dove viene.
- **Lettore:** un documento senza data propria mostra la data ereditata, da quale livello e chi la dichiara.
- **Persona nel tempo:** la linea della persona comprende le ereditate solo se sono accese, e allora è tratteggiata.

**Consiglio.** Le ereditate servono a vedere dove si colloca un'opera e che cosa resta fuori dal periodo. Per i
confronti tra anni e per le reti dinamiche conviene restare alle date proprie, oppure leggere la quota del peso
ereditato prima di trarre conclusioni.

## Il periodo della fonte inferito dai connettori (REQ-ARR-30)

Richiesta di Alessandro De Troia del 15 dicembre 2026. Il periodo coperto della fonte è il livello da cui eredita
la maggior parte dei documenti. Prima arrivava solo dal catalogo del portale o da chi lo scriveva a mano. Ora lo
ricava anche ogni connettore dal file, mentre lo legge (`rfm/datazione_fonte.py`).

**Ordine.** Si prende la prima di queste fonti che dà un risultato:
1. **l'intestazione TEI dell'opera**:
   - periodo coperto: le date dell'ambientazione (`profileDesc/settingDesc`), quelle dichiarate come periodo
     (`date[@type='coverage' | 'temporal' | 'period' | 'periodo' | 'copertura']`) e il periodo nella
     classificazione (`textClass//term[@type='period']`);
   - redazione: la data di creazione dell'opera (`profileDesc/creation`) o, in mancanza, quella del testimone
     manoscritto (`origDate` in `msDesc` o `history`);
   - non si guardano mai pubblicazione, edizione moderna, revisioni e codifica;
2. **gli anni dichiarati dall'edizione a stampa**, per esempio «IV (1266-1270)» nel volume dei Registri;
3. **le date dei documenti**, dal più antico al più recente;
4. **le date marcate nel testo**, per le opere narrative senza documenti.

**Come si leggono le date.** Prima gli attributi normalizzati di TEI (`@when`, `@notBefore`, `@notAfter`,
`@from`, `@to` e le varianti `-iso`), altrimenti gli anni scritti nel contenuto:
- un anno vale dal 1° gennaio al 31 dicembre, un mese dal primo all'ultimo giorno;
- gli estremi scritti al contrario si raddrizzano;
- le date fuori dagli anni plausibili della politica (`date_bounds`, oggi 500–1600) si scartano e si contano.

**Per connettore.**
- **Textor**: l'intestazione del corpus e, se il testo è uno solo, anche la sua. In una raccolta con più testi, le
  date di creazione di ciascun testo valgono come date di documenti.
- **Mezzogiorno medievale**: ogni file è un documento, e le date nelle intestazioni sono già le date dei
  documenti. Per la fonte valgono gli anni del volume, poi le date dei documenti.

**Origine e precedenza.** La fonte registra l'origine di periodo coperto e redazione: scritto a mano, intestazione
TEI, catalogo del portale, date dei documenti, date nel testo. Le regole sono queste:
- una data **scritta a mano** (nell'admin) non si tocca mai; per tornare all'automatico si sceglie l'origine
  «nessuna»;
- un'origine più affidabile sostituisce una meno affidabile, mai il contrario: TEI > catalogo > documenti > testo;
- la stessa origine si aggiorna con una nuova versione;
- vale solo la versione in uso.

La nota della datazione ha una riga per ciascuno dei due campi, che dice da dove viene il dato; il resto della nota,
scritto a mano, resta com'è. In Fonti e corpus il periodo compare con l'origine, per esempio «1258–1266
(dall'intestazione TEI)», e la nota completa compare passando sopra il periodo.

**Quando succede.** A ogni importazione e rielaborazione. Per le versioni già importate c'è
`python manage.py aggiorna_coperture`: rilegge i file delle versioni in uso che non hanno ancora la datazione nei
metadati, con `--rileggi` tutti, poi applica il catalogo.

**Prova sui file locali.**

| Fonte | Periodo inferito | Origine |
|---|---|---|
| Registri angioini IV | 1266–1270 | anni del volume nell'edizione a stampa |
| Pseudo-Iamsilla | 13 dicembre 1250 – 1265 | 10 date marcate nel testo |
| Saba Malaspina | nessuna data nel file | resta il periodo del catalogo |

## Prova sui dati veri

Copia temporanea della base dimostrativa, poi cancellata, 12 dicembre 2026.

**Periodi coperti usati nella prova.**

| Fonte | Periodo coperto | Chi lo dice |
|---|---|---|
| Registri angioini IV | 1266–1270 | catalogo di Mezzogiorno medievale |
| Pseudo-Iamsilla | 1210–1258 | titolo tradizionale; redazione: inizio del Trecento secondo Delle Donne 2015 |
| Saba Malaspina | 1250–1285 | soggetto GND dell'edizione MGH SS 35; redazione 1283–29 marzo 1285 |

Le persone sono contate con le menzioni inferite incluse, perché nei registri le date proprie cadono soprattutto su
documenti con identificazioni inferite.

| Periodo | Persone (date proprie) | Persone (con ereditate) | Peso da date ereditate |
|---|---|---|---|
| 1268 | 4 | 2.120 | 98,5% |
| 1270 | 373 | 2.489 | 48,4% |
| 1266–1270 | 444 | 2.560 | 79,9% |
| 1255–1258 | 0 | 266 | 100% |
| 1280–1285 | 0 | 140 | 100% |

Nel 1255–1258 (solo Pseudo-Iamsilla): 19 delle 54 persone con le date di vita su Wikidata erano già morte prima del
1255. Il catalogo dava un periodo leggibile per il registro; «sec. XIII» per Saba Malaspina è stato lasciato vuoto,
come previsto.

## Riferimenti

- Ashby M. P. J., Bowers K. J. (2013), A comparison of methods for temporal analysis of aoristic crime, *Crime Science*
  2, 1, https://doi.org/10.1186/2193-7680-2-1.
- Crema E. R. (2012), Modelling temporal uncertainty in archaeological analysis, *Journal of Archaeological Method and
  Theory* 19, pp. 440–461, https://doi.org/10.1007/s10816-011-9122-3.
- De Tré G., Deploige J. (2016), Time modelling in digital humanities. Challenges posed by the development of a
  database of medieval charters, *it – Information Technology* 58, pp. 97–103, https://doi.org/10.1515/itit-2015-0031.
- Delle Donne F. (2015), L'Historia del cosiddetto Iamsilla e le origini del Vespro,
  https://iris.unibas.it/handle/11563/114257.
- Hammond M. (2014), Use of social network analysis to explore the people of medieval Scotland, *Digital Humanities
  Congress 2014*, https://www.dhi.ac.uk/openbook/chapter/dhc2014-hammond.
- Holme P., Saramäki J. (2012), Temporal networks, *Physics Reports* 519, pp. 97–125,
  https://doi.org/10.1016/j.physrep.2012.03.001.
- MacEachren A. M., Roth R. E., O'Brien J., Li B., Swingley D., Gahegan M. (2012), Visual semiotics & uncertainty
  visualization: an empirical study, *IEEE Transactions on Visualization and Computer Graphics* 18, pp. 2496–2505,
  https://doi.org/10.1109/TVCG.2012.279.
- Moody J., McFarland D., Bender-deMoll S. (2005), Dynamic network visualization, *American Journal of Sociology* 110,
  pp. 1206–1241, https://doi.org/10.1086/421509.
- Ratcliffe J. H. (2000), Aoristic analysis: the spatial interpretation of unspecific temporal events, *International
  Journal of Geographical Information Science* 14, pp. 669–679, https://doi.org/10.1080/136588100424963.
- Tilahun G., Feuerverger A., Gervers M. (2012), Dating medieval English charters, *Annals of Applied Statistics* 6,
  pp. 1615–1640, https://doi.org/10.1214/12-AOAS566.

Letti per intero: Ashby e Bowers 2013; MacEachren et al. 2012 (copia degli autori). Degli altri ho letto la pagina
dell'editore o il riassunto: Holme e Saramäki, Moody et al., Crema, De Tré e Deploige, Tilahun et al. (oltre al dato
sul 10% delle carte), Hammond (la frase sulla datazione), Delle Donne 2015 (il riassunto con la composizione della
silloge).
