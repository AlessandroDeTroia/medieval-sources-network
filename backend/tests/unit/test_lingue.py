"""Le parole che il server scrive nelle risposte di Esplora e che l'interfaccia traduce (REQ-UI-57, docs/lingue.md).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import ast
import json
import re
from pathlib import Path

import pytest

from config.lingue import con_lingua, separa, tr
from rfm import appartenenze, azioni, titoli

ROOT = Path(__file__).resolve().parents[3]
TESTI = json.loads((ROOT / "frontend" / "src" / "lingue" / "server.json").read_text(encoding="utf-8"))

VOCABOLARIO = ROOT / "backend" / "rfm" / "config" / "relazioni.json"
GERARCHIA = VOCABOLARIO.with_name("gerarchia_relazioni.json")


def _nel_codice() -> str:
    """Tutte le stringhe dei moduli del server che rispondono a Esplora, una per riga; un valore inserito diventa «{}»."""
    righe = []
    for cartella in ("apps", "config", "rfm"):
        for p in (ROOT / "backend" / cartella).rglob("*.py"):
            for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
                if isinstance(n, ast.Constant) and isinstance(n.value, str):
                    righe.append(n.value)
                elif isinstance(n, ast.JoinedStr):
                    righe.append("".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values))
    return "\n".join(righe)


@pytest.mark.req("REQ-UI-57")
def test_i_nomi_di_livelli_e_relazioni_sono_tutti_traducibili():
    vocabolario = json.loads(VOCABOLARIO.read_text(encoding="utf-8"))

    trovate = set(vocabolario["livelli"].values())
    for t in [*vocabolario["tipi"], *json.loads(GERARCHIA.read_text(encoding="utf-8"))["generali"]]:
        trovate |= {t[k] for k in ("label", "inverso", "significato") if t.get(k)}
    assert len(trovate) > 20 and trovate - set(TESTI) == set()


@pytest.mark.req("REQ-UI-57", "REQ-MOD-03")
def test_i_nomi_di_titoli_e_ruoli_sono_tutti_traducibili():
    assert {v["valore"] for v in titoli.valori()} | {r["etichetta"] for r in titoli.ruoli()} <= set(TESTI)


@pytest.mark.req("REQ-UI-57", "REQ-ARR-22")
def test_i_nomi_delle_azioni_delle_cronache_sono_tutti_traducibili():
    assert azioni.valori() <= set(TESTI)


@pytest.mark.req("REQ-UI-57", "REQ-MOD-04")
def test_le_parole_di_appartenenze_ed_eventi_sono_tutte_traducibili():
    assert {v["etichetta"] for voci in appartenenze.carica().values() for v in voci} <= set(TESTI)


@pytest.mark.req("REQ-UI-57")
def test_ogni_testo_da_tradurre_c_e_ancora_nel_codice_del_server():
    """Se una frase cambia nel server e non qui, nelle altre lingue tornerebbe in italiano senza che nessuno lo dica."""
    codice = (_nel_codice() + VOCABOLARIO.read_text(encoding="utf-8") + GERARCHIA.read_text(encoding="utf-8")
              + " ".join(v["valore"] for v in titoli.valori()) + " ".join(r["etichetta"] for r in titoli.ruoli())
              + " ".join(v["etichetta"] for voci in appartenenze.carica().values() for v in voci)
              + " ".join(azioni.valori())).lower()   # «Registri perduti» nelle frasi è minuscolo
    perse = []
    for testo in TESTI:
        # si cercano i pezzi tra un valore e l'altro: le frasi composte a tratti non stanno in una stringa sola
        pezzi = re.split(r"\{\w+\}|(?<=[.:;]) | \(qui porta (?:il )?|Nessun legame |% del peso| \(|\)", testo)
        perse += [(testo, p) for p in pezzi if len(p) > 3 and p.strip(" «»%:.").lower() not in codice]
    assert perse == []


@pytest.mark.req("REQ-NF-22")
def test_lingua_nell_indirizzo():
    assert separa("/en/esplora") == ("en", "/esplora") and separa("/de") == ("de", "/") and separa("/fr/") == ("fr", "/")
    assert separa("/esplora") == ("it", "/esplora") and separa("/it/esplora") == ("it", "/it/esplora")
    assert con_lingua("/", "en") == "/en/" and con_lingua("/esplora", "it") == "/esplora"
    assert tr("Il progetto", "de") == "Das Projekt" and tr("mai tradotto", "de") == "mai tradotto"
    assert tr("Testo di {0}", "it", "Falcone") == "Testo di Falcone" and tr("Testo di {0}", "fr", "Falcone") == "Texte de Falcone"
    assert tr("Testo di {0}", "fr", "Alessandro") == "Texte d’Alessandro"
