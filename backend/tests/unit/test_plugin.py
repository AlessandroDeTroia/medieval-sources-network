"""Registro dei plugin: moduli sostituibili con versione e riferimenti."""
import pytest

from rfm import plugins
from rfm.plugins import PluginInfo


@pytest.mark.req("REQ-ARR-04", "REQ-NF-02")
def test_ogni_plugin_dichiara_versione_e_riferimenti():
    available = plugins.available()
    assert {(p.kind, p.name) for p in available} >= {("connector", "textor"), ("connector", "mezzogiorno-medievale"),
                                                     ("enricher", "coreferenza-regole")}
    for p in available:
        assert p.version.count(".") == 2
        assert p.references, f"{p.name} senza riferimenti bibliografici"
        assert p.description


@pytest.mark.req("REQ-ARR-04")
def test_registrare_un_plugin_lo_rende_disponibile(monkeypatch):
    monkeypatch.setattr(plugins, "_REGISTRY", dict(plugins._REGISTRY))
    plugins.register(PluginInfo(kind="connector", name="prova", version="0.0.1", factory=lambda: "ok",
                                references=["Rif. 2020"]))
    assert plugins.get("connector", "prova").factory() == "ok"
    assert [p.name for p in plugins.available("connector")] == ["mezzogiorno-medievale", "openmgh", "prova", "textor"]


@pytest.mark.req("REQ-ARR-04")
def test_plugin_sconosciuto_elenca_quelli_disponibili():
    with pytest.raises(KeyError, match="disponibili: textor, mezzogiorno-medievale"):
        plugins.get("connector", "inesistente")
    with pytest.raises(KeyError, match="nessuno"):
        plugins.get("misura", "inesistente")
