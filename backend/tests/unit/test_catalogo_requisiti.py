"""Il catalogo dei requisiti è ben formato: identificativi unici, stati ammessi."""
import re

import pytest
import yaml

from tests.conftest import CATALOGUE


def test_catalogo_ben_formato(catalogue):
    raw = yaml.safe_load(CATALOGUE.read_text(encoding="utf-8"))
    ids = [r["id"] for s in raw["sezioni"] for r in s["requisiti"]]
    assert len(ids) == len(set(ids)), "identificativi duplicati"
    for rid, r in catalogue.items():
        assert re.fullmatch(r"REQ-[A-Z]+-[0-9A-Z]+", rid)
        assert r["stato"] in {"implementato", "parziale", "previsto"}
        assert r["titolo"].strip()


@pytest.mark.req("REQ-NF-05")
def test_licenza_agpl_dichiarata():
    root = CATALOGUE.parents[1]
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in (root / "LICENSE").read_text(encoding="utf-8")
    assert "AGPL-3.0-or-later" in (root / "CITATION.cff").read_text(encoding="utf-8")


@pytest.mark.req("REQ-NF-01")
def test_attribuzione_in_readme_e_citazione():
    root = CATALOGUE.parents[1]
    for name in ("README.md", "CITATION.cff"):
        text = (root / name).read_text(encoding="utf-8")
        assert "De Troia" in text and "0009-0004-0661-6516" in text, name
