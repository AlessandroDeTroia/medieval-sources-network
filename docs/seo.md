# Motori di ricerca (REQ-NF-13)

Medieval Sources Network è un'applicazione a pagina unica: il browser riceve sempre lo stesso `index.html` e
l'interfaccia costruisce la pagina con JavaScript. Senza accorgimenti un motore di ricerca vede la stessa testata per
ogni indirizzo, e chi non esegue JavaScript (anteprime nei social e nelle chat, molti crawler) non vede nulla. È il
problema noto della scansione delle applicazioni Ajax (Mesbah, van Deursen e Lenselink 2012). Il portale lo risolve
così.

## Cosa fa

**Testata scritta dal server per ogni pagina.** nginx, prima di mandare `index.html`, chiede a Django
(`/api/seo/testa/`) la testata dell'indirizzo richiesto e la inserisce con i Server Side Includes. Si inseriscono:
titolo, descrizione, indirizzo canonico, Open Graph e dati strutturati schema.org in JSON-LD. Se Django
non risponde resta la testata predefinita di `index.html`, senza messaggi d'errore. Il frammento non è mai compresso: nginx
non passa a Django l'`Accept-Encoding` del browser e Django non comprime `/api/seo/testa/`
(`config/compressione.py`). Compresso, nginx lo inseriva tale e quale e in cima alla pagina comparivano i byte del
gzip.

**Testo per chi legge senza JavaScript.** Allo stesso modo il server scrive dentro `#app` titolo, descrizione e
collegamenti della pagina; per la pagina iniziale scrive la presentazione del progetto, senza le note di rilascio.
L'interfaccia lo sostituisce appena parte, e con JavaScript attivo non si vede (`.senza-js` in `index.html`). Non sta in
`<noscript>` perché diversi programmi lo scartano quando estraggono il testo. La presentazione è in
`backend/config/presentazione.json`, copia della pagina «Il progetto» in ogni lingua: un test dell'interfaccia si ferma se
le due non coincidono, e chi cambia la pagina rifà la copia con `npx vitest run tests/presentazione.test.ts -u`.

**Un indirizzo per lingua (REQ-NF-22).** Le pagine tradotte hanno un indirizzo in inglese, tedesco e francese (`/en/`,
`/de/esplora`…); quelli senza prefisso sono in italiano. Il server scrive nella lingua dell'indirizzo titolo, descrizione,
testo senza JavaScript, `og:locale` e `inLanguage`; nginx scrive la lingua nella pagina (`<html lang>`). Ogni versione
indica le altre con `hreflang`, con l'italiano come `x-default`, nella testata e nelle mappe del sito, come chiede la
[documentazione di Google](https://developers.google.com/search/docs/specialty/international/localized-versions). Una
sezione non tradotta aperta sotto un prefisso ha come canonico l'indirizzo italiano. Lo stesso vale per una singola scheda
e per un testo: si leggono in ogni lingua, ma nomi e passi non cambiano e ai motori si propone solo l'indirizzo italiano.
Per Google le versioni in cui è tradotta solo la cornice sono doppioni, e quattro copie di ogni scheda moltiplicherebbero
le visite dei motori al server. Come si traduce: [lingue.md](lingue.md).

**Anteprima dei collegamenti.** Social e chat mostrano `anteprima.png` (1200×630, `og:image`), con il nome, il motto e
l'icona del portale. La ridisegna `frontend/scripts/anteprima.mjs`.

**Indirizzi inesistenti.** nginx risponde 404 agli indirizzi che l'interfaccia non conosce, mostrando comunque
l'interfaccia. L'elenco è in `nginx.conf`, vale per ogni lingua e un test lo confronta con `router.ts`: una pagina nuova va
aggiunta in tutti e due. Una scheda o una fonte che non esiste risponde ancora 200, con `noindex`.

**Pagina ferma mentre si apre.** I caratteri del tema predefinito si caricano insieme al codice e il piè di pagina
compare con la prima pagina: prima il testo si spostava durante il caricamento (Cumulative Layout Shift, che Google
considera buono fino a 0,1).

Titoli e nome del sito seguono lo stile di Textor («Textor · Edizioni digitali di CESURA», nome del sito «Textor · CESURA») e di CESURA: prima il nome del portale, poi la pagina, separati da «·». Il nome del sito in Open Graph è «Medieval Sources Network · CESURA» e nei dati strutturati CESURA è l'editore del sito (richiesta del 26 dicembre 2026).

| Pagina | Titolo | Dati strutturati | Indicizzata |
|---|---|---|---|
| `/` (il progetto) | Medieval Sources Network · Reti sociali nelle fonti medievali di CESURA | `AboutPage`, `WebSite` con editore CESURA (autore Alessandro De Troia con ORCID, collaborazione del prof. Fulvio Delle Donne, progetto CESURA), `SoftwareSourceCode` con il DOI di tutte le versioni | sì |
| `/fonti` | Medieval Sources Network · Fonti e corpus, con il numero delle fonti | `Dataset` con licenza CC BY-NC-SA 4.0 | sì |
| `/schede/<id>` | Medieval Sources Network · *Nome* (persona/luogo/gruppo); nella descrizione le fonti che lo citano | `WebPage` con `about`: `Person`, `Place` (con coordinate), `Organization`; varianti del nome; `sameAs` verso Wikidata se la scheda è identificata | sì, tranne le schede quasi vuote (vedi sotto); una scheda ricondotta a un'altra ha come canonico la principale |
| `/lettore/<versione>` | Medieval Sources Network · *Titolo della fonte* · lettore del testo | `CreativeWork` con curatore, edizione digitale d'origine, licenza, DOI | sì; le versioni precedenti hanno come canonico la versione in uso |
| `/schede`, `/esplora` | titolo e descrizione propri | – | sì |
| `/privacy`, `/note-legali`, `/come-citare`, `/suggerimenti` | titolo e descrizione propri | – | no (`noindex, follow`) |
| `/accedi`, `/amministrazione`, `/revisione`, indirizzi inesistenti | – | – | no (`noindex, follow`) |

**Testata aggiornata mentre si naviga.** Passando da una pagina all'altra senza ricaricare, l'interfaccia aggiorna
titolo, descrizione, canonico e Open Graph (`frontend/src/seo.ts`). La scheda mette il nome nel titolo appena l'ha
caricato. La versione dimostrativa non ha indirizzi propri: non dichiara un canonico e chiede di non essere
indicizzata.

**robots.txt** (RFC 9309). Esclude l'API e l'amministrazione di Django e indica la mappa del sito. Non blocca le pagine
di servizio: un motore che non può leggerle non vede il loro `noindex` e può elencarle lo stesso, se altre pagine le
collegano ([documentazione di Google](https://developers.google.com/search/docs/crawling-indexing/block-indexing)). Nelle installazioni ad
accesso riservato (`MSN_ACCESSO_RISERVATO=True`) esclude tutto, e le mappe del sito non esistono. Con alcune sezioni aperte a
tutti (`MSN_SEZIONI_PUBBLICHE`, REQ-NF-14, REQ-NF-23) `robots.txt` lascia passare solo la pagina iniziale e quelle sezioni, che hanno la loro
testata indicizzabile, e le pagine collegate da ogni pagina (`/accedi`, `/privacy`, `/note-legali`, `/come-citare`, `/suggerimenti`), che
si leggono solo per trovarvi il `noindex`; le altre pagine restano fuori dagli indici e senza dati. Lascia passare anche gli script
(`/assets/`) e le sole letture dell'API che servono a disegnare quelle pagine: Google esegue il JavaScript e indicizza la
pagina come la vede, e con script e dati bloccati vedrebbe una pagina vuota. Di schede e lettore restano fuori gli
indirizzi con una domanda (`?q=…`, `?pagina=…`): sono combinazioni senza fine degli stessi contenuti, e ognuna è un
calcolo per il server. `Crawl-delay: 5` chiede ai motori che lo seguono (Google no) di non correre. Le mappe del sito
contengono solo le pagine aperte, e dei testi solo quelli con una licenza che permette di leggerli.

**Mappe del sito** (protocollo sitemaps.org). Con il portale riservato `robots.txt` comincia con `Disallow: /` e apre per nome anche i file delle mappe: chiusi, Search Console le segnava «Impossibile recuperare». Un test controlla che le mappe e ogni indirizzo che elencano siano permessi da `robots.txt`. `/sitemap.xml` è un indice che rimanda a `sitemap-pagine.xml` (pagine
principali e lettore di ogni fonte attiva, con la data della versione in uso) e a `sitemap-schede-1.xml`,
`sitemap-schede-2.xml`… con 50 000 schede per file, il limite del protocollo. L'elenco si ricava dall'indice delle schede già
in cache, senza ricontare le menzioni.

**Quali schede si propongono ai motori** (REQ-NF-23). Migliaia di schede hanno una sola menzione, un nome e nient'altro: pagine quasi
uguali e quasi vuote, che peserebbero sul server a ogni passaggio di un motore. Si propongono le schede
che non sono ricondotte ad altre né escluse dalle reti, citate nelle fonti in uso, e che hanno almeno una di queste cose:

- due o più menzioni, contando le varianti (`MSN_INDICE_MENZIONI`, 2 se non indicato; con 1 si propongono tutte);
- un archivio di autorità collegato (Wikidata, VIAF, GND…);
- la revisione di uno studioso.

Le altre si leggono e si raggiungono come prima, ma dicono `noindex` e non stanno nelle mappe. Il criterio è lo stesso
con il portale aperto e con quello riservato.

## Indirizzo pubblico

Con più nomi di dominio (per esempio `network.cesura.info` e `network.genscapitanatae.it`) le stesse pagine si
raggiungono da indirizzi diversi, e i motori di ricerca le contano come doppioni. Basta indicare in `.env` l'indirizzo
da usare negli indirizzi canonici e nelle mappe:

```
MSN_URL_PUBBLICO=https://network.cesura.info
```

Vuoto, si usa il nome con cui arriva la richiesta. Il server lo scrive anche nella testata
(`msn-indirizzo-pubblico`), perché l'interfaccia lo usi quando riscrive il canonico mentre si naviga: altrimenti, eseguito
il JavaScript, ogni dominio indicherebbe sé stesso.

## Dopo l'installazione

- Ricostruire l'interfaccia (`docker compose up -d --build`): cambiano `nginx.conf` e `index.html`.
- Registrare il sito in Google Search Console e in Bing Webmaster Tools e indicare `https://…/sitemap.xml`.
  Senza accesso al DNS del dominio si sceglie in Search Console la proprietà «Prefisso URL» (per esempio
  `https://network.cesura.info/`) e la verifica con «tag HTML»: la riga `<meta name="google-site-verification" …>`
  data da Google va in `.env` come `MSN_VERIFICA_GOOGLE='…'` (basta anche il solo codice), poi `docker compose up -d`
  e «Verifica» in Search Console. Bing Webmaster Tools: lo stesso con `MSN_VERIFICA_BING` (riga `msvalidate.01`), oppure
  importare il sito da Search Console. Le righe compaiono nella sola pagina iniziale, scritte dal server.
- Controllare una scheda con lo strumento di test dei risultati multimediali di Google (dati strutturati) e con
  l'anteprima di un social (Open Graph).

## Scelte e fondamenti

- **Titolo e descrizione propri di ogni pagina, il nome prima del portale, la descrizione entro circa 160 caratteri.**
  Titolo e frammento sono ciò che si legge nei risultati, e le loro caratteristiche cambiano la probabilità di clic
  (Clarke et al. 2007). Titolo, descrizione e contenuto pertinenti sono anche tra i fattori di posizionamento
  documentati (Ziakis et al. 2019). Il nome dell'autore resta nella banda di ogni pagina, nei metadati e nei dati
  strutturati: nel titolo allungherebbe una riga che i risultati tagliano.
- **Dati strutturati schema.org in JSON-LD.** Sono il vocabolario condiviso dai motori di ricerca per descrivere
  persone, luoghi, opere e dati (Guha, Brickley e Macbeth 2016). `sameAs` verso Wikidata collega la scheda
  all'identità già nota ai motori.
- **Mappe del sito.** Fanno scoprire pagine che la sola navigazione dai collegamenti raggiunge male, come le schede
  in fondo a lunghi elenchi (Schonfeld e Shivakumar 2009).
- **Testata dal server invece della pre-generazione di tutte le pagine.** Con decine di migliaia di schede che cambiano
  a ogni importazione, generare pagine statiche vorrebbe dire rigenerarle di continuo. La testata calcolata a ogni
  richiesta resta sempre aggiornata e costa una lettura leggera del database.
- **Fuori dagli indici le pagine di servizio** (diverse per ogni utente e inutili a chi cerca) **e le installazioni di
  prova.**
- Le tecniche sono tutte «in chiaro»: si descrive meglio il contenuto che c'è, senza testo nascosto né pagine fatte
  per i motori. È la parte di ottimizzazione che studi sull'effetto della SEO sui risultati distinguono dalla
  manipolazione (Lewandowski, Sünkler e Yagci 2021).

## Riferimenti

- Clarke, C. L. A., Agichtein, E., Dumais, S. e White, R. W. (2007). The influence of caption features on
  clickthrough patterns in web search. *SIGIR '07*. https://doi.org/10.1145/1277741.1277767
- Guha, R. V., Brickley, D. e Macbeth, S. (2016). Schema.org: evolution of structured data on the web.
  *Communications of the ACM*, 59(2). https://doi.org/10.1145/2844544
- Lewandowski, D., Sünkler, S. e Yagci, N. (2021). The influence of search engine optimization on Google's results:
  a multi-dimensional approach for detecting SEO. *WebSci '21*. https://doi.org/10.1145/3447535.3462479
- Mesbah, A., van Deursen, A. e Lenselink, S. (2012). Crawling Ajax-based web applications through dynamic analysis
  of user interface state changes. *ACM Transactions on the Web*, 6(1). https://doi.org/10.1145/2109205.2109208
- Schonfeld, U. e Shivakumar, N. (2009). Sitemaps: above and beyond the crawl of duty. *WWW '09*.
  https://doi.org/10.1145/1526709.1526842
- Ziakis, C., Vlachopoulou, M., Kyrkoudis, T. e Karagkiozidou, M. (2019). Important factors for improving Google
  search rank. *Future Internet*, 11(2), 32. https://doi.org/10.3390/fi11020032
- Koster, M., Illyes, G., Zeller, H. e Sassman, L. (2022). *Robots Exclusion Protocol*. RFC 9309.
  https://doi.org/10.17487/RFC9309
- Protocollo delle mappe del sito: https://www.sitemaps.org/protocol.html
- Open Graph: https://ogp.me/
