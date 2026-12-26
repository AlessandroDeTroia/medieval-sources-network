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
- fedeltà: «Rinaldo, vassallo mag. Gaufridi», «Giroldus miles Petri»; il solo titolo «miles» non dice
  di chi e non dà relazione. «X, fidelis noster» lega X all'emittente dell'atto, se l'intitolazione lo nomina
  («Fridericus, Dei gratia…»);
- gruppi: «Alaricus, rex Gothorum» e «rex Anglorum Henricus» → a capo del gruppo; «frater Iohannes
  de ordine Predicatorum» → appartiene al gruppo. Il nome del gruppo deve essere al genitivo;
- possesso e presenza nei luoghi: ``rfm.persone_luoghi``;
- chi fa che cosa a chi, nelle sole fonti narrative: ``rfm.azioni`` (REQ-ARR-22);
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
    """Menzione di un segmento: posizione, tipo (person, place, group, institution) ed entità."""
    start: int
    end: int
    kind: str
    entity: object


@dataclass
class Asserzione:
    regola: str                  # parentela, fedelta, emittente, gruppi, uffici, origine, possesso, presenza, destinatario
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


GRUPPI = ("group", "institution")
#: casi che una desinenza ammette, dalla più lunga alla più corta; una desinenza che non c'è li ammette tutti
CASI = (("orum", {"gen"}), ("arum", {"gen"}), ("ibus", {"dat", "abl"}), ("us", {"nom"}), ("um", {"acc"}), ("em", {"acc"}),
        ("am", {"acc"}), ("im", {"acc"}), ("ae", {"gen", "dat"}), ("is", {"nom", "gen"}), ("es", {"nom"}),
        ("i", {"gen", "dat", "abl"}), ("o", {"nom", "dat", "abl"}), ("e", {"gen", "dat", "abl"}), ("a", {"nom", "abl"}))
TUTTI = {"nom", "gen", "dat", "acc", "abl"}


def _casi(nome: str) -> set[str]:
    """I casi latini in cui può stare un nome, dalla desinenza della prima parola."""
    parole = _parole(nome)
    return next((c for d, c in CASI if parole and parole[0].endswith(d)), TUTTI)


def _al_genitivo(nome: str) -> bool:
    parole = _parole(nome)
    return bool(parole) and parole[0].endswith(("i", "is", "e", "ae", "orum", "arum", "ium"))


def _parentela(cfg: dict, a: M, b: M, tra: str, testo: str = "") -> Asserzione | None:
    if a.kind != "person" or b.kind != "person":
        return None
    parole = _parole(tra)
    riempitivi = set(cfg["riempitivi"])
    chiave = [w for w in parole if w not in riempitivi]
    if len(chiave) != 1:
        return None
    w = chiave[0]
    if "," in tra[tra.lower().rfind(w):]:                    # «comitis Gregorii filio, Petrus…»: due voci
        return None
    primo = _parole(testo[a.start:a.end])[:1]
    if w in cfg.get("nominativi", []) and primo and "nom" not in _casi(primo[0]) and not primo[0].endswith("um"):
        return None                                          # «nepos Karoli, filius Berte»: figlio di Berta è il nipote
    if w in cfg["parole"]:
        tipo = cfg["parole"][w]
        if tipo in cfg.get("genitivo_dopo", []) and "gen" not in _casi(testo[b.start:b.end]):
            return None                                      # «Chunradus, frater Bertholdus»: un frate, non un fratello
        if tipo in cfg.get("senza_virgola", []) and "," in tra:    # «X, heredes Y» in un elenco: due voci
            return None
        return Asserzione("parentela", tipo, a.entity, b.entity, cfg["certezza"])
    if w in cfg["inversi"]:                                  # «X pater Y»: Y figlio di X
        return Asserzione("parentela", cfg["inversi"][w], b.entity, a.entity, cfg["certezza"])
    return None


def _posposta(cfg: dict, a: M, b: M, tra: str, testo: str) -> Asserzione | None:
    """La parola di parentela dopo il secondo nome: «Conradus, imperatoris Friderici filius»."""
    if a.kind != "person" or b.kind != "person" or not _al_genitivo(testo[b.start:b.end]):
        return None
    if "," not in tra or any(w not in cfg["riempitivi"] for w in _parole(tra)):
        return None
    dopo = re.match(r"\s+(\w+)", testo[b.end:])
    parola = dopo.group(1).lower() if dopo else ""
    if parola not in cfg["posposte"]:
        return None
    return _fino_a(Asserzione("parentela", cfg["parole"][parola], a.entity, b.entity, cfg["certezza"]), testo, a.start,
                   b.end + dopo.end())


def _fino_a(x: Asserzione, testo: str, da: int, a: int) -> Asserzione:
    """La parola che regge la relazione sta fuori dai due nomi: la prova arriva fin lì."""
    x.prova, x.estremi = testo[da:a], (da, a)
    return x


def _fedelta(cfg: dict, a: M, b: M, tra: str, testo: str) -> Asserzione | None:
    """«X, vassallus domini Y», «X miles Y»: la parola concorda con X, Y è al genitivo e senza virgola in mezzo."""
    if a.kind != "person" or b.kind not in ("person", *GRUPPI):
        return None
    parole = _parole(tra)
    trovate = [i for i, w in enumerate(parole) if w in cfg["parole"]]
    if not trovate:
        return None
    i = trovate[-1]                                          # «miles et fidelis Petri»: vale l'ultima
    tipo, casi = cfg["parole"][parole[i]]
    if any(w not in cfg["prima"] and w not in cfg["parole"] for w in parole[:i]) \
            or any(w not in cfg["dopo"] for w in parole[i + 1:]):
        return None
    if re.search(r"[,;:()]", tra[tra.lower().rfind(parole[i]):]):       # «Petrus miles, Iohannes…»: un elenco
        return None
    if not _casi(testo[a.start:a.end]) & set(casi) or not _al_genitivo(testo[b.start:b.end]):
        return None
    return Asserzione("fedelta", tipo, a.entity, b.entity, cfg["certezza"], valore=parole[i])


def _genitivo_di_gruppo(cfg: dict, nome: str) -> bool:
    return _parole(nome)[-1:] != [] and _parole(nome)[-1].endswith(tuple(cfg["genitivo"]))


def _gruppo(cfg: dict, a: M, b: M, tra: str, testo: str) -> Asserzione | None:
    """Chi è a capo di un gruppo o ne fa parte."""
    if a.kind == "person" and b.kind in GRUPPI:
        persona, gruppo = testo[a.start:a.end], testo[b.start:b.end]
        if not _genitivo_di_gruppo(cfg, gruppo) or _parole(persona)[:1] and _parole(persona)[0] in cfg["capi"]:
            return None                                      # «Imperatorem magistrum domus…»: due persone, non una
        parole = _parole(tra)
        app = cfg["appartenenza"]
        resto = [w for w in parole if w not in app["prima"] and w not in app["dopo"]]
        if " ".join(resto) in app["formule"]:
            return Asserzione("gruppi", "membro-di", a.entity, b.entity, cfg["certezza"])
        resto = [w for w in parole if w not in cfg["prima"] and w not in cfg["dopo"]]
        if len(resto) == 1 and resto[0] in cfg["capi"] and "," not in tra[tra.lower().rfind(resto[0]):]:
            valore, casi = cfg["capi"][resto[0]]
            if _casi(persona) & set(casi):
                return Asserzione("gruppi", "a-capo-di", a.entity, b.entity, cfg["certezza"], valore=valore)
        if tra.strip() in ("", ",") and (m := re.match(r"\s+(\w+)", testo[b.end:])):    # «Philippi, Francorum regis»
            valore, casi = cfg["capi"].get(m.group(1).lower(), ("", ()))
            if _casi(persona) & set(casi):
                return _fino_a(Asserzione("gruppi", "a-capo-di", a.entity, b.entity, cfg["certezza"], valore=valore),
                               testo, a.start, b.end + m.end())
    elif a.kind in GRUPPI and b.kind == "person" and not tra.strip():                    # «rex Anglorum Henricus»
        prima = _parole(testo[:a.start])[-1:]
        if prima and _genitivo_di_gruppo(cfg, testo[a.start:a.end]):
            valore, casi = cfg["capi"].get(prima[0]) or cfg["capi"].get(prima[0].removesuffix("que"), ("", ()))
            if _casi(testo[b.start:b.end]) & set(casi):
                return _fino_a(Asserzione("gruppi", "a-capo-di", b.entity, a.entity, cfg["certezza"], valore=valore),
                               testo, testo.lower().rfind(prima[0], 0, a.start), b.end)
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
    if cfg.get("accordo_senza_virgola") and "," not in tra and ufficio not in cfg.get("senza_accordo", []) \
            and not _accordo(testo[a.start:a.end], ufficio, cfg):
        return None
    prima = _parole(testo[:a.start])[-1:]
    if "," in tra and prima and prima[0] in cfg.get("dopo_parentela", []):
        return None                                          # «Thomasio, filio Osmundi, justitiario»: il giustiziere è Tommaso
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
    if tipo == "signore-di" and any(w in cfg.get("signoria_senza", []) for w in resto):    # «Philippus comes in Angliam»
        return None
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
        for regola in (lambda: _parentela(cfg["parentela"], a, b, tra, testo),
                       lambda: _posposta(cfg["parentela"], a, b, tra, testo),
                       lambda: _fedelta(cfg["fedelta"], a, b, tra, testo),
                       lambda: _gruppo(cfg["gruppi"], a, b, tra, testo),
                       lambda: _ufficio(cfg["uffici"], a, b, tra, testo),
                       lambda: _origine(cfg["origine"], a, b, tra)):
            x = regola()
            if x:
                if not x.prova:
                    x.prova, x.estremi = testo[a.start:b.end], (a.start, b.end)
                out.append(x)
                break
    out += [Asserzione(regola, tipo, persona, luogo, certezza, valore=valore, prova=testo[da:a_], estremi=(da, a_),
                       passato=valore == persone_luoghi.carica()["gia_di"]["valore"])
            for regola, tipo, persona, luogo, certezza, valore, da, a_ in persone_luoghi.legami(testo, ms)]
    return out


def emittente(segmenti: list[tuple[str, list[M]]], cfg: dict) -> object | None:
    """Chi parla in un atto, se l'intitolazione lo nomina nei primi passi: «Fridericus, Dei gratia…», «Karolus etc.».

    Se più avanti un altro passo si apre con un'altra intitolazione (lettere riportate per intero, più atti in
    un'unità sola) «noster» può essere di chiunque, e non si dice nessuno."""
    c = cfg["fedelta"]["emittente"]
    formula, prima = re.compile(c["formula"], re.I), re.compile(c["prima_del_nome"], re.I)
    trovati: list[tuple[int, object]] = []
    for n, (testo, menzioni) in enumerate(segmenti):
        persone = sorted((m for m in menzioni if m.kind == "person"), key=lambda m: (m.start, -m.end))
        if persone and prima.fullmatch(testo[:persone[0].start]) \
                and "nom" in _casi(testo[persone[0].start:persone[0].end]) and formula.match(testo[persone[0].end:]):
            trovati.append((n, persone[0].entity))
    if not trovati or trovati[0][0] >= c["segmenti"] or len({e for _, e in trovati}) > 1:
        return None
    return trovati[0][1]


def fedeli_dell_emittente(testo: str, menzioni: list[M], chi: object, cfg: dict) -> list[Asserzione]:
    """«X, dilectus fidelis noster» e «dilectus fidelis noster X»: X fedele di chi emette l'atto."""
    f, c = cfg["fedelta"], cfg["fedelta"]["emittente"]
    riempitivi, etnici = set(c["riempitivi"]), tuple(c["etnici"])
    ms = sorted(menzioni, key=lambda m: (m.start, m.end))
    out: list[Asserzione] = []
    for x in re.finditer(r"\b(\w+)\s+(?=(\w+))", testo):
        parola, poss = x.group(1).lower(), x.group(2).lower()
        tipo, casi = f["parole"].get(parola, ("", ()))
        if tipo != "fedele-di" or not set(casi) & set(c["possessivi"].get(poss, ())):
            continue
        casi = set(casi) & set(c["possessivi"][poss])
        vicini = []
        if prima := [m for m in ms if m.end <= x.start() and m.kind != "place"][-1:]:
            tra = testo[prima[0].end:x.start()]              # «Petrum de Capua notarium et fidelem nostrum»: Capua non conta
            for p in reversed([p for p in ms if p.kind == "place" and prima[0].end <= p.start and p.end <= x.start()]):
                tra = tra[:p.start - prima[0].end] + tra[p.end - prima[0].end:]
            vicini.append((prima[0], tra))
        vicini += [(m, testo[x.end(2):m.start]) for m in [m for m in ms if m.start >= x.end(2)][:1]]
        for m, tra in vicini:
            if m.start > x.start() and "," in tra:           # «comes Tholosanus, fidelis noster, Ricardus…»: un elenco
                continue
            parole = _parole(tra)
            nome = _parole(testo[m.start:m.end])
            if len(nome) == 1 and nome[0].endswith(etnici):  # «A. scultetus Aquensis»: marcata solo la città
                continue
            if m.kind != "person" or m.entity == chi or len(parole) > c["massimo_parole"] or re.search(r"[;:()]", tra) \
                    or any(w not in riempitivi and not w.endswith(etnici) for w in parole) or not _casi(testo[m.start:m.end]) & casi:
                continue
            a, b = min(m.start, x.start()), max(m.end, x.end(2))
            out.append(Asserzione("emittente", tipo, m.entity, chi, c["certezza"], valore=f"{parola} {poss}",
                                  prova=testo[a:b], estremi=(a, b)))
            break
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
