"""openMGH nel catalogo e importazione di un volume dal portale, senza rete (REQ-CON-06, REQ-CON-07, REQ-CON-08)."""
import io
import zipfile

import pytest

from apps.factoids.models import Mention
from apps.sources.catalogo import aggiorna_catalogo, importa_edizione
from apps.sources.models import Edizione
from rfm.portali import HOST_AMMESSI, OPENMGH_BASE, OPENMGH_ELENCO, ErrorePortale, OpenMGH

from ..conftest import FIXTURES


def risposte():
    out = {OPENMGH_ELENCO: (FIXTURES / "portali" / "openmgh.html").read_bytes()}
    for f in (FIXTURES / "openmgh").glob("*.xml"):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.write(f, f.name)
        out[f"{OPENMGH_BASE}{f.stem}.zip"] = buf.getvalue()
    return out


@pytest.fixture
def portale():
    pagine = risposte()

    def fetch(url):
        if url not in pagine:
            raise ErrorePortale(f"{url}: HTTP 404")
        return pagine[url]
    fetch.pagine = pagine
    return fetch


@pytest.mark.req("REQ-CON-06", "REQ-CON-07")
def test_catalogo_openmgh(portale):
    voci = OpenMGH().catalogo(portale)
    # un volume elencato due volte conta una volta; un indirizzo su un altro sito si ignora
    assert [(v.codice, v.gruppo, v.tipo, v.periodo) for v in voci] == [
        ("bsb99999991", "SS di prova", "narrativa", ""), ("bsb99999993", "SS di prova", "epistolare", ""),
        ("bsb99999992", "Die Urkunden di prova", "documentaria", "1195-1198")]
    assert voci[0].titolo == "Chronica de prova 1273/88-1376 (MGH Prova 1)"
    assert {"mgh.de", "data.mgh.de"} <= HOST_AMMESSI
    with pytest.raises(ErrorePortale, match="nessuna edizione"):
        OpenMGH().catalogo(lambda url: b"<html><body>Wartung</body></html>")


@pytest.mark.req("REQ-CON-06", "REQ-CON-08")
def test_importa_un_volume_di_diplomi(db, portale):
    assert aggiorna_catalogo(["openmgh"], fetch=portale)["openmgh"]["nuove"] == 3
    ed = Edizione.objects.get(codice="bsb99999992")
    versione, nuova = importa_edizione(ed, fetch=portale)
    assert nuova and (versione.source.slug, versione.source.portal) == ("mgh-bsb99999992", "openMGH")
    d = versione.documents.get(xml_id="D_Pr_1")
    assert (d.title, d.doc_type, d.date_not_before.isoformat(), d.date_cert) == ("D Pr 1", "diploma", "1195-06-25", "high")
    assert d.segments.first().riferimento["ref"] == "p. 3, r. 17"
    assert versione.documents.count() == 3 and not Mention.objects.exists()
    assert versione.outcome == "accettato con riserva"            # manca il DOI: i file openMGH non ne hanno
    assert importa_edizione(ed, fetch=portale) == (versione, False)


@pytest.mark.req("REQ-CON-06", "REQ-CON-08")
def test_importa_un_opera_e_rifiuta_ciò_che_non_è_un_archivio(db, portale):
    aggiorna_catalogo(["openmgh"], fetch=portale)
    versione, _ = importa_edizione(Edizione.objects.get(codice="bsb99999991"), fetch=portale)
    assert versione.documents.count() == 5 and versione.source.kind == "narrativa"
    portale.pagine[f"{OPENMGH_BASE}bsb99999993.zip"] = b"<html>non uno zip</html>"
    with pytest.raises(ErrorePortale, match="non ha restituito un archivio zip"):
        importa_edizione(Edizione.objects.get(codice="bsb99999993"), fetch=portale)


@pytest.mark.req("REQ-CON-07")
def test_catalogo_se_nessun_portale_risponde(db):
    def giu(url):
        raise ErrorePortale(f"{url}: HTTP 503")
    with pytest.raises(ErrorePortale, match="503"):
        aggiorna_catalogo(fetch=giu)
