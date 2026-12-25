"""Relazioni dalle formule del testo, senza dipendere dal database.

Le regole leggono un segmento con le menzioni già marcate dalla fonte (persone e luoghi) e
propongono asserzioni tipizzate. Lavorano a precisione prima che a copertura: un'asserzione nasce
solo se tra due menzioni ci sono soltanto le parole della formula (e, per gli uffici, titoli e
qualificativi ammessi). Ogni asserzione dichiara regola, certezza e il passo da cui viene; resta
un'inferenza finché uno studioso non la convalida.

Regole (rfm/config/relazioni.json):

- parentela: «Guerrerius de Montefusculo, filius Thomasii» → Guerrerius figlio di Thomasius;
  «X pater Y» rovescia la direzione;
- uffici e signorie: «Gentilis de Grandinato, Iustitiarius Calabrie» → ufficio in Calabria;
  «Thomas comes Acerre» → signore di Acerra; «dominus» solo con «castri», «casalis», «terre»;
- origine: «Ligorio Caraczulo, de Neapoli» (con la virgola) → detto «de» Napoli; senza virgola
  «de» può indicare provenienza o movimento e la regola tace;
- possesso e presenza nei luoghi: ``rfm.persone_luoghi``;
- destinatario dell'atto: la prima persona dopo «Scriptum est» o «Mandatur», con in mezzo al più titoli
  («mag.», «nob. viro»); «Scriptum est eidem. Cum…» non dà destinatario.

Senza virgola tra persona e ufficio si chiede l'accordo di caso («Robino castellano»): «Conradini
vicarium» è il vicario di Corradino, non Corradino vicario. «Heredes» dopo una virgola apre di solito
un'altra voce di un elenco e non dà parentela.

Fondamenti: modello a fattoidi (Bradley, Short 2005; Pasin, Bradley 2015); una menzione non
basta a dire presenza (Opitz et al. 2026); nel latino medievale le parole di relazione (filius,
uxor) e le parole spia (dominus, apud) sono tra le cause d'errore dei riconoscitori automatici
(Chastang, Torres Aguilar, Tannier 2021), e l'estrazione automatica a livello di relazione richiede
convalida esperta (Moraes Costa, Kröger, Popp 2026). Vedi docs/relazioni-dalle-fonti.md.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from rfm import persone_luoghi, tipi_relazione

CONFIG = Path(__file__).parent / "config" / "relazioni.json"


@dataclass(frozen=True)
class M:
    """Menzione di un segmento: posizione, tipo (person, place) ed entità."""
    start: int
    end: int
    kind: str
    entity: object


@dataclass
class Asserzione:
    regola: str                  # parentela, uffici, origine, possesso, presenza, destinatario
    tipo: str                    # codice del tipo di relazione, o «destinatario»
    soggetto: object
    oggetto: object | None
    certezza: str
    valore: str = ""             # per uffici e signorie: giustiziere, conte...
    prova: str = ""              # il testo che regge l'asserzione
    estremi: tuple[int, int] = field(default=(0, 0))
    passato: bool = False        # vale prima della data del documento («castrum X, quod tenuit Y»)


def carica(path: str | Path = CONFIG) -> dict:
    """Le regole e il vocabolario, con la gerarchia dei tipi (REQ-MOD-05)."""
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    return {**cfg, "tipi": tipi_relazione.applica(cfg["tipi"])}


def _parole(testo: str) -> list[str]:
    return [w for w in re.split(r"[\s,;:()]+", testo.lower()) if w]


def _parentela(cfg: dict, a: M, b: M, tra: str) -> Asserzione | None:
    if a.kind != "person" or b.kind != "person":
        return None
    parole = _parole(tra)
    riempitivi = set(cfg["riempitivi"])
    chiave = [w for w in parole if w not in riempitivi]
    if len(chiave) != 1:
        return None
    w = chiave[0]
    if w in cfg["parole"]:
        tipo = cfg["parole"][w]
        if tipo in cfg.get("senza_virgola", []) and "," in tra:    # «X, heredes Y» in un elenco: due voci
            return None
        return Asserzione("parentela", tipo, a.entity, b.entity, cfg["certezza"])
    if w in cfg["inversi"]:                                  # «X pater Y»: Y figlio di X
        return Asserzione("parentela", cfg["inversi"][w], b.entity, a.entity, cfg["certezza"])
    return None


def _accordo(soggetto: str, ufficio: str, cfg: dict) -> bool:
    """Senza virgola, persona e ufficio stanno nello stesso caso: «Robino castellano», non «Conradini vicarium»."""
    prima = _parole(soggetto)[:1]
    if not prima:
        return False
    if ufficio in cfg.get("nominativi_in_s", []):
        return prima[0].endswith("s")
    return prima[0][-1:] == ufficio[-1:]


def _ufficio(cfg: dict, a: M, b: M, tra: str, testo: str = "") -> Asserzione | None:
    if a.kind != "person" or b.kind != "place":
        return None
    parole = _parole(tra)
    if not parole or len(parole) > cfg["massimo_parole"]:
        return None
    titoli, dopo = set(cfg["titoli"]), set(cfg["dopo"])
    i = 0
    while i < len(parole) and parole[i] in titoli:
        i += 1
    if i >= len(parole):
        return None
    ufficio = parole[i]
    radici = set(cfg.get("radici", []))
    trovato = next(((k, v) for k, v in cfg["uffici"].items()
                    if ufficio == k or (k in radici and ufficio.startswith(k))), None)
    if trovato is None:
        return None
    if cfg.get("accordo_senza_virgola") and "," not in tra and not _accordo(testo[a.start:a.end], ufficio, cfg):
        return None
    resto = parole[i + 1:]
    if any(w not in dopo for w in resto):
        return None
    if "de" in resto:                                        # «de» solo dopo castri, casalis, terre
        j = resto.index("de")
        if j == 0 or resto[j - 1] not in cfg["de_solo_dopo"]:
            return None
    richiesti = cfg["signoria_richiede"].get(trovato[0])
    if richiesti and not any(w in richiesti for w in resto):
        return None
    tipo, valore = trovato[1]
    return Asserzione("uffici", tipo, a.entity, b.entity, cfg["certezza"], valore=valore)


def _origine(cfg: dict, a: M, b: M, tra: str) -> Asserzione | None:
    if a.kind != "person" or b.kind != "place":
        return None
    if re.sub(r"\s+", " ", tra).lower() != cfg["forma"]:
        return None
    return Asserzione("origine", "origine-da", a.entity, b.entity, cfg["certezza"])


def asserzioni_segmento(testo: str, menzioni: list[M], cfg: dict) -> list[Asserzione]:
    """Asserzioni tra menzioni consecutive dello stesso segmento."""
    ms = sorted(menzioni, key=lambda m: (m.start, m.end))
    out: list[Asserzione] = []
    for a, b in zip(ms, ms[1:]):
        if b.start < a.end or a.entity == b.entity:
            continue
        tra = testo[a.end:b.start]
        for regola in (lambda: _parentela(cfg["parentela"], a, b, tra),
                       lambda: _ufficio(cfg["uffici"], a, b, tra, testo),
                       lambda: _origine(cfg["origine"], a, b, tra)):
            x = regola()
            if x:
                x.prova = testo[a.start:b.end]
                x.estremi = (a.start, b.end)
                out.append(x)
                break
    out += [Asserzione(regola, tipo, persona, luogo, certezza, valore=valore, prova=testo[da:a_], estremi=(da, a_),
                       passato=valore == persone_luoghi.carica()["gia_di"]["valore"])
            for regola, tipo, persona, luogo, certezza, valore, da, a_ in persone_luoghi.legami(testo, ms)]
    return out


def destinatario(testo: str, menzioni: list[M], cfg: dict) -> Asserzione | None:
    """Prima persona marcata subito dopo una formula d'indirizzo («Scriptum est», «Mandatur»)."""
    c = cfg["destinatario"]
    basso = testo.lower()
    for formula in c["formule"]:
        k = basso.find(formula)
        if k < 0:
            continue
        fine = k + len(formula)
        dopo = sorted((m for m in menzioni if m.start >= fine), key=lambda m: m.start)
        if dopo and dopo[0].kind == "person" and dopo[0].start - fine <= c["distanza_massima"]:
            p = dopo[0]
            if any(w not in c["titoli"] for w in _parole(testo[fine:p.start])):   # solo titoli tra formula e nome
                continue
            return Asserzione("destinatario", "destinatario", p.entity, None, c["certezza"],
                              prova=testo[k:p.end], estremi=(k, p.end))
    return None
