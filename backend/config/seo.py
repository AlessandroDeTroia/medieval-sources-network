"""Ottimizzazione per i motori di ricerca (REQ-NF-13): testata di ogni pagina, robots.txt e mappe del sito.

L'interfaccia è un'applicazione a pagina unica: senza aiuto un motore di ricerca vede la stessa testata vuota per
ogni indirizzo, e i programmi che non eseguono JavaScript (anteprime dei social, molti crawler) non vedono nulla
(Mesbah, van Deursen e Lenselink 2012, doi:10.1145/2109205.2109208). Per questo nginx chiede qui, per ogni
pagina, la testata giusta (titolo, descrizione, indirizzo canonico, Open Graph, dati strutturati schema.org) e la
inserisce in index.html prima di mandarlo (Server Side Includes, vedi frontend/nginx.conf).

Scelte e fondamenti (dettagli in docs/seo.md):
- titolo e descrizione specifici per pagina: sono il «biglietto da visita» nei risultati e ne cambiano i clic
  (Clarke, Agichtein, Dumais e White 2007, doi:10.1145/1277741.1277767; Ziakis et al. 2019,
  doi:10.3390/fi11020032);
- dati strutturati schema.org in JSON-LD (Guha, Brickley e Macbeth 2016, doi:10.1145/2844544);
- mappe del sito secondo il protocollo sitemaps.org, al più 50 000 indirizzi per file (Schonfeld e Shivakumar 2009,
  doi:10.1145/1526709.1526842);
- robots.txt secondo RFC 9309 (doi:10.17487/RFC9309): fuori le pagine di servizio, tutto fuori nelle installazioni
  ad accesso riservato;
- un indirizzo per lingua (/en/, /de/, /fr/; senza prefisso è italiano), con la testata tradotta e le versioni collegate
  tra loro con hreflang, nella pagina e nelle mappe (REQ-NF-22; RFC 8288, doi:10.17487/RFC8288). Le sezioni non
  tradotte hanno come indirizzo canonico quello italiano.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from xml.sax.saxutils import escape as xml_escape

from django.conf import settings
from django.db.models import Q
from django.http import HttpResponse
from django.utils.html import escape
from django.views.decorators.http import require_GET

from apps.factoids.models import Mention
from apps.prosopography import schede
from apps.prosopography.models import Entity, ExternalId
from apps.sources import versioni
from apps.sources.models import Source, SourceVersion
from config import presentazione, pubblico
from config.lingue import LINGUE, SOLO_CANONICO_ITALIANO, TRADOTTE, con_lingua, separa, tr
from rfm.geo import qid

PORTALE = "Medieval Sources Network"
# come Textor («Textor · Edizioni digitali di CESURA») e CESURA: il nome del portale, poi la pagina, separati da «·»;
# CESURA nel nome del sito e come editore, così i risultati di ricerca mostrano a quale centro il portale appartiene
SEPARATORE = " · "
ENTE = {"@type": "Organization", "name": "CESURA",
        "alternateName": "Centro Europeo di Studi su Umanesimo e Rinascimento Aragonese", "url": "https://www.cesura.info/"}
NOME_SITO = f"{PORTALE}{SEPARATORE}CESURA"


def titolo_pagina(*parti: str) -> str:
    """Titolo di una pagina nello stile di Textor e CESURA: «Medieval Sources Network · Esplora le reti»."""
    return SEPARATORE.join([PORTALE, *parti])
PER_FILE = 50_000          # limite del protocollo sitemaps.org per ogni file
DESCRIZIONE_MAX = 160      # oltre, i motori di ricerca di solito tagliano la descrizione nei risultati
# DOI di tutte le versioni del portale (CITATION.cff): porta sempre alla più recente, quindi non cambia a ogni rilascio
DOI = "https://doi.org/10.5281/zenodo.25577766"
CODICE = "https://github.com/AlessandroDeTroia/medieval-sources-network"
# immagine delle anteprime nei social e nelle chat (frontend/public, disegnata da frontend/scripts/anteprima.mjs)
ANTEPRIMA = "/anteprima.png"
ANTEPRIMA_TESTO = "Medieval Sources Network: reti sociali nelle fonti medievali"
LICENZA_DATI = "https://creativecommons.org/licenses/by-nc-sa/4.0/"

# pagine di servizio: utili a chi lavora, non a chi cerca (e diverse per ogni utente)
PRIVATE = ("/accedi", "/amministrazione", "/revisione")

# le pagine per i motori e la sezione a cui appartengono; la pagina iniziale (REQ-UI-49) non ha dati e accompagna le altre.
# Con il portale riservato restano quelle delle sezioni aperte a tutti (REQ-NF-14, REQ-NF-23)
PAGINE = (("/", ""), ("/fonti", "fonti"), ("/qualita", "fonti"), ("/schede", "schede"), ("/esplora", "esplora"), ("/bibliografia", "bibliografia"))

# pagine del piè di pagina (REQ-UI-51, REQ-UI-52): si leggono sempre, anche con il portale riservato, ma non sono da cercare
SEMPRE_APERTE = {
    "/privacy": ("Informativa sulla privacy", "Quali dati personali tratta Medieval Sources Network, perché, per quanto "
                                              "tempo e come esercitare i propri diritti."),
    "/note-legali": ("Note legali", "Crediti e licenze di codice, dati, mappe e caratteri di Medieval Sources Network."),
    "/suggerimenti": ("Suggerimenti", "Scrivere a chi cura Medieval Sources Network per segnalare un errore, proporre "
                                      "una fonte o un miglioramento."),
    "/come-citare": ("Come citare", "La forma da usare per citare Medieval Sources Network."),
}

DESCRIZIONE_PORTALE = ("Reti sociali nelle fonti medievali del Mezzogiorno: persone, luoghi e gruppi citati nelle "
                       "edizioni digitali, con il testo, le schede e le reti esplorabili.")

TIPI_SCHEMA = {"person": "Person", "place": "Place", "institution": "Organization", "group": "Organization"}
TIPI_NOME = {"person": "persona", "place": "luogo", "institution": "istituzione", "group": "gruppo"}


@dataclass
class Testata:
    titolo: str
    descrizione: str
    percorso: str | None = None          # indirizzo canonico, relativo; None per le pagine da non indicizzare
    indicizza: bool = True
    tipo_og: str = "website"
    dati: list[dict] = field(default_factory=list)
    intestazione: str = ""               # titolo visibile senza JavaScript
    collegamenti: list[tuple[str, str]] = field(default_factory=list)
    lingua: str = "it"
    tradotta: bool = False               # la pagina ha un indirizzo in ogni lingua (REQ-NF-22)
    testo: str = ""                      # HTML già pronto, per la pagina iniziale: la presentazione del progetto


def base(request) -> str:
    """Indirizzo pubblico del portale, senza barra finale: MSN_URL_PUBBLICO se impostato, altrimenti la richiesta."""
    fisso = getattr(settings, "MSN_URL_PUBBLICO", "")
    return fisso.rstrip("/") if fisso else f"{request.scheme}://{request.get_host()}"


def _accorcia(testo: str, limite: int = DESCRIZIONE_MAX) -> str:
    testo = " ".join(testo.split())
    if len(testo) <= limite:
        return testo
    taglio = testo[:limite - 1].rsplit(" ", 1)[0]
    return taglio.rstrip(" ,;:.") + "…"


def _riservato() -> bool:
    return bool(getattr(settings, "ACCESSO_RISERVATO", False))


def _sezione_aperta(sezione: str) -> bool:
    """La sezione si legge senza accesso; ``""`` è la pagina iniziale, aperta con qualunque altra."""
    from config.accesso import sezioni_pubbliche
    if not _riservato():
        return True
    return bool(sezioni_pubbliche()) if not sezione else sezione in sezioni_pubbliche()


def _aperta(percorso: str) -> bool:
    if percorso.startswith("/lettore/"):
        return _sezione_aperta("fonti")
    if percorso.startswith("/schede/"):
        return _sezione_aperta("schede")
    return any(percorso == p and _sezione_aperta(s) for p, s in PAGINE) or not _riservato()


def _aperte() -> list[str]:
    return [p for p, s in PAGINE if _sezione_aperta(s)]


def _autore() -> dict:
    p = settings.MSN_PROJECT
    return {"@type": "Person", "name": p["author"], "email": p["email"], "sameAs": p["orcid"]}


def _sito(radice: str, lingua: str = "it") -> dict:
    p = settings.MSN_PROJECT
    return {
        "@type": "WebSite", "@id": f"{radice}/#sito", "name": PORTALE, "url": f"{radice}/", "inLanguage": list(LINGUE),
        "description": tr(DESCRIZIONE_PORTALE, lingua), "creator": _autore(),
        "contributor": {"@type": "Person", "name": p["collaborazione"]["nome"].removeprefix("prof. "),
                        "honorificPrefix": "prof.", "url": p["collaborazione"]["url"]},
        "isPartOf": {"@type": "ResearchProject", "name": p["progetto"]["nome"], "url": p["progetto"]["url"]},
        "publisher": ENTE, "license": "https://www.gnu.org/licenses/agpl-3.0.html",
    }


def _codice(radice: str) -> dict:
    """Il software del portale con il suo DOI, come si cita (REQ-UI-52, CITATION.cff)."""
    sito = _sito(radice)
    return {"@type": "SoftwareSourceCode", "@id": f"{radice}/#codice", "name": PORTALE, "codeRepository": CODICE,
            "identifier": {"@type": "PropertyValue", "propertyID": "DOI", "value": DOI.removeprefix("https://doi.org/"),
                           "url": DOI},
            **{k: sito[k] for k in ("creator", "contributor", "license")}}


def _presentazione(lingua: str) -> str:
    """La pagina «Il progetto» in HTML semplice, per chi non esegue JavaScript: nessun dato del portale."""
    testi = presentazione.TESTI[lingua]
    pezzi = [f"<p>{escape(testi['apertura'])}</p>"]
    for sezione in testi["sezioni"]:
        pezzi.append(f"<h2>{escape(sezione['titolo'])}</h2>" + "".join(f"<p>{escape(p)}</p>" for p in sezione["paragrafi"]))
    pezzi.append(f"<h2>{escape(testi['collegati'])}</h2>")
    pezzi += [f'<p><a href="{escape(p["url"])}">{escape(p["nome"])}</a>. {escape(p["descrizione"])} {escape(p["legame"])}</p>'
              for p in testi["progetti"]]
    return "".join(pezzi)


def _verso(lingua: str, *percorsi: str) -> list[tuple[str, str]]:
    """I collegamenti alle sezioni nella lingua della pagina."""
    nomi = {"/": PORTALE, "/esplora": "Esplora le reti", "/fonti": "Fonti e corpus", "/schede": "Schede di persone, luoghi e gruppi"}
    return [(con_lingua(p, lingua), tr(nomi[p], lingua)) for p in percorsi]


def _fonti_attive() -> int:
    return Source.objects.filter(attiva=True).count()


def _home(radice: str, lingua: str) -> Testata:
    """La pagina iniziale presenta il progetto (REQ-UI-49): nessun dato del portale, si legge anche se è riservato."""
    pagina = {"@type": "AboutPage", "name": tr("Il progetto", lingua), "url": f"{radice}{con_lingua('/', lingua)}",
              "inLanguage": lingua, "about": {"@id": f"{radice}/#sito"}, "mentions": {"@id": f"{radice}/#codice"}}
    return Testata(tr(f"{PORTALE} · Reti sociali nelle fonti medievali di CESURA", lingua),
                   _accorcia(tr("Medieval Sources Network di CESURA: persone, luoghi e gruppi nelle cronache e nei documenti "
                                "del Mezzogiorno medievale, chi compare con chi, dove e quando.", lingua)), "/",
                   dati=[_sito(radice, lingua), pagina, _codice(radice)], intestazione=presentazione.TESTI[lingua]["titolo"],
                   testo=_presentazione(lingua),
                   collegamenti=_verso(lingua, "/esplora", "/fonti", "/schede"))


def _fonti(radice: str, lingua: str) -> Testata:
    n = _fonti_attive()
    dataset = {
        "@type": "Dataset", "name": f"{PORTALE}: {tr('persone, luoghi e relazioni nelle fonti medievali', lingua)}",
        "description": tr("Menzioni di persone, luoghi, gruppi e istituzioni ricavate da edizioni digitali di fonti "
                          "medievali, con le schede che le riuniscono e le reti di co-presenza nei documenti.", lingua),
        "url": f"{radice}{con_lingua('/fonti', lingua)}", "inLanguage": lingua, "creator": _autore(), "license": LICENZA_DATI,
        "isAccessibleForFree": True, "keywords": ["storia medievale", "prosopografia", "analisi delle reti sociali",
                                                  "TEI", "Mezzogiorno"],
        "isPartOf": {"@id": f"{radice}/#sito"},
    }
    descr = tr(DESCRIZIONE_PORTALE, lingua)
    nome = tr("Fonti e corpus", lingua)
    return Testata(titolo_pagina(nome), _accorcia(f"{descr} {tr('{0} fonti consultabili.', lingua, n)}" if n else descr),
                   "/fonti", dati=[dataset], intestazione=nome, collegamenti=_verso(lingua, "/schede", "/esplora", "/"))


def _scheda(radice: str, pk: int, lingua: str) -> Testata:
    e = Entity.objects.filter(pk=pk).only("id", "kind", "label", "merged_into_id", "latitude", "longitude", "provisional", "attrs").first()
    if e is None:
        return _assente("Scheda non trovata", "La scheda richiesta non esiste.", lingua)
    if e.merged_into_id:   # la scheda è stata ricondotta a un'altra: quella è l'indirizzo da indicizzare
        dest = Entity.objects.filter(pk=e.merged_into_id).first()
        if dest is not None and dest.merged_into_id is None:
            return _scheda(radice, dest.pk, lingua)
    if _riservato() and e.pk not in pubblico.visibili([e.pk]):     # come per l'API: citata solo da fonti spente o versioni superate
        return _assente("Scheda non disponibile", "La scheda richiesta non è consultabile.", lingua)
    tipo = tr(TIPI_NOME.get(e.kind, "scheda"), lingua)
    fonti = list(Mention.objects.filter(Q(entity=e) | Q(entity__merged_into=e),
                                        segment__document__version_id__in=versioni.id_in_uso())
                 .values_list("segment__document__version__source__title", flat=True).distinct()[:4])
    if fonti:
        elenco = ", ".join(fonti[:3])
        frase = ("{nome}: {tipo} citato in {fonti}. Testi, varianti del nome e legami." if e.kind in ("place", "group") else
                 "{nome}: {tipo} citata in {fonti}. Testi, varianti del nome e legami.")
        descr = tr(frase, lingua, nome=e.label, tipo=tipo, fonti=tr("{0} e altre", lingua, elenco) if len(fonti) > 3 else elenco)
    else:
        descr = tr("{nome}: {tipo} nelle fonti medievali di Medieval Sources Network.", lingua, nome=e.label, tipo=tipo)
    cosa = {"@type": TIPI_SCHEMA.get(e.kind, "Thing"), "name": e.label, "url": f"{radice}/schede/{e.pk}"}
    if e.kind == "group":
        cosa["description"] = tr("gruppo (famiglia, fazione o comunità) citato nelle fonti", lingua)
    varianti = [v for v in e.variants.values_list("form", flat=True).distinct()[:10] if v and v != e.label]
    if varianti:
        cosa["alternateName"] = varianti
    if e.kind == "place" and e.latitude is not None and e.longitude is not None:
        cosa["geo"] = {"@type": "GeoCoordinates", "latitude": e.latitude, "longitude": e.longitude}
    # salvati come indirizzo intero o come codice nudo: conta il codice, una volta sola
    wd = dict.fromkeys(q for v in ExternalId.objects.filter(entity=e, scheme__iexact="wikidata", ignored=False)
                       .order_by("pk").values_list("value", flat=True) if (q := qid(v)))
    if wd:
        cosa["sameAs"] = [f"https://www.wikidata.org/entity/{q}" for q in wd]
    pagina = {"@type": "WebPage", "url": f"{radice}/schede/{e.pk}", "name": e.label, "inLanguage": lingua,
              "about": cosa, "isPartOf": {"@type": "WebSite", "name": PORTALE, "url": f"{radice}/"},
              "license": LICENZA_DATI, "creator": _autore()}
    return Testata(titolo_pagina(f"{e.label} ({tipo})"), _accorcia(descr), f"/schede/{e.pk}", scheda_da_indicizzare(e),
                   tipo_og="profile" if e.kind == "person" else "article", dati=[pagina],
                   intestazione=f"{e.label} ({tipo})", collegamenti=[(con_lingua("/schede", lingua), tr("Tutte le schede", lingua))])


def _assente(titolo: str, descrizione: str, lingua: str) -> Testata:
    return Testata(titolo_pagina(tr(titolo, lingua)), tr(descrizione, lingua), indicizza=False)


def _lettore(radice: str, pk: int, lingua: str) -> Testata:
    v = SourceVersion.objects.select_related("source").filter(pk=pk).first()
    if v is None or not v.source.attiva:
        return _assente("Fonte non disponibile", "La fonte richiesta non è consultabile.", lingua)
    s = v.source
    uso = versioni.in_uso(s)
    if _riservato() and not (uso and pubblico.testo_aperto(uso)):       # il testo non è aperto a tutti: nessuna promessa
        return _assente("Testo non aperto", "Il testo di questa edizione non è aperto a tutti.", lingua)
    canonico = f"/lettore/{uso.pk if uso else v.pk}"   # le versioni precedenti rimandano a quella in uso
    nome = s.title
    descr = "".join((tr("Testo di {0}", lingua, nome), tr(", a cura di {0}", lingua, s.editor) if s.editor else "",
                     tr(", dall'edizione digitale {0}", lingua, s.portal) if s.portal else "",
                     tr(", con persone e luoghi citati evidenziati e collegati alle schede.", lingua)))
    opera = {"@type": "CreativeWork", "name": nome, "url": f"{radice}{canonico}",
             "isPartOf": {"@type": "WebSite", "name": PORTALE, "url": f"{radice}/"}}
    if s.editor:
        opera["editor"] = s.editor
    if s.portal_url:
        opera["isBasedOn"] = s.portal_url
    if licenza := pubblico.licenza(uso or v):
        opera["license"] = licenza
    if v.doi:
        opera["identifier"] = f"https://doi.org/{v.doi}"
    return Testata(titolo_pagina(nome, tr("lettore del testo", lingua)), _accorcia(descr), canonico, tipo_og="article",
                   dati=[opera], intestazione=nome, collegamenti=[(con_lingua("/fonti", lingua), tr("Tutte le fonti", lingua))])


def testata_per(percorso: str, radice: str) -> Testata:
    """La testata di un indirizzo nella sua lingua; una sezione non tradotta resta in italiano, col canonico italiano."""
    lingua, percorso = separa(percorso)
    percorso = "/" + percorso.strip("/") if percorso.strip("/") else "/"
    if percorso == "/progetto":        # primo indirizzo della presentazione, ora pagina iniziale
        percorso = "/"
    tradotta = percorso in TRADOTTE
    if not tradotta and not SOLO_CANONICO_ITALIANO.fullmatch(percorso):
        lingua = "it"
    t = _testata(percorso, radice, lingua)
    t.lingua, t.tradotta = lingua, tradotta
    # con il portale riservato, solo verso le sezioni aperte
    t.collegamenti = [c for c in t.collegamenti if _aperta(separa(c[0])[1])]
    return t


def _testata(percorso: str, radice: str, lingua: str) -> Testata:
    if percorso in SEMPRE_APERTE:
        nome, descrizione = (tr(x, lingua) for x in SEMPRE_APERTE[percorso])
        return Testata(titolo_pagina(nome), _accorcia(descrizione), indicizza=False, intestazione=nome)
    if not _aperta(percorso):
        return Testata(PORTALE, tr("Portale ad accesso riservato: la consultazione completa richiede un account.", lingua), indicizza=False)
    if percorso == "/":
        return _home(radice, lingua)
    if percorso == "/fonti":
        return _fonti(radice, lingua)
    if percorso == "/qualita":
        nome = tr("Qualità dei dati", lingua)
        return Testata(titolo_pagina(nome),
                       _accorcia(tr("Che cosa contengono i corpus del portale, quanto sono completi e con quali limiti: "
                                    "indicatori, licenze e versioni delle edizioni.", lingua)), "/qualita",
                       intestazione=nome, collegamenti=_verso(lingua, "/fonti", "/"))
    if percorso == "/schede":
        nome = tr("Schede di persone, luoghi e gruppi", lingua)
        return Testata(titolo_pagina(nome),
                       _accorcia(tr("Le schede che riuniscono le menzioni di persone, luoghi, gruppi e istituzioni nelle "
                                    "fonti medievali: nomi, varianti, documenti e legami.", lingua)), "/schede",
                       intestazione=nome, collegamenti=_verso(lingua, "/"))
    if percorso == "/esplora":
        return Testata(titolo_pagina(tr("Esplora le reti sociali delle fonti", lingua)),
                       _accorcia(tr("Chi compare con chi nelle fonti medievali: reti di co-presenza nei documenti, per "
                                    "periodo, luogo e fonte, con misure e mappa.", lingua)), "/esplora",
                       intestazione=tr("Esplora le reti", lingua),
                       collegamenti=_verso(lingua, "/"))
    if percorso == "/bibliografia":
        return Testata(titolo_pagina("Bibliografia per temi"),
                       _accorcia("Gli studi su cui si fonda il portale, ordinati per temi: reti e storia, fonti "
                                 "medievali, prosopografia, diplomatica, misure e visualizzazione."), "/bibliografia",
                       intestazione="Bibliografia per temi", collegamenti=[("/", PORTALE)])
    if m := re.fullmatch(r"/schede/(\d{1,12})", percorso):
        return _scheda(radice, int(m.group(1)), lingua)
    if m := re.fullmatch(r"/lettore/(\d{1,12})", percorso):
        return _lettore(radice, int(m.group(1)), lingua)
    privata = percorso.startswith(PRIVATE)
    return Testata(titolo_pagina("Pagina di servizio" if privata else "Pagina non trovata"), DESCRIZIONE_PORTALE,
                   indicizza=False)


def _json_ld(dati: list[dict]) -> str:
    corpo = dati[0] if len(dati) == 1 else {"@graph": dati}
    testo = json.dumps({"@context": "https://schema.org", **corpo}, ensure_ascii=False, separators=(",", ":"))
    # dentro <script> nessun «</» né commento HTML può chiudere il blocco
    return testo.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _versioni(percorso: str, radice: str) -> list[tuple[str, str]]:
    """Gli indirizzi della stessa pagina in ogni lingua; x-default, per le altre lingue, è quello italiano."""
    return [*((x, f"{radice}{con_lingua(percorso, x)}") for x in LINGUE), ("x-default", f"{radice}{percorso}")]


def _codici_verifica(voci) -> list[str]:
    """Codici di verifica da MSN_VERIFICA_*: si accetta il codice o l'intera riga <meta> copiata dal servizio."""
    codici = []
    for v in voci or []:
        v = str(v).strip().strip("'\"").strip()
        if m := re.search(r'content\s*=\s*["\']([^"\']*)', v):
            v = m.group(1).strip()
        # i codici di Google e Bing sono fatti di lettere, cifre, «-» e «_»: il resto è un errore di copia
        if re.fullmatch(r"[A-Za-z0-9_-]{8,200}", v) and v not in codici:
            codici.append(v)
    return codici


def html_verifica() -> list[str]:
    """Righe <meta> con cui Google Search Console e Bing Webmaster Tools verificano chi gestisce il sito.

    Il metodo «tag HTML» chiede la riga nella pagina iniziale, nell'HTML mandato dal server: la si scrive qui e non
    nell'interfaccia, che parte con JavaScript.
    """
    return ([f'<meta name="google-site-verification" content="{c}" />'
             for c in _codici_verifica(getattr(settings, "VERIFICA_GOOGLE", []))]
            + [f'<meta name="msvalidate.01" content="{c}" />'
               for c in _codici_verifica(getattr(settings, "VERIFICA_BING", []))])


def html_testata(t: Testata, radice: str, iniziale: bool = False) -> str:
    righe = [f"<title>{escape(t.titolo)}</title>",
             f'<meta name="description" content="{escape(t.descrizione)}" />']
    if iniziale:
        righe += html_verifica()
    if getattr(settings, "MSN_URL_PUBBLICO", ""):
        # l'interfaccia riscrive il canonico mentre si naviga: senza questo userebbe il dominio con cui si è entrati
        righe.append(f'<meta name="msn-indirizzo-pubblico" content="{escape(radice)}" />')
    if not t.indicizza:
        righe.append('<meta name="robots" content="noindex, follow" />')
        return "\n    ".join(righe)
    url = f"{radice}{con_lingua(t.percorso, t.lingua if t.tradotta else 'it')}"
    righe += [f'<link rel="canonical" href="{escape(url)}" />',
              *(f'<link rel="alternate" hreflang="{x}" href="{escape(u)}" />'
                for x, u in (_versioni(t.percorso, radice) if t.tradotta else [])),
              f'<meta property="og:type" content="{t.tipo_og}" />',
              f'<meta property="og:site_name" content="{NOME_SITO}" />',
              f'<meta property="og:title" content="{escape(t.titolo)}" />',
              f'<meta property="og:description" content="{escape(t.descrizione)}" />',
              f'<meta property="og:url" content="{escape(url)}" />',
              f'<meta property="og:locale" content="{LINGUE[t.lingua]}" />',
              *(f'<meta property="og:locale:alternate" content="{og}" />'
                for x, og in LINGUE.items() if t.tradotta and x != t.lingua),
              f'<meta property="og:image" content="{escape(radice + ANTEPRIMA)}" />',
              '<meta property="og:image:type" content="image/png" />',
              '<meta property="og:image:width" content="1200" />',
              '<meta property="og:image:height" content="630" />',
              f'<meta property="og:image:alt" content="{ANTEPRIMA_TESTO}" />',
              '<meta name="twitter:card" content="summary_large_image" />']
    if t.dati:
        righe.append(f'<script type="application/ld+json">{_json_ld(t.dati)}</script>')
    return "\n    ".join(righe)


def html_corpo(t: Testata) -> str:
    """Contenuto per chi legge senza JavaScript: titolo, descrizione (o testo) e collegamenti scansionabili.

    Sta dentro ``#app``, dove l'interfaccia lo sostituisce con la pagina vera appena parte, e non in ``<noscript>``, che
    diversi programmi scartano quando estraggono il testo. Con JavaScript attivo non si vede (``.senza-js`` in
    index.html), così la pagina non cambia aspetto mentre si apre.
    """
    link = "".join(f'<li><a href="{escape(h)}">{escape(n)}</a></li>' for h, n in t.collegamenti)
    testo = t.testo or f"<p>{escape(t.descrizione)}</p>"
    return (f'<main class="senza-js" lang="{t.lingua}"><h1>{escape(t.intestazione or t.titolo)}</h1>{testo}'
            f"{f'<ul>{link}</ul>' if link else ''}<p>{tr('Per consultare il portale serve JavaScript.', t.lingua)}</p></main>")


@require_GET
def testa(request):
    """Frammento HTML per nginx: ``?percorso=/schede/12`` (``&parte=corpo`` per il contenuto senza JavaScript)."""
    radice = base(request)
    percorso = request.GET.get("percorso", "/")[:300]
    t = testata_per(percorso, radice)
    # i codici di verifica dei motori di ricerca vanno nella sola pagina iniziale, dove i servizi li cercano
    iniziale = percorso.split("?", 1)[0].strip("/") in ("", "index.html")
    corpo = html_corpo(t) if request.GET.get("parte") == "corpo" else html_testata(t, radice, iniziale=iniziale)
    r = HttpResponse(corpo, content_type="text/html; charset=utf-8")
    r["Cache-Control"] = "no-cache"
    r["X-Robots-Tag"] = "noindex"     # il frammento in sé non è una pagina
    return r


#: per sezione, ciò che un motore può chiedere oltre alla pagina: gli indirizzi di ogni scheda e di ogni testo, e le
#: letture dell'API che servono a disegnarli. Le pagine con una domanda (?q=…, ?pagina=…) no: sono combinazioni senza
#: fine degli stessi contenuti, e ognuna è un calcolo per il server
ROBOTS = {
    "schede": ("Allow: /schede/", "Disallow: /schede/*?", "Allow: /api/entita/?menzioni=con$",
               "Allow: /api/entita/faccette/?menzioni=con$", "Allow: /api/entita/*/$"),
    "fonti": ("Allow: /lettore/", "Disallow: /lettore/*?", "Allow: /api/fonti/panoramica/$", "Allow: /api/versioni/*/testo/$",
              "Allow: /api/versioni/*/indice/$",
              # la scheda di tutto il portale; quelle di raccolte, gruppi e reti sono combinazioni, e ognuna è un calcolo
              "Allow: /qualita$", *(f"Allow: /{x}/qualita$" for x in LINGUE if x != "it"), "Allow: /api/qualita/scheda/$"),
}


def _robots_pubblico() -> str:
    """Con alcune sezioni aperte a tutti, gli indirizzi che un motore di ricerca deve poter leggere per vederle.

    Google esegue il JavaScript e mostra la pagina come la vede: se robots.txt blocca gli script (/assets/) o le
    letture dell'API che la pagina fa, quella che indicizza è vuota. Si aprono le pagine, gli script e le sole
    letture già aperte a tutti (config.accesso). ``Crawl-delay`` non è nella RFC 9309 e Google non lo segue, ma altri
    motori sì: schede e testi sono decine di migliaia di pagine.
    """
    from config.accesso import PUBBLICABILI
    pagine = [p for p in _aperte() if p in TRADOTTE and p.strip("/") not in (*ROBOTS, "qualita")]
    comuni = [*(con_lingua(p, x) for x in LINGUE for p in pagine), "/api/sessione/", "/api/progetto/",
              *(sorted(PUBBLICABILI["esplora"]) if _sezione_aperta("esplora") else [])]
    righe = [r for p in comuni for r in (f"Allow: {p}$", f"Allow: {p}?")]
    for sezione, regole in ROBOTS.items():
        if _sezione_aperta(sezione):
            righe += [*(f"Allow: {con_lingua(f'/{sezione}', x)}$" for x in LINGUE), *regole]
    # si leggono per trovarvi il «noindex»: bloccate, i motori non lo vedrebbero e potrebbero elencarle
    righe += [r for x in LINGUE for p in ("/accedi", *SEMPRE_APERTE)
              for r in (f"Allow: {con_lingua(p, x)}$", f"Allow: {con_lingua(p, x)}?")]
    # le mappe del sito stesse: con «Disallow: /» Google non le legge («Impossibile recuperare» in Search Console)
    righe += ["Allow: /sitemap.xml$", "Allow: /sitemap-pagine.xml$", "Allow: /sitemap-schede-*.xml$"]
    return "\n".join(["User-agent: *", "Disallow: /", *righe, "Allow: /assets/", "Allow: /favicon.svg$", f"Allow: {ANTEPRIMA}$",
                      "Crawl-delay: 5"]) + "\n\n"


@require_GET
def robots_txt(request):
    radice = base(request)
    if _riservato() and _aperte():
        testo = _robots_pubblico() + f"Sitemap: {radice}/sitemap.xml\n"
    elif _riservato():
        testo = "User-agent: *\nDisallow: /\n"
    else:
        # le pagine di servizio (PRIVATE) non si bloccano: il loro «noindex» si deve poter leggere
        testo = ("User-agent: *\n"
                 + "".join(f"Disallow: {p}\n" for p in ("/api/", "/api-auth/", "/admin/"))
                 + "Allow: /\n\n"
                 + f"Sitemap: {radice}/sitemap.xml\n")
    return HttpResponse(testo, content_type="text/plain; charset=utf-8")


# ---- quali schede proporre ai motori (REQ-NF-23)
# Migliaia di schede hanno una sola menzione, un nome e nient'altro: pagine quasi uguali e quasi vuote, che peserebbero sul
# server e sul giudizio di tutto il sito. Si propongono quelle citate almeno MSN_INDICE_MENZIONI volte nelle fonti in uso, o
# identificate in un archivio di autorità, o riviste da uno studioso. Le altre si leggono lo stesso, ma con «noindex».
def _soglia() -> int:
    return max(1, int(getattr(settings, "INDICE_MENZIONI", 2)))


def _schede_indicizzabili() -> list[int]:
    """Gli id delle schede da proporre, dall'indice delle schede già in cache: nessun conto nuovo per i motori."""
    ind, soglia = schede.indice(versioni.id_in_uso()), _soglia()
    menzioni = ind["menzioni"]
    return sorted(pk for pk, _, provvisoria, esclusa, identificata, principale in ind["righe"]
                  if principale is None and not esclusa and (n := menzioni.get(pk, 0))
                  and (n >= soglia or identificata or not provvisoria))


def scheda_da_indicizzare(e: Entity) -> bool:
    """Lo stesso criterio per una scheda sola, senza leggere l'indice di tutte."""
    if e.merged_into_id or (e.attrs or {}).get("escluso_dalle_reti"):
        return False
    soglia = _soglia()
    ids = [e.pk, *e.merged.values_list("pk", flat=True)]
    n = len(Mention.objects.filter(entity_id__in=ids, segment__document__version_id__in=versioni.id_in_uso())
            .values_list("pk", flat=True)[:soglia])
    return n >= soglia or bool(n) and (not e.provisional or e.external_ids.filter(ignored=False)
                                       .exclude(scheme__in=schede.SCHEMI_DELLA_FONTE).exists())


def _xml(corpo: str, radice_tag: str) -> HttpResponse:
    xhtml = ' xmlns:xhtml="http://www.w3.org/1999/xhtml"' if "<xhtml:link" in corpo else ""
    testo = (f'<?xml version="1.0" encoding="UTF-8"?>\n'
             f'<{radice_tag} xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"{xhtml}>\n'
             f"{corpo}</{radice_tag}>\n")
    return HttpResponse(testo, content_type="application/xml; charset=utf-8")


def _url(loc: str, lastmod: str | None = None) -> str:
    return f"  <url><loc>{xml_escape(loc)}</loc>{f'<lastmod>{lastmod}</lastmod>' if lastmod else ''}</url>\n"


def _url_tradotti(radice: str, percorso: str) -> str:
    """Una pagina tradotta: una voce per lingua, ognuna con l'elenco di tutte le versioni (REQ-NF-22)."""
    versioni_pagina = _versioni(percorso, radice)
    alternative = "".join(f'<xhtml:link rel="alternate" hreflang="{x}" href="{xml_escape(u)}" />' for x, u in versioni_pagina)
    return "".join(f"  <url><loc>{xml_escape(u)}</loc>{alternative}</url>\n" for x, u in versioni_pagina if x != "x-default")


@require_GET
def sitemap_indice(request):
    if not _aperte():
        return HttpResponse(status=404)
    radice = base(request)
    n = len(_schede_indicizzabili()) if _sezione_aperta("schede") else 0
    voci = [f"{radice}/sitemap-pagine.xml"] + [f"{radice}/sitemap-schede-{i}.xml"
                                              for i in range(1, max(1, -(-n // PER_FILE)) + 1) if n]
    return _xml("".join(f"  <sitemap><loc>{xml_escape(v)}</loc></sitemap>\n" for v in voci), "sitemapindex")


@require_GET
def sitemap_pagine(request):
    if not _aperte():
        return HttpResponse(status=404)
    radice = base(request)
    corpo = "".join(_url_tradotti(radice, p) if p in TRADOTTE else _url(f"{radice}{p}") for p in _aperte())
    leggibili = [] if not _sezione_aperta("fonti") else pubblico.versioni_leggibili() if _riservato() else versioni.versioni_in_uso()
    for v in sorted(leggibili, key=lambda v: v.pk):
        corpo += _url(f"{radice}/lettore/{v.pk}", v.retrieved_at.date().isoformat() if v.retrieved_at else None)
    return _xml(corpo, "urlset")


@require_GET
def sitemap_schede(request, pagina: int):
    if not _sezione_aperta("schede") or pagina < 1:
        return HttpResponse(status=404)
    radice = base(request)
    ids = _schede_indicizzabili()[(pagina - 1) * PER_FILE:pagina * PER_FILE]
    if not ids:
        return HttpResponse(status=404)
    return _xml("".join(_url(f"{radice}/schede/{pk}") for pk in ids), "urlset")
