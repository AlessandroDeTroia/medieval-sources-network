"""Possesso e presenza nei luoghi dalle formule del testo, senza dipendere dal database (REQ-ARR-23).

Come le altre regole del modulo delle relazioni (``rfm.relazioni``), queste leggono le menzioni già marcate dalla fonte e
parlano solo se tra persona e luogo ci sono le sole parole della formula, elencate in
rfm/config/persone_luoghi.json. Una parola in più fa tacere la regola: un «non», un altro soggetto, un altro bene.

**Possesso** (``possesso-di``: la persona tiene, riceve o ha tenuto il luogo, o beni che vi stanno):

- concessione: «Oddoni de Tremblay mil. et fam. donatur castrum Atini»; chi riceve, mai chi concede;
- tenuta: «Leonardus Lamberti possidet quedam bona in Sicilia»;
- già di: «castrum Moliterni, quod tenuit Riccardus de Monte Nigro», «casalis Iulliani, quod fuit Nicolai Flammingi».

**Presenza** (``presenza-in``: secondo il passo la persona è nel luogo):

- data dell'atto: «Datum Neapoli per manus Bartholomei de Capua», «Datum per Goffridum de Cusentia apud Barolum». È chi dà
  l'atto, non il re in nome del quale è scritto;
- soggiorno, arrivo, assedio, battaglia, morte: «princeps apud Venusium morans», «Gualvano perveniente Messanam».

«Tenere» è un possesso secondo la fonte, non una proprietà in senso moderno: il feudo è una tenuta condizionata
(Fernández-Aceves 2017). Una menzione vicina non basta a dire presenza (Opitz et al. 2026).
Vedi docs/relazioni-dalle-fonti.md.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

CONFIG = Path(__file__).parent / "config" / "persone_luoghi.json"
POSSESSO, PRESENZA = "possesso-di", "presenza-in"
SEPARA = re.compile(r"[\s,.\"“”«»']+")
#: segni che chiudono la frase o aprono un'altra voce: la formula non li attraversa
CONFINE = re.compile(r"[;:()\[\]!?/—–]|\.\s+[A-ZÀ-Þ]")


@lru_cache(maxsize=4)
def carica(path: str | Path = CONFIG) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _parole(testo: str) -> list[str]:
    return [w for w in SEPARA.split(testo.lower()) if w]


def _salta(parole: list[str], i: int, ammesse) -> int:
    while i < len(parole) and parole[i] in ammesse:
        i += 1
    return i


def _bene(cfg: dict, parole: list[str]) -> bool:
    """Le parole tra il verbo e il luogo nominano il bene: un feudo che porta il nome del luogo («medietas castri»), oppure
    beni che vi stanno («nonnulla bona in civitate»)."""
    b = cfg["beni"]
    i = _salta(parole, 0, b["quote"])
    if i == len(parole) - 1 and parole[i] in b["feudi"]:
        return True
    i = _salta(parole, 0, b["aggettivi"])
    if i >= len(parole) or parole[i] not in b["sparsi"]:
        return False
    i = _salta(parole, i + 1, b["aggettivi"])
    resto = parole[i:]
    return bool(resto) and "in" in resto and all(w in b["dove"] for w in resto)


def _nominativo(cfg: dict, nome: str) -> bool:
    """La prima parola del nome può essere un nominativo: «Riccardus», «princeps», «Oddo»; non «Riccardi», «principis»."""
    w = (_parole(nome) or [""])[0]
    if w in cfg["soggiorno"]["nominativi_in_o"]:
        return True
    return w.endswith(("s", "r", "a", "x")) and not w.endswith("is")


def _dativo(nome: str) -> bool:
    """Chi riceve: «Oddoni», «Landulfo», «Isabelle»; non «Karolus»."""
    return (_parole(nome) or [""])[0].endswith(("o", "i", "e"))


def _di_un_altro(cfg: dict, prima: list[str]) -> bool:
    """«Guilielmo, nepoti Ade Morrerii, concessio castri…»: la concessione è al nipote, non ad Ada. «Roberto, dom. de
    Bellomonte, donatur terra…»: è a Roberto, e Bellomonte è il suo titolo."""
    if prima and prima[-1] == "de":
        return True
    j = len(prima)
    while j and prima[j - 1] in (*cfg["titoli_prima"], "quondam", "quond", "qd", "condam", "olim", "dicti", "predicti"):
        j -= 1
    return j > 0 and prima[j - 1] in cfg["parente_di"]


def _concessione(cfg: dict, nome: str, prima: list[str], tra: list[str]) -> bool:
    c = cfg["concessione"]
    if _di_un_altro(cfg, prima):
        return False
    i = _salta(tra, 0, cfg["titoli"])
    if i < len(tra) and tra[i] in c["prima"]:
        i += 1
    if i < len(tra) and tra[i] in c["esecutorie"]:
        i += 1
        if i >= len(tra) or tra[i] not in c["in_esecutoria"]:
            return False
    elif i >= len(tra) or tra[i] not in c["atti"]:
        return False
    return _dativo(nome) and _bene(cfg, tra[_salta(tra, i + 1, c["dopo"]):])


def _tenuta(cfg: dict, nome: str, tra: list[str]) -> bool:
    c = cfg["tenuta"]
    i = _salta(tra, _salta(tra, 0, cfg["titoli"]), c["prima"])
    return i < len(tra) and tra[i] in c["verbi"] and _nominativo(cfg, nome) and _bene(cfg, tra[i + 1:])


def _gia_di(cfg: dict, prima: list[str], tra: list[str], nome: str) -> bool:
    """«castrum L, quod tenuit P», «bona in L, que fuerunt P»: ``prima`` sono le parole prima del luogo."""
    c = cfg["gia_di"]
    if not tra or tra[0] not in c["relativi"]:
        return False
    i = _salta(tra, 1, c["tempo"])
    if i >= len(tra):
        return False
    if tra[i] in c["fu"]:                                    # «fuit» vuole il genitivo: «quod fuit Nicolai»
        caso = not _nominativo(cfg, nome) or _parole(nome)[0].endswith("a")
    elif tra[i] in cfg["tenuta"]["verbi"]:
        caso = _nominativo(cfg, nome)
    else:
        return False
    if not caso or _salta(tra, i + 1, c["tempo"]) != len(tra):
        return False
    b = cfg["beni"]
    if prima and prima[-1] in b["feudi"] and prima[-1] not in b["sparsi"]:
        return True
    vicine = prima[-c["distanza_beni"]:]
    return bool(prima) and prima[-1] in b["dove"] and "in" in vicine and any(w in c["beni_sparsi"] for w in vicine)


def _data_luogo_persona(cfg: dict, prima: list[str], tra: list[str]) -> bool:
    """«Datum Neapoli per manus Bartholomei de Capua»."""
    c = cfg["data"]
    j = len(prima)
    while j and prima[j - 1] in c["luogo_prima"]:
        j -= 1
    if not j or prima[j - 1] not in c["formule"] or not tra or tra[0] != "per":
        return False
    return _salta(tra, _salta(tra, 0, c["per"]), cfg["titoli_prima"]) == len(tra)


def _data_persona_luogo(cfg: dict, prima: list[str], tra: list[str]) -> bool:
    """«Datum per Goffridum de Cusentia apud Barolum»."""
    c = cfg["data"]
    if not tra or tra[0] not in ("apud", "aput", "in") or _salta(tra, 0, c["luogo_prima"]) != len(tra):
        return False
    j = len(prima)
    while j and prima[j - 1] in cfg["titoli_prima"]:
        j -= 1
    k = j
    while k and prima[k - 1] in c["per"]:
        k -= 1
    return k < j and prima[k] == "per" and k > 0 and prima[k - 1] in c["formule"]


def _verbo(c: dict, w: str) -> str | None:
    if w in c["da_soli_no"]:
        return None
    return next((k for k in ("stare", "arrivare", "morire", "assediare", "combattere") if w in c[k]), None)


def _locativo(luogo: str) -> bool:
    """Senza preposizione si sta in un luogo al locativo o all'ablativo: «erat Melfie», «Neapoli»; «erat Apulus» è un etnico."""
    return (_parole(luogo) or [""])[0].endswith(("e", "i", "is"))


def _soggiorno(cfg: dict, nome: str, luogo_citato: str, prima: list[str], tra: list[str], dopo: list[str]) -> str | None:
    """Il valore («soggiorno», «arrivo», «assedio», «battaglia», «morte») se il passo mette la persona nel luogo.

    Il verbo sta tra persona e luogo («Petrus pervenit Cusentiam») oppure subito dopo il luogo («princeps apud
    Venusium morans»). Il soggetto dev'essere la persona: al nominativo, o all'ablativo con un participio («Gualvano
    perveniente»); «gens principis ingressa erat» non dice dove fosse il principe."""
    c = cfg["soggiorno"]
    if prima and prima[-1] in c["non_soggetto_dopo"]:
        return None
    i = _salta(tra, _salta(tra, 0, c["apposizioni"]), c["avverbi"])   # «Karolus princeps»; non «Petrus, cum rex venisset»
    if i < len(tra) and (kind := _verbo(c, tra[i])):
        verbo, j = tra[i], i + 1
        while j < len(tra) and tra[j] in ("est", "adhuc", "tunc"):
            j += 1
    elif tra[i:i + 1] == ["moram"] and tra[i + 1:i + 2] and tra[i + 1] in c["da_soli_no"]:
        verbo, kind, j = tra[i + 1], "stare", i + 2
    elif i < len(tra) and tra[i] in c["preposizioni_stare"]:   # «apud L» e il verbo subito dopo
        k = _salta(dopo, 0, ("adhuc", "tunc"))
        if (f := _salta(dopo, k, c["festa"])) < len(dopo) and dopo[f].startswith("celebra"):   # «natalem Domini celebrat»
            k = f
        verbo = dopo[k] if k < len(dopo) else ""
        kind, j = _verbo(c, verbo), i
        if tra[i] == "in" and kind not in ("stare", "combattere"):                # «in L venit» si legge anche «venne in L e…»
            return None
        if verbo in ("erat", "esset") and k + 1 < len(dopo) and dopo[k + 1].endswith(("us", "um")):
            return None                                       # «apud L erat captus»: un altro verbo
    else:
        return None
    if kind is None:
        return None
    nominativo, ablativo = _nominativo(cfg, nome), _dativo(nome) and verbo in c["ablativi"]
    if not (ablativo or (nominativo and verbo not in c["ablativi"])):
        return None
    luogo = tra[j:]
    if kind == "assediare":
        return c["valori"][kind] if all(w in c["nomi_di_luogo"] for w in luogo) else None
    ammesse = c["preposizioni_arrivo"] if kind == "arrivare" else c["preposizioni_stare"]
    if _salta(luogo, _salta(luogo, 0, ammesse), c["nomi_di_luogo"]) != len(luogo):
        return None
    if kind in ("stare", "morire") and not luogo and i < j and not _locativo(luogo_citato):
        return None
    return c["valori"]["assediare" if "obsidione" in luogo else kind]


def legami(testo: str, menzioni: list, cfg: dict | None = None) -> list[tuple]:
    """Legami tra persone e luoghi consecutivi: ``(regola, tipo, persona, luogo, certezza, valore, inizio, fine)``."""
    cfg = cfg or carica()
    ms = sorted(menzioni, key=lambda m: (m.start, m.end))
    out: list[tuple] = []
    visti: set[tuple] = set()
    for n, (a, b) in enumerate(zip(ms, ms[1:])):
        if b.start < a.end or {a.kind, b.kind} != {"person", "place"}:
            continue
        crudo = testo[a.end:b.start]
        if CONFINE.search(crudo):
            continue
        tra = _parole(crudo)
        inizio = ms[n - 1].end if n else 0                     # le parole prima, fino alla menzione precedente
        davanti = re.split(r"[;()\[\]]", testo[min(inizio, a.start):a.start])[-1]
        prima = _parole(davanti)
        trovato = None
        if a.kind == "person":
            persona, luogo, nome = a, b, testo[a.start:a.end]
            fine = ms[n + 2].start if n + 2 < len(ms) else len(testo)
            dopo = _parole(re.split(r"[;:.()\[\]]", testo[b.end:max(fine, b.end)])[0])[:7]
            if _concessione(cfg, nome, prima, tra):
                trovato = ("possesso", POSSESSO, "concessione")
            elif _tenuta(cfg, nome, tra):
                trovato = ("possesso", POSSESSO, "tenuta")
            elif _data_persona_luogo(cfg, prima, tra):
                trovato = ("presenza", PRESENZA, "data")
            elif valore := _soggiorno(cfg, nome, testo[b.start:b.end], prima, tra, dopo):
                trovato = ("presenza", PRESENZA, valore)
        else:
            persona, luogo, nome = b, a, testo[b.start:b.end]
            if _gia_di(cfg, prima, tra, nome):
                trovato = ("possesso", POSSESSO, "gia_di")
            elif _data_luogo_persona(cfg, prima, tra):
                trovato = ("presenza", PRESENZA, "data")
        if not trovato:
            continue
        regola, tipo, quale = trovato
        voce = cfg[quale] if quale in ("concessione", "tenuta", "gia_di", "data") else cfg["soggiorno"]
        valore = voce.get("valore", quale)
        chiave = (tipo, persona.entity, luogo.entity, valore)
        if chiave not in visti:                                # la stessa cosa detta due volte nella frase conta una volta
            visti.add(chiave)
            out.append((regola, tipo, persona.entity, luogo.entity, voce["certezza"], valore, a.start, b.end))
    return out
