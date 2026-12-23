"""Quale di più schede omonime è quella citata qui: disambiguazione di una menzione dal contesto (REQ-ARR-11).

L'abbinamento (``rfm.abbinamento``, ``rfm.abbinamento_luoghi``) chiede se due **schede** sono la stessa persona o lo
stesso luogo. Qui la domanda è un'altra: la stessa forma («Karolus rex», «Troia») porta a più schede diverse, e per
**ogni menzione** si sceglie quale. È il passo di disambiguazione del collegamento di entità (Shen, Wang e Han 2015):
prima le schede candidate, dalla forma; poi un punteggio per ciascuna, dal contesto; infine la possibilità che non
sia nessuna di quelle note.

Le prove, ciascuna con un peso dichiarato (logaritmo naturale del rapporto di verosimiglianza, valori editoriali):

- **data**: il documento cade nella vita della persona (nascita e morte da Wikidata) o, se non si conosce, vicino agli
  anni in cui la scheda è già attestata; fuori dalla vita pesa molto contro, salvo «quondam» e simili;
- **stesso documento**: la scheda vi è citata anche con una forma che è solo sua (un nome tende ad avere un solo
  referente per testo: Gale, Church e Yarowsky 1992);
- **schede citate accanto**: contano solo quelle che accompagnano una candidata e nessuna delle altre (abbinamento
  relazionale: Bhattacharya e Getoor 2007);
- **titolo o ufficio** scritto accanto al nome;
- **che cosa è il luogo**: la parola scritta prima del nome («ducatus Apulie», «insulam Sicilie», «rex Ierusalem et
  Sicilie») contro il nome della scheda («Ducato di Puglia», «Regno di Sicilia»);
- **distanza**, per i luoghi: quanto è vicino il più vicino degli altri luoghi citati nel passo o nel documento. Vale
  solo se tutte le candidate hanno coordinate e nessuna è un territorio: il punto di un regno non dice dov'è;
- **frequenza**: quanto spesso la forma indica già quella scheda nelle fonti (con un limite, perché la scheda più
  citata non vinca da sola);
- **marcatura attuale**: ciò che la fonte dice pesa a favore, di più se viene dall'edizione che da un'inferenza.

Le prove di una candidata non vengono mai dal documento che si sta giudicando, tranne «stesso documento» che lo dice
nel nome: altrimenti la marcatura attuale confermerebbe se stessa. Un nome di battesimo da solo non ha chiave e non si
disambigua mai (REQ-ARR-28).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass, field

from rfm import abbinamento, abbinamento_luoghi
from rfm.abbinamento_luoghi import Voce, distanza_km
from rfm.non_marcate import MASSIMO_PAROLE, MINIMO_LETTERE

MODULO = "rfm.disambiguazione"
VERSIONE = "0.1"

PESI = {
    "nessuna": -0.5,                 # nessuna delle schede note
    "frequenza_minima": -1.5,        # limite inferiore del peso della frequenza
    "in_vita": 1.5,
    "fuori_dalla_vita": -4.0,
    "anni_vicini": 1.0,
    "anni_lontani": -3.0,
    "stesso_documento": 2.0,
    "accanto_molti": 1.8,
    "accanto_uno": 0.7,
    "titolo": 1.5,
    "vicino": 2.0,
    "non_lontano": 0.5,
    "lontano": -2.5,
    "qualifica_uguale": 2.5,
    "qualifica_diversa": -2.0,
    "marcata_edizione": 1.5,
    "marcata_inferenza": 0.5,
}
ANNI_VICINI, ANNI_LONTANI = 15, 70        # distanza dagli anni in cui la scheda è attestata
KM_VICINO, KM_NON_LONTANO, KM_LONTANO = 30.0, 100.0, 400.0
SOGLIA_ALTA, SOGLIA_MEDIA = 0.9, 0.75
MASSIMO_CANDIDATE = 12
#: titoli di cortesia: non distinguono un omonimo dall'altro
CORTESIA = {"signore", "maestro"}
#: che cosa è un luogo, dalle parole che lo dicono in latino e in italiano; i titoli valgono per il loro territorio
QUALIFICHE = {
    "regno": ("regnum", "regni", "regno", "rex", "regis", "regem", "regi", "rege", "regina"),
    "ducato": ("ducatus", "ducatu", "ducatum", "ducatui", "ducato", "dux", "ducis", "ducem", "duca"),
    "principato": ("principatus", "principatu", "principatum", "principato", "princeps", "principis", "principe"),
    "contea": ("comitatus", "comitatu", "comitatum", "contea", "comes", "comitis", "comitem", "conte"),
    "isola": ("insula", "insule", "insulam", "insulae", "isola"),
    "castello": ("castrum", "castri", "castro", "castello", "castel"),
    "città": ("civitas", "civitatis", "civitate", "civitatem", "città"),
}
TERRITORI = {"regno", "ducato", "principato", "contea"}
#: parole che interrompono la ricerca della qualifica: da qui in poi riguarda un'altra cosa
FERMA_QUALIFICA = {"in", "per", "ad", "apud", "de", "di", "a", "ab", "da", "iustitiarius", "iustitiario", "iusticiarius",
                   "iusticiario", "iusticiarium", "iusticiarii"}
CERTEZZE = {"high": "alta", "medium": "media", "low": "bassa"}
NOMI_CAMPI = {"frequenza": "frequenza della forma", "marcatura": "marcatura attuale", "data": "data",
              "documento": "stesso documento", "accanto": "schede citate accanto", "titolo": "titolo o ufficio",
              "qualifica": "che cosa è il luogo", "distanza": "distanza dagli altri luoghi"}
#: campi che possono dire che una scheda NON è quella citata
CONTRARI = ("data", "qualifica", "distanza")
#: campi che non vengono dal contesto della menzione: da soli non bastano a proporre
NON_CONTESTO = {"frequenza", "marcatura"}
_PAROLA = re.compile(r"\w+(?:['’]\w+)?", re.U)

Chiave = tuple


def chiave(tipo: str, forma: str, cfg: dict | None = None) -> Chiave | None:
    """La chiave con cui due forme sono «lo stesso nome», o None se la forma non può essere disambiguata.

    Persone: nome di battesimo e aggiunte; senza aggiunte, nome e titoli («Karolus rex»). Un nome nudo, anche con un
    titolo di cortesia («dominus Robertus»), non ha chiave. Luoghi e gruppi: tutte le parole, anche quelle che
    dicono che cosa è il luogo, perché distinguono («Terra Idronti» è la provincia, «Idrontum» la città)."""
    cfg = cfg or abbinamento.carica()
    if tipo == "person":
        n = abbinamento.analizza(forma, cfg)
        if not n.nome or n.generico:
            return None
        if n.aggiunte:
            return ("person", n.nome, tuple(sorted(set(n.aggiunte))))
        titoli = n.titoli - CORTESIA
        return ("person", n.nome, tuple(f"t:{t}" for t in sorted(titoli))) if titoli else None
    parole = abbinamento_luoghi.parole(forma, cfg)
    return (tipo, *parole) if sum(map(len, parole)) >= MINIMO_LETTERE else None


@dataclass
class Candidata:
    """Una scheda e ciò che se ne sa dalle fonti; i documenti servono a escludere quello che si giudica."""
    id: object
    tipo: str
    etichetta: str
    vita: tuple[int | None, int | None] = (None, None)                     # anno di nascita, anno di morte
    anni: dict[object, tuple[int, int]] = field(default_factory=dict)      # documento → anni in cui è datato
    accanto: dict[object, set] = field(default_factory=dict)               # scheda citata accanto → documenti
    solo_sua: set = field(default_factory=set)                             # documenti con una forma solo sua
    titoli: set[str] = field(default_factory=set)
    lat: float | None = None
    lon: float | None = None
    frequenza: dict[object, dict[object, int]] = field(default_factory=dict)  # chiave → documento → menzioni


@dataclass
class Contesto:
    """La menzione da giudicare."""
    documento: object
    chiave: Chiave
    anni: tuple[int, int] | None = None
    postumo: bool = False                       # «quondam», «olim»: si parla di un defunto
    accanto: set = field(default_factory=set)
    titoli: set[str] = field(default_factory=set)
    luoghi: list[tuple[float, float]] = field(default_factory=list)
    qualifica: str = ""                         # «ducato», «isola»… scritta prima del nome
    attuale: object = None                      # la scheda a cui è ricondotta ora, se è marcata
    dall_edizione: bool = False


@dataclass
class Voto:
    scheda: Candidata
    probabilita: float
    campi: list[dict]

    @property
    def contro(self) -> bool:
        """Una prova del contesto (data, qualifica o distanza) dice che non è questa."""
        return any(c["peso"] < 0 and c["campo"] in CONTRARI for c in self.campi)

    @property
    def a_favore(self) -> list[dict]:
        return [c for c in self.campi if c["peso"] > 0 and c["campo"] not in NON_CONTESTO]


@dataclass
class Esito:
    voti: list[Voto]                            # dalla più probabile
    nessuna: float                              # probabilità che non sia nessuna delle candidate

    @property
    def migliore(self) -> Voto:
        return self.voti[0]

    @property
    def certezza(self) -> str:
        """Alta: molto probabile e con almeno due prove diverse dal contesto. Senza prove del contesto è bassa."""
        v = self.migliore
        if v.probabilita >= SOGLIA_ALTA and len(v.a_favore) >= 2:
            return "high"
        return "medium" if v.probabilita >= SOGLIA_MEDIA and v.a_favore else "low"


def _data(c: Candidata, x: Contesto) -> tuple[str, str] | None:
    """(peso, spiegazione) della data, o None se non si può dire nulla."""
    if c.tipo != "person" or x.anni is None:
        return None
    da, a = x.anni
    nascita, morte = c.vita
    if morte is not None and da > morte + 1:
        return None if x.postumo else ("fuori_dalla_vita", f"{da}, dopo la morte ({morte})")
    if nascita is not None and a < nascita:
        return "fuori_dalla_vita", f"{a}, prima della nascita ({nascita})"
    if nascita is not None and morte is not None:
        return "in_vita", f"{da}, in vita ({nascita}–{morte})"
    altri = [v for d, v in c.anni.items() if d != x.documento]
    if not altri:
        return None
    primo, ultimo = min(v[0] for v in altri), max(v[1] for v in altri)
    scarto = max(primo - a, da - ultimo, 0)
    if scarto <= ANNI_VICINI:
        return "anni_vicini", f"{da}, attestata altrove {primo}–{ultimo}"
    if scarto > ANNI_LONTANI and not x.postumo:
        return "anni_lontani", f"{da}, attestata altrove solo {primo}–{ultimo}"
    return None


def _distanza(c: Candidata, x: Contesto) -> tuple[str, str] | None:
    if c.tipo != "place" or c.lat is None or c.lon is None or not x.luoghi:
        return None
    qui = Voce(c.id, "place", c.etichetta, lat=c.lat, lon=c.lon)
    km = min(distanza_km(qui, Voce(None, "place", "", lat=la, lon=lo)) for la, lo in x.luoghi)
    livello = "vicino" if km <= KM_VICINO else "non_lontano" if km <= KM_NON_LONTANO else "lontano" if km > KM_LONTANO else None
    return (livello, f"{km:.0f} km dal più vicino degli altri luoghi citati") if livello else None


_QUALIFICA_DI = {abbinamento.ortografia(p): q for q, ps in QUALIFICHE.items() for p in ps}
_FERMA = {abbinamento.ortografia(p) for p in FERMA_QUALIFICA}


def qualifica_prima(testo: str, start: int) -> str:
    """Che cosa è il luogo secondo le quattro parole prima del nome: vale la più vicina, nella stessa frase."""
    for p in reversed(_PAROLA.findall(re.split(r"[.;:]", testo[:start])[-1])[-4:]):
        k = abbinamento.ortografia(p)
        if k in _QUALIFICA_DI:
            return _QUALIFICA_DI[k]
        if k in _FERMA:
            break
    return ""


def qualifica_scheda(etichetta: str) -> str:
    """Che cosa è il luogo secondo il nome della scheda: «Ducato di Puglia» è un ducato, «Apulia» non lo dice."""
    parole = _PAROLA.findall(etichetta)
    return _QUALIFICA_DI.get(abbinamento.ortografia(parole[0]), "") if parole else ""


def giudica(x: Contesto, candidate: list[Candidata], pesi: dict | None = None) -> Esito:
    """La probabilità di ogni candidata, e di nessuna, per la menzione ``x``."""
    w = {**PESI, **(pesi or {})}
    conti = {c.id: sum(n for d, n in c.frequenza.get(x.chiave, {}).items() if d != x.documento) for c in candidate}
    totale = sum(conti.values()) + len(candidate)
    # chi accompagna ogni candidata, fuori da questo documento; conta solo chi ne accompagna una sola
    vicini = {c.id: {y for y in x.accanto if c.accanto.get(y, set()) - {x.documento}} for c in candidate}
    quante: dict[object, int] = defaultdict(int)
    for insieme in vicini.values():
        for y in insieme:
            quante[y] += 1
    distanza_vale = all(c.lat is not None and c.lon is not None and qualifica_scheda(c.etichetta) not in TERRITORI
                        for c in candidate)
    voti = []
    for c in candidate:
        campi: list[dict] = []

        def segna(campo: str, peso: float, valore: str) -> None:
            campi.append({"campo": campo, "nome": NOMI_CAMPI[campo], "peso": round(peso, 2), "valore": valore})

        segna("frequenza", max(math.log((conti[c.id] + 1) / totale), w["frequenza_minima"]),
              f"{conti[c.id]} {'altra menzione' if conti[c.id] == 1 else 'altre menzioni'} con questo nome")
        if c.id == x.attuale:
            segna("marcatura", w["marcata_edizione" if x.dall_edizione else "marcata_inferenza"],
                  "dall'edizione" if x.dall_edizione else "da un'inferenza")
        if d := _data(c, x):
            segna("data", w[d[0]], d[1])
        if x.documento in c.solo_sua:
            segna("documento", w["stesso_documento"], "citata qui anche con un nome solo suo")
        n = sum(1 for y in vicini[c.id] if quante[y] == 1)
        if n:
            segna("accanto", w["accanto_molti" if n >= 2 else "accanto_uno"], f"{n} solo con questa scheda")
        if comuni := x.titoli & c.titoli:
            segna("titolo", w["titolo"], ", ".join(sorted(comuni)))
        propria = qualifica_scheda(c.etichetta) if c.tipo == "place" else ""
        if x.qualifica and propria:
            segna("qualifica", w["qualifica_uguale" if x.qualifica == propria else "qualifica_diversa"],
                  f"il testo dice «{x.qualifica}»" + ("" if x.qualifica == propria else f", la scheda «{propria}»"))
        if distanza_vale and (d := _distanza(c, x)):
            segna("distanza", w[d[0]], d[1])
        voti.append((c, campi, math.exp(sum(k["peso"] for k in campi))))
    nessuna = math.exp(w["nessuna"])
    somma = nessuna + sum(v for _, _, v in voti)
    out = [Voto(c, round(v / somma, 3), campi) for c, campi, v in voti]
    out.sort(key=lambda v: (-v.probabilita, str(v.scheda.id)))
    return Esito(out, round(nessuna / somma, 3))


def titoli_accanto(testo: str, start: int, end: int, persone: list[tuple[int, int]] = (), cfg: dict | None = None) -> set[str]:
    """I titoli scritti accanto al nome: due parole prima, tre dopo, senza passare una congiunzione, un punto o
    un'altra menzione. «Riccardus, comes Robertus»: il conte è Roberto, perché il titolo precede un altro nome."""
    cfg = cfg or abbinamento.carica()
    ferma = set(cfg["congiunzioni"])
    out = set()
    inizio = max([b for a, b in persone if b <= start], default=0)
    fine = min([a for a, b in persone if a >= end], default=len(testo))
    prima = re.split(r"[.;:,]", testo[inizio:start])[-1]
    for p in reversed(_PAROLA.findall(prima)[-2:]):
        k = abbinamento.ortografia(p)
        if k in ferma:
            break
        if k in cfg["_titoli"]:
            out.add(cfg["_titoli"][k])
    dopo = re.split(r"[.;:]", testo[end:fine])[0]
    parole = _PAROLA.findall(dopo)
    altro_nome = fine < len(testo) and len(dopo) == fine - end
    for i, p in enumerate(parole[:3]):
        k = abbinamento.ortografia(p)
        if k in ferma or (altro_nome and i == len(parole) - 1):
            break
        if k in cfg["_titoli"]:
            out.add(cfg["_titoli"][k])
    return out - CORTESIA


def _attaccata(testo: str, parole: list[tuple[int, int, str]], i: int, n: int) -> bool:
    """La parola prima o dopo comincia con la maiuscola, senza punteggiatura in mezzo."""
    vicine = [(i - 1, i)] if i else []
    if i + n < len(parole):
        vicine.append((i + n - 1, i + n))
    return any(parole[y if y >= i + n else x][2][:1].isupper() and not testo[parole[x][1]:parole[y][0]].strip()
               for x, y in vicine)


class Indice:
    """Le forme note e le schede a cui ciascuna può portare."""

    def __init__(self, voci, cfg: dict | None = None):
        """``voci``: (scheda, tipo, forme) per ogni scheda principale del portale."""
        self.cfg = cfg = cfg or abbinamento.carica()
        comuni = ({abbinamento.ortografia(p) for p in cfg.get("non_persone", [])}
                  | {abbinamento.ortografia(p) for p in cfg.get("particelle", [])})
        self.schede: dict[Chiave, set] = defaultdict(set)
        self.forme: dict[tuple[str, ...], set[Chiave]] = defaultdict(set)
        self._chiavi: dict[tuple[str, str], Chiave | None] = {}
        for scheda, tipo, forme in voci:
            for forma in {f.strip() for f in forme if f and f.strip()}:
                k = self.chiave(tipo, forma)
                if k is None:
                    continue
                self.schede[k].add(scheda)
                parole = tuple(abbinamento.ortografia(p) for p in _PAROLA.findall(forma))
                if (forma[0].isupper() and len(parole) <= MASSIMO_PAROLE and len("".join(parole)) >= MINIMO_LETTERE
                        and not ((len(parole) == 1 or tipo == "person") and parole[0] in comuni)):
                    self.forme[parole].add(k)
        self.lunghezza = max((len(p) for p in self.forme), default=0)

    def chiave(self, tipo: str, forma: str) -> Chiave | None:
        """Le forme si ripetono molto tra le menzioni: la chiave di ognuna si calcola una volta."""
        if (tipo, forma) not in self._chiavi:
            self._chiavi[(tipo, forma)] = chiave(tipo, forma, self.cfg)
        return self._chiavi[(tipo, forma)]

    def ambigue(self) -> dict[Chiave, set]:
        return {k: s for k, s in self.schede.items() if len(s) > 1}

    def trova(self, testo: str, occupati: list[tuple[int, int]] = ()) -> list[tuple[int, int, Chiave]]:
        """Le forme ambigue non marcate nel testo. Vince la forma nota più lunga: se è di una scheda sola la trova il
        modulo «non-marcati», e qui si passa oltre. Una forma che può essere persona o luogo non si sceglie, e nemmeno
        una attaccata a un'altra parola maiuscola, che è un pezzo di un nome più lungo («Petrus Capuanus», «Principatus
        Capue»)."""
        parole = [(m.start(), m.end(), m.group(0)) for m in _PAROLA.finditer(testo)]
        chiavi = [abbinamento.ortografia(p) for _, _, p in parole]
        out, i = [], 0
        while i < len(parole):
            passo = 1
            if parole[i][2][:1].isupper():
                for n in range(min(self.lunghezza, len(parole) - i), 0, -1):
                    note = self.forme.get(tuple(chiavi[i:i + n]))
                    if not note:
                        continue
                    a, b, passo = parole[i][0], parole[i + n - 1][1], n
                    k = next(iter(note))
                    if len(note) == 1 and len(self.schede[k]) > 1 and not any(a < y and x < b for x, y in occupati) \
                            and not _attaccata(testo, parole, i, n):
                        out.append((a, b, k))
                    break
            i += passo
        return out


def descrivi(e: Esito) -> str:
    """Una riga leggibile sulla scelta: certezza, probabilità e prove della migliore."""
    v = e.migliore
    prove = "; ".join(f"{c['nome']}: {c['valore']} ({c['peso']:+.1f})" for c in v.campi if c["campo"] != "frequenza")
    return f"certezza {CERTEZZE[e.certezza]}, probabilità {v.probabilita:.2f}" + (f": {prove}" if prove else "")
