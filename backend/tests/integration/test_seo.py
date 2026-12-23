"""Motori di ricerca (REQ-NF-13): testata per pagina, robots.txt, mappe del sito e configurazione di nginx.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import html as html_std
import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from apps.prosopography.models import Entity, ExternalId
from apps.sources.services import import_version
from config import presentazione, seo

ROOT = Path(__file__).resolve().parents[3]
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


@pytest.fixture(autouse=True)
def nomi_di_dominio(settings):
    settings.ALLOWED_HOSTS = ["testserver", "network.cesura.info"]
    settings.INDICE_MENZIONI = 1                # le fonti di prova sono brevi: la soglia ha un collaudo suo


def chiedi_testa(client, percorso, parte=None):
    r = client.get("/api/seo/testa/", {"percorso": percorso, **({"parte": parte} if parte else {})},
                   HTTP_HOST="network.cesura.info")
    assert r.status_code == 200 and r["Content-Type"].startswith("text/html")
    return r.content.decode()


def json_ld(html):
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    return json.loads(m.group(1))


def citata(versione):
    return Entity.objects.filter(mentions__isnull=False, merged_into__isnull=True).distinct().order_by("pk").first()


@pytest.mark.req("REQ-NF-13", "REQ-NF-12")
def test_pagina_iniziale_con_sito_e_dati_e_crediti(versione, anonimo, settings):
    settings.MSN_URL_PUBBLICO = "https://network.cesura.info/"
    html = chiedi_testa(anonimo, "/")
    assert "<title>Medieval Sources Network – reti sociali nelle fonti medievali</title>" in html
    assert '<link rel="canonical" href="https://network.cesura.info/" />' in html
    assert 'property="og:locale" content="it_IT"' in html
    dati = json_ld(html)["@graph"]
    sito = next(d for d in dati if d["@type"] == "WebSite")
    assert sito["creator"]["name"] == "Alessandro De Troia" and "0009-0004-0661-6516" in sito["creator"]["sameAs"]
    assert sito["contributor"]["name"] == "Fulvio Delle Donne" and sito["contributor"]["url"] == "https://www.fulviodelledonne.it"
    assert sito["isPartOf"] == {"@type": "ResearchProject", "name": "CESURA", "url": "https://www.cesura.info"}
    pagina = next(d for d in dati if d["@type"] == "AboutPage")                # presenta il progetto (REQ-UI-49)
    assert pagina["about"]["@id"] == sito["@id"]
    codice = next(d for d in dati if d["@type"] == "SoftwareSourceCode")       # il DOI con cui si cita il portale
    assert pagina["mentions"]["@id"] == codice["@id"] and codice["creator"] == sito["creator"]
    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert re.search(rf'value: "{re.escape(codice["identifier"]["value"])}"\s+description: "Tutte le versioni"', cff)
    assert f'repository-code: "{codice["codeRepository"]}"' in cff
    html = chiedi_testa(anonimo, "/fonti")
    assert '<link rel="canonical" href="https://network.cesura.info/fonti" />' in html
    dataset = json_ld(html)
    assert dataset["@type"] == "Dataset" and dataset["url"] == "https://network.cesura.info/fonti"
    assert dataset["license"].endswith("by-nc-sa/4.0/") and len(dataset["description"]) >= 50


@pytest.mark.req("REQ-NF-13")
def test_scheda_con_nome_fonte_e_dati_strutturati(versione, anonimo):
    e = citata(versione)
    e.attrs = {}
    e.save()
    e.external_ids.filter(scheme="wikidata").delete()
    ExternalId.objects.create(entity=e, scheme="wikidata", value="https://www.wikidata.org/wiki/Q12345")   # come nelle fonti
    ExternalId.objects.create(entity=e, scheme="wikidata", value="Q12345")          # lo stesso, scritto come codice
    ExternalId.objects.create(entity=e, scheme="wikidata", value="http://www.wikidata.org/entity/Q678")
    ExternalId.objects.create(entity=e, scheme="wikidata", value="https://www.wikidata.org/wiki/Property:P31")
    ExternalId.objects.create(entity=e, scheme="wikidata", value="Q9", ignored=True)
    html = chiedi_testa(anonimo, f"/schede/{e.pk}")
    assert f"<title>{e.label} (" in html and "Cronaca di prova" in html
    assert f'<link rel="canonical" href="http://network.cesura.info/schede/{e.pk}" />' in html
    pagina = json_ld(html)
    assert pagina["@type"] == "WebPage" and pagina["about"]["name"] == e.label
    assert pagina["about"]["sameAs"] == [f"https://www.wikidata.org/entity/{q}" for q in ("Q12345", "Q678")]
    descr = re.search(r'<meta name="description" content="([^"]*)"', html).group(1)
    assert len(descr) <= seo.DESCRIZIONE_MAX
    corpo = chiedi_testa(anonimo, f"/schede/{e.pk}", "corpo")
    assert corpo.startswith('<main class="senza-js">') and f"<h1>{e.label}" in corpo and 'href="/schede"' in corpo


@pytest.mark.req("REQ-NF-13")
def test_scheda_ricondotta_rimanda_alla_principale(versione, anonimo):
    a, b = Entity.objects.filter(mentions__isnull=False).distinct().order_by("pk")[:2]
    a.merged_into = b
    a.save()
    html = chiedi_testa(anonimo, f"/schede/{a.pk}")
    assert f'href="http://network.cesura.info/schede/{b.pk}"' in html
    mappa = ET.fromstring(anonimo.get("/sitemap-schede-1.xml").content)
    indirizzi = [u.text for u in mappa.findall("s:url/s:loc", NS)]
    assert f"http://testserver/schede/{b.pk}" in indirizzi and f"http://testserver/schede/{a.pk}" not in indirizzi


@pytest.mark.req("REQ-NF-13")
def test_nomi_pericolosi_restano_testo(versione, anonimo):
    e = citata(versione)
    e.label = 'Ugo </script><script>alert(1)</script> "il <b>Breve</b>"'
    e.save()
    html = chiedi_testa(anonimo, f"/schede/{e.pk}")
    assert "<script>alert" not in html and "<b>" not in html
    assert json_ld(html)["about"]["name"] == e.label          # nel JSON-LD il nome torna identico


@pytest.mark.req("REQ-NF-13")
def test_pagine_di_servizio_e_inesistenti_non_si_indicizzano(versione, anonimo):
    for percorso in ("/amministrazione", "/revisione", "/accedi", "/qualcosa", "/schede/999999", "/lettore/999999"):
        html = chiedi_testa(anonimo, percorso)
        assert '<meta name="robots" content="noindex, follow" />' in html and "canonical" not in html


@pytest.mark.req("REQ-NF-13")
def test_lettore_rimanda_alla_versione_in_uso(fonte, fixture_path, anonimo):
    vecchia = import_version(fonte, fixture_path)
    nuova = import_version(fonte, fixture_path)
    html = chiedi_testa(anonimo, f"/lettore/{vecchia.pk}")
    assert f'<link rel="canonical" href="http://network.cesura.info/lettore/{nuova.pk}" />' in html
    assert json_ld(html)["@type"] == "CreativeWork" and "Cronaca di prova" in html
    fonte.attiva = False
    fonte.save()
    assert "noindex" in chiedi_testa(anonimo, f"/lettore/{nuova.pk}")


@pytest.mark.req("REQ-NF-13")
def test_robots_e_mappe_del_sito(versione, anonimo, settings):
    settings.MSN_URL_PUBBLICO = "https://network.cesura.info"
    r = anonimo.get("/robots.txt")
    assert r["Content-Type"].startswith("text/plain")
    testo = r.content.decode()
    assert "Disallow: /admin/\n" in testo and "Disallow: /api/\n" in testo
    for servizio in ("/accedi", "/amministrazione", "/revisione"):     # bloccate, il loro «noindex» non si leggerebbe
        assert servizio not in testo and "noindex" in chiedi_testa(anonimo, servizio)
    assert "Sitemap: https://network.cesura.info/sitemap.xml" in testo
    indice = ET.fromstring(anonimo.get("/sitemap.xml").content)
    assert indice.tag.endswith("sitemapindex")
    mappe = [s.text for s in indice.findall("s:sitemap/s:loc", NS)]
    assert mappe == ["https://network.cesura.info/sitemap-pagine.xml", "https://network.cesura.info/sitemap-schede-1.xml"]
    pagine = [u.text for u in ET.fromstring(anonimo.get("/sitemap-pagine.xml").content).findall("s:url/s:loc", NS)]
    assert pagine[:5] == [f"https://network.cesura.info{p}" for p in ("/", "/fonti", "/schede", "/esplora", "/bibliografia")]
    assert f"https://network.cesura.info/lettore/{versione.pk}" in pagine
    assert anonimo.get("/sitemap-schede-2.xml").status_code == 404
    assert anonimo.get("/sitemap-schede-0.xml").status_code == 404


@pytest.mark.req("REQ-NF-13")
def test_mappe_divise_oltre_il_limite_del_protocollo(versione, anonimo, monkeypatch):
    monkeypatch.setattr(seo, "PER_FILE", 2)
    n = len(seo._schede_indicizzabili())
    mappe = ET.fromstring(anonimo.get("/sitemap.xml").content).findall("s:sitemap/s:loc", NS)
    assert len(mappe) == 1 + -(-n // 2)
    assert len(ET.fromstring(anonimo.get("/sitemap-schede-1.xml").content).findall("s:url", NS)) == 2


@pytest.mark.req("REQ-NF-13", "REQ-NF-10")
def test_installazione_riservata_fuori_dai_motori(versione, anonimo, settings):
    settings.ACCESSO_RISERVATO = True
    assert anonimo.get("/robots.txt").content.decode() == "User-agent: *\nDisallow: /\n"
    assert anonimo.get("/sitemap.xml").status_code == 404
    assert anonimo.get("/sitemap-pagine.xml").status_code == 404
    assert anonimo.get("/sitemap-schede-1.xml").status_code == 404
    # la testata risponde anche senza accesso (la pagina deve avere un titolo), ma senza dati e fuori dagli indici
    html = chiedi_testa(anonimo, f"/schede/{citata(versione).pk}")
    assert "noindex" in html and citata(versione).label not in html and "canonical" not in html
    assert anonimo.get("/api/fonti/").status_code == 401           # il resto dell'API resta riservato


@pytest.mark.req("REQ-NF-13")
def test_accorcia_descrizioni():
    assert seo._accorcia("breve") == "breve"
    lunga = seo._accorcia("parola " * 60)
    assert len(lunga) <= seo.DESCRIZIONE_MAX and lunga.endswith("…")


@pytest.mark.req("REQ-NF-13")
def test_nginx_inserisce_la_testata_e_inoltra_robots_e_mappe():
    nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    pagine = nginx[nginx.index("location / {"):]
    assert "ssi on;" in pagine
    assert "internal;" in nginx and "/api/seo/testa/?parte=$msn_seo_parte&percorso=$msn_seo_percorso" in nginx
    assert re.search(r"location ~ \^/\(robots\\\.txt\|sitemap", nginx)
    indice = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert '<!--# include virtual="/__seo/testa$msn_pagina" stub="testa_predefinita" -->' in indice
    assert '<!--# include virtual="/__seo/corpo$msn_pagina" stub="vuoto" -->' in indice
    assert '<!--# config errmsg="" -->' in indice       # se Django non risponde, nessun messaggio d'errore in pagina
    assert "proxy_intercept_errors on;" in nginx and "= @msn_seo_vuoto" in nginx   # né le sue risposte d'errore
    # senza nginx resta una testata completa
    assert "<title>" in indice and 'name="description"' in indice


@pytest.mark.req("REQ-NF-13")
@pytest.mark.django_db
def test_la_testata_non_arriva_mai_compressa(client):
    """nginx la inserisce tale e quale nella pagina: compressa, i byte del gzip apparivano in cima al sito."""
    for parte in (None, "corpo"):
        r = client.get("/api/seo/testa/", {"percorso": "/esplora", **({"parte": parte} if parte else {})},
                       HTTP_HOST="network.cesura.info", HTTP_ACCEPT_ENCODING="gzip, deflate, br")
        assert r.status_code == 200 and not r.has_header("Content-Encoding")
        assert r.content.decode().lstrip().startswith("<")
    # nginx non passa a Django la compressione accettata dal browser
    nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    seo = nginx[nginx.index("location ~ ^/__seo/"):nginx.index("location @msn_seo_vuoto")]
    assert 'proxy_set_header Accept-Encoding "";' in seo


@pytest.mark.req("REQ-NF-13", "REQ-NF-14")
def test_installazione_riservata_con_esplora_pubblica_solo_esplora_negli_indici(versione, anonimo, settings):
    settings.ACCESSO_RISERVATO = True
    settings.SEZIONI_PUBBLICHE = ["esplora"]
    settings.MSN_URL_PUBBLICO = "https://network.cesura.info"
    robots = anonimo.get("/robots.txt").content.decode()
    assert robots.startswith("User-agent: *\nDisallow: /\nAllow: /$\nAllow: /?\nAllow: /esplora$\nAllow: /esplora?\n")
    # Google esegue il JavaScript: script e letture aperte di Esplora non vanno bloccati, o vede una pagina vuota
    for aperto in ("Allow: /assets/", "Allow: /api/esplora/$", "Allow: /api/esplora/?", "Allow: /api/sessione/$",
                   "Allow: /api/livelli/$", "Allow: /anteprima.png$"):
        assert aperto in robots
    # le pagine collegate da ogni pagina si leggono, per trovarvi il «noindex»
    for servizio in ("/accedi", "/privacy", "/note-legali", "/come-citare"):
        assert f"Allow: {servizio}$\nAllow: {servizio}?\n" in robots and "noindex" in chiedi_testa(anonimo, servizio)
    assert "/api/fonti/" not in robots and "Allow: /api/\n" not in robots and "Allow: /schede" not in robots
    assert "Sitemap: https://network.cesura.info/sitemap.xml" in robots
    mappe = [s.text for s in ET.fromstring(anonimo.get("/sitemap.xml").content).findall("s:sitemap/s:loc", NS)]
    assert mappe == ["https://network.cesura.info/sitemap-pagine.xml"]
    pagine = [u.text for u in ET.fromstring(anonimo.get("/sitemap-pagine.xml").content).findall("s:url/s:loc", NS)]
    assert pagine == ["https://network.cesura.info/", "https://network.cesura.info/esplora"]
    assert anonimo.get("/sitemap-schede-1.xml").status_code == 404
    html = chiedi_testa(anonimo, "/esplora")
    assert "Esplora le reti sociali delle fonti" in html and "noindex" not in html and "canonical" in html
    corpo = chiedi_testa(anonimo, "/", parte="corpo")                    # dalla pagina iniziale solo sezioni aperte
    assert 'href="/esplora"' in corpo and 'href="/fonti"' not in corpo and 'href="/schede"' not in corpo
    html = chiedi_testa(anonimo, f"/schede/{citata(versione).pk}")
    assert "noindex" in html and citata(versione).label not in html
    assert "noindex" in chiedi_testa(anonimo, "/fonti")
    html = chiedi_testa(anonimo, "/")
    assert "noindex" not in html and "consultabili" not in html and "Dataset" not in html      # nessun dato riservato


@pytest.mark.req("REQ-UI-49", "REQ-NF-13")
def test_pagina_del_progetto_negli_indici_solo_se_c_e_una_parte_pubblica(db, anonimo, settings):
    html = chiedi_testa(anonimo, "/")
    assert "<title>Medieval Sources Network – reti sociali nelle fonti medievali</title>" in html and "noindex" not in html
    descrizione = re.search(r'name="description" content="([^"]*)"', html).group(1)
    assert "Mezzogiorno medievale" in descrizione and not descrizione.endswith("…")      # intera, non tagliata
    # il primo indirizzo della pagina rimanda alla pagina iniziale
    assert re.search(r'rel="canonical" href="https?://[^/"]+/"', chiedi_testa(anonimo, "/progetto"))
    settings.ACCESSO_RISERVATO = True                    # del tutto riservato: fuori dagli indici come il resto
    assert "noindex" in chiedi_testa(anonimo, "/")


def _testo(sorgente: str) -> str:
    """Il testo di una pagina Vue: senza marcatura, con le variabili dei crediti al loro posto e gli spazi normali."""
    for variabile, valore in (("portale", seo.PORTALE), ("autore", "Alessandro De Troia"), ("progetto", "CESURA")):
        sorgente = sorgente.replace("{{ C.%s }}" % variabile, valore)
    return " ".join(html_std.unescape(re.sub(r"<[^>]*>", "", sorgente)).split())


@pytest.mark.req("REQ-NF-13", "REQ-UI-49")
def test_la_pagina_iniziale_si_legge_senza_javascript(db, anonimo, settings):
    settings.ACCESSO_RISERVATO = True
    settings.SEZIONI_PUBBLICHE = ["esplora"]
    corpo = chiedi_testa(anonimo, "/", "corpo")
    assert f"<h1>{presentazione.TITOLO}</h1>" in corpo and corpo.count("<h2>") == len(presentazione.SEZIONI) + 1
    letto = _testo(corpo)
    # la presentazione è una copia della pagina «Il progetto»: ogni frase dev'essere ancora là
    sorgenti = ROOT / "frontend" / "src"
    pagina = _testo((sorgenti / "views" / "ProgettoView.vue").read_text(encoding="utf-8"))
    crediti = (sorgenti / "crediti.ts").read_text(encoding="utf-8")
    assert presentazione.TITOLO in pagina
    for frase in (presentazione.APERTURA, *(p for titolo, paragrafi in presentazione.SEZIONI for p in (titolo, *paragrafi))):
        assert frase in pagina and frase in letto, frase
    collegati = crediti[crediti.index("PROGETTI_COLLEGATI"):]
    assert [url for _, url, *_ in presentazione.PROGETTI] == re.findall(r"url: '([^']+)'", collegati)      # tutti, nell'ordine
    for nome, url, descrizione, legame in presentazione.PROGETTI:
        assert all(t in crediti for t in (f"'{nome}'", f"'{url}'", descrizione, legame)), nome
        assert f'href="{url}"' in corpo and descrizione in letto and legame in letto
    # la stessa descrizione dal server e mentre si naviga
    descrizione = re.search(r'name="description" content="([^"]*)"', chiedi_testa(anonimo, "/")).group(1)
    assert html_std.unescape(descrizione) in (sorgenti / "router.ts").read_text(encoding="utf-8")
    # del tutto riservato: niente presentazione
    settings.SEZIONI_PUBBLICHE = []
    assert "<h2>" not in chiedi_testa(anonimo, "/", "corpo")


@pytest.mark.req("REQ-NF-13")
def test_l_interfaccia_conosce_l_indirizzo_pubblico(db, anonimo, settings):
    settings.MSN_URL_PUBBLICO = "https://network.cesura.info/"
    for percorso in ("/", "/accedi"):                       # anche dalle pagine senza canonico si passa a quelle che l'hanno
        assert '<meta name="msn-indirizzo-pubblico" content="https://network.cesura.info" />' in chiedi_testa(anonimo, percorso)
    settings.MSN_URL_PUBBLICO = ""
    assert "msn-indirizzo-pubblico" not in chiedi_testa(anonimo, "/")


@pytest.mark.req("REQ-NF-13")
def test_immagine_di_anteprima(db, anonimo, settings):
    settings.MSN_URL_PUBBLICO = "https://network.cesura.info"
    html = chiedi_testa(anonimo, "/")
    assert '<meta property="og:image" content="https://network.cesura.info/anteprima.png" />' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    png = (ROOT / "frontend" / "public" / "anteprima.png").read_bytes()
    larghezza, altezza = struct.unpack(">II", png[16:24])                # misure dichiarate = misure del file
    assert png.startswith(b"\x89PNG") and f'og:image:width" content="{larghezza}"' in html
    assert f'og:image:height" content="{altezza}"' in html


@pytest.mark.req("REQ-NF-13")
def test_nginx_risponde_404_agli_indirizzi_che_l_interfaccia_non_conosce():
    nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    mappa = nginx[nginx.index("map $msn_pagina $msn_sconosciuta {"):]
    noti = [re.compile(r) for r in re.findall(r'"~(\^[^"]*)"\s+"";', mappa[:mappa.index("}\n")])]
    percorsi = re.findall(r"path: '([^']+)'", (ROOT / "frontend" / "src" / "router.ts").read_text(encoding="utf-8"))
    assert len(percorsi) > 10
    for p in percorsi:                                       # un indirizzo nuovo dell'interfaccia va aggiunto a nginx.conf
        esempi = [re.sub(r"/:\w+\??", "/12", p)] + ([re.sub(r"/:\w+\?", "", p)] if p.endswith("?") else [])
        assert all(any(r.search(e) for r in noti) for e in esempi), p
    for p in ("/qualcosa", "/favicon.ico", "/schede/1/altro", "/fontix", "/wp-login.php"):
        assert not any(r.search(p) for r in noti), p
    pagine = nginx[nginx.index("location @interfaccia {"):]
    assert "if ($msn_sconosciuta) { return 404; }" in pagine and "error_page 404 /index.html;" in pagine


@pytest.mark.req("REQ-UI-51", "REQ-UI-52", "REQ-NF-13")
@pytest.mark.parametrize("percorso,titolo", [("/privacy", "Informativa sulla privacy"), ("/note-legali", "Note legali"),
                                             ("/come-citare", "Come citare")])
def test_pagine_del_pie_di_pagina_con_la_loro_testata_anche_riservate_ma_non_indicizzate(db, anonimo, settings, percorso, titolo):
    for riservato in (False, True):
        settings.ACCESSO_RISERVATO = riservato
        html = chiedi_testa(anonimo, percorso)
        assert f"<title>{titolo} – Medieval Sources Network</title>" in html and "noindex" in html
