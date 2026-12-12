"""Lettore minimo dei file .rds di R (REQ-CON-06): tabelle scritte qui secondo il formato XDR di «R Internals» 1.8.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import gzip
import math
import struct

import pytest

from rfm import rds
from rfm import regesta as ri

pytestmark = pytest.mark.req("REQ-CON-06")


def i(v):
    return struct.pack(">i", v)


def char(s, latin1=False):
    if s is None:
        return i(9) + i(-1)
    b = s.encode("latin-1" if latin1 else "utf-8")
    return i(9 | (1 << 14 if latin1 else 1 << 15)) + i(len(b)) + b


def sym(nome):
    return i(1) + char(nome)


def ref(n):
    return i(255 | (n << 8))


NIL = i(254)


def coppie(voci, attributi=False):
    """Lista di coppie (attributi): [(tag in byte, valore in byte)]."""
    out = b""
    for tag, valore in voci:
        out += i(2 | (1 << 10)) + tag + valore
    return out + NIL


def stringhe(vs, attr=b""):
    return i(16 | ((1 << 9) if attr else 0)) + i(len(vs)) + b"".join(char(v) for v in vs) + attr


def reali(vs, attr=b""):
    return i(14 | ((1 << 9) if attr else 0)) + i(len(vs)) + struct.pack(f">{len(vs)}d", *vs) + attr


def interi(vs, tipo=13):
    return i(tipo) + i(len(vs)) + b"".join(i(rds.NA_INT if v is None else v) for v in vs)


def altrep(classe, stato):
    info = coppie([(b"", sym(classe))]).replace(i(2 | (1 << 10)) + b"", i(2), 1)
    return i(238) + info + stato + NIL


def tabella(colonne: list[bytes], nomi: list[str], righe: bytes, versione=3) -> bytes:
    attr = coppie([(sym("names"), stringhe(nomi)), (sym("class"), stringhe(["data.frame"])),
                   (sym("row.names"), righe)])
    corpo = i(19 | (1 << 9)) + i(len(colonne)) + b"".join(colonne) + attr
    testa = b"X\n" + i(versione) + i(0x40501) + i(0x30500) + ((i(5) + b"UTF-8") if versione == 3 else b"")
    return testa + corpo


def scrivi(tmp_path, dati, nome="t.rds", comprimi=True):
    f = tmp_path / nome
    f.write_bytes(gzip.compress(dati) if comprimi else dati)
    return f


def test_tabella_con_tipi_na_e_forme_compatte(tmp_path):
    classe_data = coppie([(sym("class"), stringhe(["Date"]))])
    colonne = [stringhe(["Friedrich II", None, "Città"]),
               reali([1.5, float("nan"), -247504.0], attr=classe_data),
               interi([1, None, 3]),
               interi([1, 0, None], tipo=10),
               altrep("compact_intseq", reali([3.0, 10.0, 2.0])),
               altrep("compact_realseq", reali([3.0, 0.5, 0.25])),
               altrep("wrap_real", i(19) + i(2) + reali([7.0, 8.0, 9.0]) + interi([0, 0]))]
    nomi = ["testo", "data", "intero", "logico", "seq", "seqr", "avvolto"]
    f = scrivi(tmp_path, tabella(colonne, nomi, interi([rds.NA_INT, -3])))
    t = rds.leggi_tabella(f)
    assert list(t) == nomi
    assert t["testo"] == ["Friedrich II", None, "Città"]
    assert t["data"][0] == 1.5 and math.isnan(t["data"][1]) and ri.da_giorni(t["data"][2]).isoformat() == "1292-05-10"
    assert t["intero"] == [1, None, 3] and t["logico"] == [True, False, None]
    assert t["seq"] == [10, 12, 14] and t["seqr"] == [0.5, 0.75, 1.0] and t["avvolto"] == [7.0, 8.0, 9.0]
    assert list(rds.righe(f))[1]["testo"] is None


def test_riferimenti_testi_latin1_versione_2_e_differiti(tmp_path):
    # un attributo con il nome dato da un riferimento al primo simbolo letto; testo latin-1; versione 2, non compresso
    differito = altrep("deferred_string", coppie([(b"", interi([5, None, 7]))]).replace(i(2 | (1 << 10)) + b"", i(2), 1))
    attr = coppie([(sym("names"), stringhe(["a", "b"])), (ref(1), stringhe(["x"])), (i(255) + i(1), stringhe(["y"]))])
    corpo = i(19 | (1 << 9)) + i(2) + (i(16) + i(1) + char("Würzburg", latin1=True)) + differito + attr
    f = scrivi(tmp_path, b"X\n" + i(2) + i(0) + i(0) + corpo, comprimi=False)
    assert rds.leggi_tabella(f) == {"a": ["Würzburg"], "b": ["5", None, "7"]}


@pytest.mark.parametrize("dati, messaggio", [
    (b"A\n", "XDR"),
    (b"X\n" + i(4) + i(0) + i(0), "versione di serializzazione 4"),
    (b"X\n" + i(2) + i(0) + i(0) + interi([1]), "nomi di colonna"),
    (b"X\n" + i(2) + i(0) + i(0) + i(19) + i(1) + i(25), "tipo R 25"),
    (b"X\n" + i(2) + i(0) + i(0) + i(19) + i(1) + altrep("altra_forma", NIL), "altra_forma"),
    (b"X\n" + i(2) + i(0) + i(0) + i(2) + NIL + i(14), "finisce con il tipo 14"),
])
def test_formati_non_supportati(tmp_path, dati, messaggio):
    with pytest.raises(rds.FormatoNonSupportato, match=messaggio):
        rds.leggi_tabella(scrivi(tmp_path, dati, comprimi=False))


def test_compressioni_diverse_da_gzip(tmp_path):
    with pytest.raises(rds.FormatoNonSupportato, match="bzip2 o xz"):
        rds.leggi_tabella(scrivi(tmp_path, b"BZh91AY", comprimi=False))


def test_regesti_da_rds(tmp_path):
    colonne = [stringhe(["Friedrich II"]), stringhe(["p"]), stringhe(["1292-05-10_1"]), interi([1292]),
               reali([-247504.0]), reali([-247504.0]), stringhe(["Frankfurt"]), reali([8.68]), reali([50.11]),
               interi([2925533])]
    nomi = ["issuer_clean", "Person.ID", "uri", "year", "date_min", "date_max", "locnorm", "lon", "lat", "geonamesid"]
    f = scrivi(tmp_path, tabella(colonne, nomi, interi([rds.NA_INT, -1])), nome="regesta_raw.rds")
    (r,) = ri.leggi_righe(ri.righe_da_file(f))
    assert (r.uri, r.da.isoformat(), r.luogo, r.geonames) == ("1292-05-10_1", "1292-05-10", "Frankfurt", "2925533")


def test_coppia_con_attributi_propri(tmp_path):
    attr = i(2 | (1 << 9) | (1 << 10)) + NIL + sym("names") + stringhe(["z"]) + NIL
    f = scrivi(tmp_path, b"X\n" + i(2) + i(0) + i(0) + i(19 | (1 << 9)) + i(1) + stringhe(["v"]) + attr)
    assert rds.leggi_tabella(f) == {"z": ["v"]}
