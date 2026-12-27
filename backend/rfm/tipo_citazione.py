"""Persona, luogo o gruppo: che cosa indica un nome in **quella** citazione (REQ-ARR-36).

Una scheda ha un tipo solo, ma le sue citazioni possono indicare cose diverse. In un'edizione «Gallicorum» (dei Francesi)
e «Francie» (di Francia) sono marcati tutti e due come il luogo Francia, e «Franciam» come il gruppo dei Franchi. L'id di
Wikidata dice che cosa è la **scheda** (Q142 è uno Stato); la forma e le parole vicine dicono che cosa è la **citazione**.
Le due letture insieme dicono dove correggere.

Che cosa si legge nel testo latino:

- **popolo**: un etnico al plurale. Le desinenze -orum, -os, -enses, -ensium, -ensibus bastano; -i e -is possono essere
  altro («Brundisii», «Gallici regis») e valgono solo per un etnico già riconosciuto altrove;
- **popolo**, anche al singolare, accanto a un nome collettivo: «gens Gallica», «populus Messanensis»;
- **titolo**: «rex Francorum», «Romanorum imperator». Il popolo dà il nome al regno: non si decide da qui;
- **singolo** («Gallicus quidam») e **aggettivo** («Romana ecclesia», «equos Gallicos»): né un
  gruppo né un luogo, e il testo non dice quale scheda; si contano e basta;
- ogni altra forma non è un etnico, e può essere il nome di un luogo.

Da Wikidata (``wbgetentities``): che cosa è l'elemento (P31, P625, P1566) e come si chiamano gli abitanti (P1549), che dà
il nome alla scheda del gruppo quando manca.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from rfm.abbinamento import ortografia

VERSIONE = "0.1"
CONFIG = Path(__file__).parent / "config" / "tipo_citazione.json"
CERTEZZE = {"high": "alta", "medium": "media", "low": "bassa"}
ORDINE = ("low", "medium", "high")
MINIMO_BASE = 3                                  # lettere della radice di un etnico
PAROLE_VICINE = 12                               # dove si cerca un verbo al plurale, nella stessa frase
_PAROLA = re.compile(r"[^\W\d_]+", re.U)
_FRASE = re.compile(r"[.;:!?()\[\]]")
_VERBO = re.compile(r"(?:[aeiu]nt|ntur)$")
_ENS = re.compile(r"(.+ens)(es|ium|ibus)$")
_SECONDA = re.compile(r"(.+)(orum|os)$")
_INCERTA = re.compile(r"(.+)(i|is)$")
#: desinenze con cui una parola vicina può concordare con l'etnico
_CONCORDA = {"os": ("os", "es"), "orum": ("orum", "ium"), "is": ("is", "ibus"), "i": ("i", "es"), "es": ("es", "i", "os"),
             "ium": ("ium", "orum"), "um": ("um",), "ibus": ("ibus", "is")}


@lru_cache(maxsize=2)
def carica(path: str | Path = CONFIG) -> dict:
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    cfg["_terza"] = {ortografia(x)[:-2] for x in cfg["terza_declinazione"]}
    cfg["_etnici"] = {radice_del_plurale(x) for x in cfg["etnici"]} | cfg["_terza"]
    for k in ("titoli", "citta", "tra_titolo_e_popolo", "persone_al_singolare", "persone_al_plurale", "cose", "davanti_alle_persone"):
        cfg[f"_{k}"] = {ortografia(x) for x in cfg[k]}
    cfg["_collettivi"] = {ortografia(k): tuple(v) for k, v in cfg["collettivi"].items()}
    return cfg


def radice_del_plurale(nominativo: str) -> str:
    """La radice di un nominativo plurale: «Gallici» → galic, «Messanenses» → mesanens, «Francigene» → francigen."""
    w = ortografia(nominativo)
    return w[:-2] if w.endswith("es") else w[:-1]


def _plurale(w: str, cfg: dict) -> tuple[str, str, bool] | None:
    """(radice, desinenza, sicura) se la parola può essere un etnico al plurale."""
    if m := _ENS.match(w):
        return m[1], m[2], len(m[1]) - 3 >= MINIMO_BASE
    for d in ("ibus", "ium", "es", "um"):
        if w.endswith(d) and w[: -len(d)] in cfg["_terza"]:
            return w[: -len(d)], d, True
    if m := _SECONDA.match(w):
        return m[1], m[2], len(m[1]) >= MINIMO_BASE
    m = _INCERTA.match(w)                                    # «Senensis», «Arabis» sono singolari
    if m and not m[1].endswith("ens") and m[1] not in cfg["_terza"]:
        return m[1], m[2], False
    return None


def _altra(w: str, cfg: dict) -> tuple[str, str] | None:
    """(radice, genere) di una forma singolare o femminile, che da sola non è un gruppo."""
    for d in ("ensis", "ensem", "ensi", "ense"):
        if w.endswith(d):
            return w[: len(w) - len(d) + 3], "singolo"
    for d in ("is", "em", "i", "e"):
        if w.endswith(d) and w[: -len(d)] in cfg["_terza"]:
            return w[: -len(d)], "singolo"
    for d, genere in (("us", "singolo"), ("um", "singolo"), ("o", "singolo"), ("arum", "aggettivo"), ("am", "aggettivo"),
                      ("as", "aggettivo"), ("a", "aggettivo"), ("e", "aggettivo")):
        if w.endswith(d):
            return w[: -len(d)], genere
    return None


@dataclass
class Lettura:
    """Che cosa indica il nome: popolo, titolo, singolo, aggettivo, oppure «» se non è un etnico riconosciuto."""
    che: str = ""
    radice: str = ""
    certezza: str = "low"
    prove: list[str] = field(default_factory=list)


class Etnici:
    """Gli etnici noti: quelli della tavola e quelli che nelle marcature compaiono con una desinenza sicura."""

    def __init__(self, forme: Iterable[str] = (), cfg: dict | None = None):
        """``forme``: le forme marcate come luoghi e gruppi, da cui imparare gli etnici che la tavola non ha."""
        self.cfg = cfg = cfg or carica()
        self.radici = set(cfg["_etnici"])
        for forma in set(forme):
            w = ortografia(forma)
            if forma[:1].isupper() and " " not in w and (p := _plurale(w, cfg)) and p[2]:
                self.radici.add(p[0])

    def radice(self, forma: str) -> str:
        """La radice dell'etnico, se la forma lo è al plurale con una desinenza sicura o già riconosciuta; o «»."""
        p = _plurale(ortografia(forma), self.cfg)
        return p[0] if p and (p[2] or p[0] in self.radici) else ""

    def indica_un_popolo(self, forma: str, etichetta: str = "") -> bool:
        """La forma, anche al singolare, è un etnico e non il nome di un luogo: «Gallici», «Gallica»; non «Gallia»."""
        w = ortografia(forma)
        if _stesso_luogo(w, etichetta, self.cfg):
            return False
        r = _altra(w, self.cfg)
        return bool(self.radice(forma) or r and r[0] in self.radici)

    def leggi(self, testo: str, start: int, end: int, etichetta: str = "") -> Lettura:
        """La lettura del nome in ``testo[start:end]``; ``etichetta`` è il nome della scheda a cui è ricondotto ora."""
        cfg, forma = self.cfg, testo[start:end]
        w = ortografia(forma)
        if not w or " " in w or not forma[:1].isupper():
            return Lettura()
        if etichetta and _stesso_luogo(w, etichetta, cfg):
            return Lettura()
        prima, dopo = _vicine(testo, start, end)
        accanto = _accanto(testo, start, end)
        p = _plurale(w, cfg)
        if p is None or not (p[2] or p[0] in self.radici):
            a = _altra(w, cfg)
            if a is None or a[0] not in self.radici:
                return Lettura()
            if c := self._collettivo(w, accanto):
                return Lettura("popolo", a[0], "medium", [f"accanto a «{c}»"])
            return Lettura(a[1], a[0])
        radice, desinenza, sicura = p
        if desinenza in ("orum", "ium", "um") and (t := self._titolo(prima, dopo)):
            return Lettura("titolo", radice, "high", [f"accanto a «{t}»"])
        return self._popolo(w, radice, desinenza, sicura, prima, dopo, accanto)

    def _collettivo(self, w: str, accanto: list[str]) -> str:
        return next((x for x in accanto if w.endswith(self.cfg["_collettivi"].get(ortografia(x), ("?",)))), "")

    def _titolo(self, prima: list[str], dopo: list[str]) -> str:
        """Il titolo o la città di cui il popolo è il nome, anche in un elenco: «rex Francorum et Anglorum». Non in «captio
        principis et Gallicorum», dove la congiunzione unisce due persone, né in «nuntii Syculorum regis Aragonum»."""
        cfg = self.cfg
        for parole, titoli in ((prima[::-1], cfg["_titoli"] | cfg["_citta"]), (dopo, cfg["_titoli"])):
            congiunzione = popolo = False
            for i, x in enumerate(parole[:5]):
                w = ortografia(x)
                if w in titoli:
                    di_altri = parole is dopo and any(y[:1].isupper() and ortografia(y).endswith(("um", "ie")) for y in parole[i + 1:i + 2])
                    if (popolo or not congiunzione) and not di_altri:
                        return x
                    break
                if w in cfg["_tra_titolo_e_popolo"]:
                    congiunzione = True
                elif x[:1].isupper() and w.endswith(("orum", "ium")):
                    popolo = True
                else:
                    break
        return ""

    def _popolo(self, w, radice, desinenza, sicura, prima, dopo, accanto) -> Lettura:
        cfg = self.cfg
        forte, prove = sicura, ([f"desinenza del plurale «-{desinenza}»"] if sicura else ["etnico già riconosciuto in altre citazioni"])
        if c := self._collettivo(w, accanto):
            return Lettura("popolo", radice, "medium", [*prove, f"accanto a «{c}»"])
        for x in accanto:
            k = ortografia(x)
            if desinenza == "i" and k in cfg["_persone_al_singolare"]:
                return Lettura("singolo", radice)            # «relatione hominis Ebrei»
            if k.endswith(_CONCORDA[desinenza]) and k in cfg["_cose"]:
                return Lettura("aggettivo", radice, "medium", [f"aggettivo di «{x}»"])
            if k.endswith(_CONCORDA[desinenza]) and k in cfg["_persone_al_plurale"]:
                return Lettura("popolo", radice, "medium", [*prove, f"accanto a «{x}»"])
        davanti = prima[-1] if prima and prima[-1] in accanto else ""
        if desinenza == "i" and len(prima) > 1 and davanti[:1].isupper() and not self.radice(davanti):
            return Lettura("singolo", radice)                # «Stephanus Normanni»: un soprannome, al genitivo
        verbo = next((x for x in [*prima[::-1], *dopo] if _VERBO.search(ortografia(x))), "")
        if desinenza in ("i", "es") and verbo:
            forte, prove = True, [*prove, f"con un verbo al plurale, «{verbo}»"]
        if davanti and ortografia(davanti) in cfg["_davanti_alle_persone"]:
            forte, prove = True, [*prove, f"dopo «{davanti}»"]
        elif desinenza == "is":
            # «Gallicis carminibus»: una parola che concorda e non si conosce può essere il nome di cui è aggettivo. Non i
            # participi: «prevalentibus Theutonicis», «Gallicis dimissis»
            dubbia = next((x for x in accanto if x.islower() and len(x) > 3 and ortografia(x) not in cfg["_davanti_alle_persone"]
                           and ortografia(x).endswith(_CONCORDA["is"]) and not ortografia(x).endswith(("ntibus", "tis", "sis"))), "")
            if dubbia:
                return Lettura("popolo", radice, "low", [*prove, f"forse aggettivo di «{dubbia}»"])
        return Lettura("popolo", radice, "high" if forte else "medium", prove)


def _consonanti(w: str) -> str:
    return re.sub(r"[aeiou]", "", w)


def _stesso_luogo(w: str, etichetta: str, cfg: dict) -> bool:
    """La forma è il nome stesso della scheda e non un etnico: «Fundorum» per Fondi, «Messana» per Messina."""
    nome = ortografia(etichetta)
    p = _plurale(w, cfg)
    if p and p[2]:
        return p[0] not in cfg["_etnici"] and nome.endswith("i") and _consonanti(nome) == _consonanti(p[0])
    r = p or _altra(w, cfg)
    return bool(r) and r[0] not in cfg["_etnici"] and _consonanti(nome) == _consonanti(r[0])


def _accanto(testo: str, start: int, end: int) -> list[str]:
    """La parola prima e quella dopo, se in mezzo ci sono solo spazi."""
    prima, dopo = re.search(r"([^\W\d_]+)\s+$", testo[:start]), re.match(r"\s+([^\W\d_]+)", testo[end:])
    return [m[1] for m in (prima, dopo) if m]


def _vicine(testo: str, start: int, end: int) -> tuple[list[str], list[str]]:
    """Le parole prima e dopo il nome, nella stessa frase."""
    prima, dopo = _FRASE.split(testo[:start])[-1], _FRASE.split(testo[end:])[0]
    return _PAROLA.findall(prima)[-PAROLE_VICINE:], _PAROLA.findall(dopo)[:PAROLE_VICINE]


# ------------------------------------------------------------------ Wikidata
def _valori(elemento: dict, proprieta: str) -> list[tuple[object, dict]]:
    out = []
    for c in (elemento.get("claims") or {}).get(proprieta, []):
        v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if c.get("rank") != "deprecated" and v is not None:
            out.append((v, c.get("qualifiers") or {}))
    return out


def _qid(v) -> str:
    return v.get("id", "") if isinstance(v, dict) else ""


def leggi_elemento(elemento: dict, cfg: dict | None = None) -> dict:
    """Da un elemento di Wikidata: ``tipo`` (person, place, group o «» se non si sa) e ``abitanti``, i nomi italiani al
    plurale maschile (P1549), o al singolare se manca il plurale.

    Un popolo si guarda prima delle coordinate: anche i Longobardi ne hanno una (Q130900)."""
    w = (cfg or carica())["wikidata"]
    classi = {_qid(v) for v, _ in _valori(elemento, "P31")}
    if classi & set(w["persona"]):
        tipo = "person"
    elif classi & set(w["gruppo"]):
        tipo = "group"
    elif _valori(elemento, "P625") or _valori(elemento, "P1566") or classi & set(w["luogo_senza_coordinate"]):
        tipo = "place"
    else:
        tipo = ""
    plurali, singolari = [], []
    for v, q in _valori(elemento, "P1549"):
        if not isinstance(v, dict) or v.get("language") != "it" or not v.get("text"):
            continue
        detti = {_qid(((x.get("datavalue") or {}).get("value"))) for gruppo in q.values() for x in gruppo}
        if detti & set(w["femminile"]) and not detti & {"Q47088292", "Q47088290"}:
            continue
        (plurali if detti & set(w["plurale"]) else singolari).append(v["text"].strip())
    if not plurali:
        plurali = [p for s in singolari if (p := _al_plurale(s))]
    return {"tipo": tipo, "abitanti": list(dict.fromkeys(p[:1].upper() + p[1:] for p in plurali))}


def _al_plurale(singolare: str) -> str:
    """«catalano» → «catalani», «francese» → «francesi»; «» per le finali che hanno due plurali («greco», «belga»)."""
    return singolare[:-1] + "i" if singolare.endswith(("ano", "ino", "ese", "ardo", "olo", "eto")) else ""


def nome_del_gruppo(radice: str, latino: str, abitanti: list[str]) -> tuple[str, bool]:
    """Il nome per la scheda nuova di un popolo, e se viene da Wikidata.

    Più nomi per gli abitanti: quello che comincia come il latino (a Reggio Calabria «Reggini» e non «Calabresi», per
    «Reginos»); a parità, il primo. Senza Wikidata, il nominativo plurale latino."""
    if abitanti:
        return max(abitanti, key=lambda a: len(os.path.commonprefix([ortografia(a), radice]))), True
    return latino, False


def nominativo(forma: str, cfg: dict | None = None) -> str:
    """Il nominativo plurale nella grafia della fonte: «Messanensium» → «Messanenses», «Syculorum» → «Syculi»."""
    cfg = cfg or carica()
    w = forma.lower()
    for d in ("ensibus", "ensium", "enses"):
        if w.endswith(d):
            return forma[: len(forma) - len(d)] + "enses"
    if (p := _plurale(ortografia(forma), cfg)) and p[0] in cfg["_terza"]:
        return forma[: len(forma) - len(p[1])] + "es"
    for d in ("orum", "arum", "os", "is", "us", "um", "am", "as", "i", "o", "a", "e"):
        if w.endswith(d):
            return forma[: len(forma) - len(d)] + "i"
    return forma
