# Stili dell'anno

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).

Nel medioevo l'anno non cominciava ovunque il 1° gennaio. Un atto di Bari del «15 novembre 1195» in stile bizantino è
del 15 novembre **1194**. Il portale riconduce l'anno scritto nella fonte allo stile moderno (REQ-ARR-15) solo dove uno
studio dice quale stile si usava. Dove lo stile non è certo la data resta un intervallo, e la proposta lo dice.

## Gli stili

| Stile | L'anno scritto Y va dal… | Si corregge |
|---|---|---|
| moderno, o della Circoncisione | 1° gennaio Y | mai |
| Natività | 25 dicembre Y−1 | 25-31 dicembre: un anno in meno |
| bizantino | 1° settembre Y−1 | settembre-dicembre: un anno in meno |
| Incarnazione, modo pisano | 25 marzo Y−1 | dal 25 marzo al 31 dicembre: un anno in meno |
| Incarnazione, modo fiorentino | 25 marzo Y | dal 1° gennaio al 24 marzo: un anno in più |
| veneto | 1° marzo Y | gennaio e febbraio: un anno in più |
| Pasqua, o francese | Pasqua Y | dal 1° gennaio alla vigilia di Pasqua: un anno in più |

Il principio degli anni è quello di Cappelli (1930, parte I). Il calendario resta giuliano. Nello stile della Pasqua un
giorno di marzo o aprile può cadere due volte nello stesso anno, o mai: nel primo caso si tengono entrambe le date.

## Quali date si convertono

Solo quelle che il modulo «Nomi e date non marcati» legge nel testo della fonte (`non-marcati.md`), e restano proposte
da decidere. **Non si convertono**, per non correggere due volte:

- le date che l'edizione ha già normalizzato (`@when`, `@notBefore`, intestazioni);
- le date in italiano, che sono dell'editore («20 aprile 1239»);
- gli anni in cifre arabe («anno 1239»), perché possono essere già stati ricondotti dall'editore.

## Come si sceglie lo stile

1. **Dichiarato**: «anno a nativitate», «anno nativitatis», «secundum cursum Pisanorum», «more Veneto». Altrimenti
   quello scelto nelle opzioni del modulo, che vale per ogni fonte finché non si cambia.
2. **Attestato per la cancelleria**, se chi parla è un papa, un imperatore o un re («pontificatus nostri», «imperii
   nostri», «regni nostri»). La cancelleria viene prima del luogo: una lettera regia data a Bari non segue i notai di Bari.
3. **Attestato per il luogo e il periodo**: il luogo dopo «actum» o «datum», altrimenti quello che l'edizione dà al
   documento.

La sola formula «anno dominice incarnationis» non decide: l'atto barese del 1160 pubblicato da Cannataro si apre con
l'anno dell'Incarnazione e usa lo stile bizantino (pp. 226 e 233); negli atti di re Martino «sub anno Domini» e «sub anno
Dominice Incarnacionis» compaiono indifferentemente (Costa, p. 19).

Se gli stili possibili danno date diverse, si guarda in quest'ordine:

- **l'indizione**: tiene solo gli anni che le corrispondono. Lo stesso giorno di due anni vicini ha indizioni diverse,
  quindi di solito basta a scegliere;
- **la data dell'editore** per quel documento, se è precisa almeno al mese: conferma una lettura, non viene corretta.

Se restano più date, la proposta è l'intervallo che le contiene tutte e l'evidenza le elenca una per una.

## Che cosa attestano gli studi

«Si converte» vuol dire che uno studio condotto sui documenti attesta quell'uso. Un repertorio generale come Cappelli,
da solo, non basta: accanto al suo stile resta possibile l'anno com'è scritto, e senza indizione la data è un intervallo.

| Luogo | Anni scritti | Stili | Studio | Esito |
|---|---|---|---|---|
| Bari | 1000-1200 | bizantino | Drago 2003, note 11-12; Cannataro 2003, p. 226 e nota 13; Cappelli | si converte |
| Bari, resto della Puglia | fino al 1500 | bizantino | Cappelli («nel Medio Evo») | intervallo |
| Calabria | fino al 1600 | bizantino | Cappelli; MGH, BB 379 (Nicastro, 1194) | intervallo |
| Amalfi | fino al 1100 | bizantino | Filangieri 1919, p. 20; Cappelli | si converte |
| Amalfi | 1101-1110 | bizantino, Natività, moderno | Filangieri; Cappelli | intervallo |
| Amalfi | dal 1111 | Natività o Circoncisione | Filangieri | incerto solo il 25-31 dicembre |
| Salerno | 1000-1500 | Incarnazione, bizantino | Cappelli; MGH, BB 376 (24 settembre 1194) | intervallo |
| Benevento | 901-1100 | Circoncisione | Cappelli | come nel testo |
| Benevento | 1101-1200 | Circoncisione, 1° marzo | Cappelli, che cita Carraresi | intervallo |
| Napoli | 1250-1500 | Natività, Pasqua, Incarnazione | Cappelli | intervallo |
| Sicilia | 1130-1600 | Incarnazione fiorentina e Natività insieme | Perricone 2009, p. 85 e nota 37; Cappelli | intervallo |

| Cancelleria | Anni scritti | Stili (Cappelli) |
|---|---|---|
| pontificia | 965-1087 | Natività, qualche volta Incarnazione |
| | 1088-1144 | Natività, Incarnazione fiorentina e pisana |
| | 1145-1287 | Incarnazione fiorentina; alcune bolle a Natività |
| | 1288-1292 | Pasqua |
| | 1294-1400 | Natività |
| imperiale | 800-1550 | Natività; nel 1194-1197 anche il bizantino per destinatari del Regno (MGH, BB 376 e 379) |
| dei re di Sicilia | — | **nessuno studio consultato**: l'anno resta com'è scritto |

La tabella è `backend/rfm/config/stili_anno.json`: per aggiungere un uso servono gli anni, gli stili e lo studio.

## Limiti

- **La cancelleria dei re di Sicilia, normanna, sveva e angioina, non è coperta.** Non si è trovato uno studio
  consultabile che ne dica lo stile. Se l'indizione non torna con l'anno scritto ma tornerebbe con un altro stile, la
  data diventa un intervallo con certezza bassa.
- Un luogo assente dalla tabella dà lo stesso esito: anno come nel testo, dichiarato «nessuno studio noto», salvo che
  l'indizione confermi l'anno scritto.
- I limiti cronologici tondi (1000, 1200, 1500) circoscrivono ciò che gli studi mostrano; non sono date di un cambio
  d'uso. Drago tratta un atto del 1046 o 1051, Cannataro due atti del 1160 e del 1163.
- Perricone segnala a Monreale pochi atti in stile pisano (docc. 130 e 220): in Sicilia lo si considera solo se
  dichiarato.
- «Anno nativitatis» è preso alla lettera come stile della Natività; è una scelta del portale, non degli studi citati.
- Cappelli è stato letto nel testo ricavato per riconoscimento ottico, dove alcune date della voce «Napoli» non sono
  leggibili: per questo a Napoli i tre stili valgono per tutto il periodo.
- Il controllo dell'indizione sulle date già normalizzate (`connettore-mezzogiorno.md`) non cambia.

## Riferimenti

- Cannataro, M. (2003). Una compravendita di documenti nella Bari normanna. In *Studi in memoria di Giorgio Costamagna*,
  *Atti della Società Ligure di Storia Patria*, n.s., 43(1), 223-238.
  [testo](https://www.storiapatriagenova.it/Docs/Biblioteca_Digitale/SB/396b22c37e8bbc6c44c30828fc127900/Estratti/cb3dd11b0c4e763dee45a4609f22b487.pdf)
- Cappelli, A. (1930). *Cronologia, cronografia e calendario perpetuo*. 2ª ed., Milano, Hoepli (non letto per intero).
  [testo](https://archive.org/stream/CappelliCronologiaCronografiaCalendarioPerpetuo/CappelliCronologiaCronografiaCalendarioPerpetuo_djvu.txt)
- Costa, A. L'ira del re e la fedeltà dei sudditi. *Mediterranea. Ricerche storiche* (non letto per intero).
  [testo](https://www.storiamediterranea.it/wp-content/uploads/mediterranea/p3711/Ira%20del%20re%20e%20la%20fedelta%20dei%20sudditi.pdf)
- Drago, C. (2003). Un'inedita cartula barese del secolo XI dell'archivio del capitolo metropolitano di Bari. In *Studi
  in memoria di Giorgio Costamagna*, cit., 319-337.
  [testo](https://www.storiapatriagenova.it/Docs/Biblioteca_Digitale/SB/396b22c37e8bbc6c44c30828fc127900/Estratti/fa29cf9a05636f3b65b8fc5ee47d7961.pdf)
- Filangieri, R. (1919). La «charta» amalfitana. *Gli Archivi Italiani* 6; rist. in *Scritti di paleografia e
  diplomatica, di archivistica e di erudizione*, Roma, Ministero dell'Interno, 1970 (non letto per intero).
- MGH (2013). *Die Urkunden Heinrichs VI. für Empfänger aus dem Regnum Siciliae*, edizione preliminare (non letto per
  intero). [testo](https://www.mgh.de/storage/app/media/v-ed/Urkunden_Heinrich_VI_EmpfaengerRegnumSiciliae_DD_Vorabedition_Czendes_2013-12-23.pdf)
- Perricone, A. (2009). I documenti notarili monrealesi del Tabulario di S. Maria Nuova. *Mediaeval Sophia* 6, 82-109.
  [testo](https://www.mediaevalsophia.net/_fascicoli/06/Art._PERRICONE_Documenti_notarili_MS6.pdf)
