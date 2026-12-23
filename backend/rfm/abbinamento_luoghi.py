"""Abbinamento di luoghi e gruppi tra schede: stesso luogo o stesso gruppo in due schede diverse.

Il controllo dei duplicati confrontava luoghi e gruppi solo sull'etichetta (Jaro-Winkler) e ne faceva
anomalie della revisione. Qui ogni coppia si confronta su più campi, ciascuno con un peso dichiarato, come
per le persone (modello di Fellegi e Sunter 1969; pesi in logaritmo del rapporto di verosimiglianza,
sommati e ricondotti a una probabilità):

- **nome**: l'etichetta e tutte le forme lette nelle fonti, ricondotte alla stessa grafia e senza la
  desinenza latina («Lucerie», «Luceria», «Lucera»; «Fogia», «Foggia»), parola per parola; «uguale» se due
  forme hanno le stesse parole, «simile» se ogni parola è vicina (Jaro-Winkler: Winkler 1990). Per i gruppi
  il confronto è parola per parola: «milites Lucerie» e «milites Fogie» non si somigliano per il solo
  «milites» comune;
- **identificativi esterni** (Wikidata, GeoNames, Pleiades…): lo stesso identificativo decide l'unione,
  identificativi diversi dello stesso archivio la escludono;
- **distanza**, per i luoghi con coordinate: vicini a favore, lontani escludono (omonimi: le due Troia);
- **compagni**: le schede citate negli stessi passi; per i gruppi anche i membri comuni (abbinamento
  relazionale: Bhattacharya e Getoor 2007);
- **stessa fonte**: due voci distinte dell'indice della stessa edizione sono di solito volute, e pesano contro.

Ogni campo resta nell'evidenza con il suo peso: decide sempre un amministratore.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field

from rfm import abbinamento
from rfm.similarity import jaro_winkler, normalize

MODULO = "rfm.abbinamento_luoghi"
VERSIONE = "0.1"

#: pesi dichiarati, in logaritmo naturale del rapporto di verosimiglianza; si possono cambiare nelle opzioni
PESI = {
    "base": -2.0,             # a priori: due schede a caso con nomi vicini sono più spesso cose diverse
    "nome_uguale": 3.0,
    "nome_simile": 1.5,
    "identificativo_comune": 8.0,
    "vicini_km": 2.5,         # entro DISTANZA_VICINA km
    "compagni_molti": 1.5,    # due o più schede citate accanto in comune
    "compagni_uno": 0.5,
    "membri_comuni": 2.0,     # gruppi: almeno un membro in comune
    "stessa_fonte": -2.0,
}
DISTANZA_VICINA = 5.0
DISTANZA_MASSIMA = 50.0
SOGLIA_SIMILE = 0.9
QUOTA_COMPAGNI = 0.3          # quota dei compagni in comune perché contino «molti»
#: parole che non distinguono un luogo o un gruppo da un altro, ricondotte a una forma sola
SANTI = {"sanctus", "sancti", "sancte", "sancto", "sanctum", "sanctae", "sancta", "santo", "santa", "san", "s",
         "sant", "santi"}
#: per i luoghi, parole che dicono che cosa è il luogo, non quale: «civitas Neapolis» è «Neapolis»
GENERICHE_LUOGO = ("civitas", "civitate", "civitatis", "città", "castrum", "castri",
                   "terra", "terre", "casale", "casalis", "villa", "ville", "locus", "loci", "territorium",
                   "territorio", "diocesis", "burgus", "borgo", "insula", "isola")
NOMI_CAMPI = {"nome": "nome", "identificativi": "identificativi esterni", "distanza": "distanza",
              "compagni": "schede citate accanto", "membri": "membri in comune", "fonte": "stessa fonte"}


def _generiche(cfg: dict) -> set[str]:
    if "_generiche_luogo" not in cfg:
        cfg["_generiche_luogo"] = {x for g in GENERICHE_LUOGO for x in parole(g, cfg)}
    return cfg["_generiche_luogo"]


def parole(nome: str, cfg: dict | None = None, tipo: str = "") -> tuple[str, ...]:
    """Le parole che contano di un nome di luogo o di gruppo, ricondotte: grafia, desinenza, «san».

    Per i luoghi (``tipo="place"``) cadono le parole generiche, se resta qualcosa."""
    cfg = cfg or abbinamento.carica()
    if tipo == "place":
        tutte = parole(nome, cfg)
        distintive = tuple(p for p in tutte if p not in _generiche(cfg))
        return distintive or tutte
    out = []
    for grezza, p in zip(normalize(nome).split(), abbinamento.ortografia(nome).split()):
        if any(c.isdigit() for c in grezza):      # numeri tali e quali: «2988» non è «298»
            out.append(grezza)
            continue
        if p in cfg["_particelle"] or len(p) < 2:
            continue
        if p in SANTI:
            out.append("san")
            continue
        r = abbinamento.radice(p, cfg)
        if r.endswith("i") and len(r) >= 5:        # «Luceri(a|e)» e «Lucer(a)»: la i del tema cade
            r = r[:-1]
        out.append(r)
    return tuple(out)


@dataclass
class Voce:
    """Una scheda di luogo o di gruppo, con ciò che serve a confrontarla."""
    id: object
    tipo: str                                   # «place» o «group»
    etichetta: str
    nomi: set[str] = field(default_factory=set)  # etichetta e forme lette nelle fonti
    fonti: set[str] = field(default_factory=set)
    esterni: dict[str, set[str]] = field(default_factory=dict)   # archivio → identificativi
    lat: float | None = None
    lon: float | None = None
    compagni: set = field(default_factory=set)
    membri: set = field(default_factory=set)
    chiavi: dict[tuple[str, ...], str] = field(default_factory=dict)    # parole ricondotte → una forma letta

    def prepara(self, cfg: dict) -> "Voce":
        self.chiavi = {}
        for n in sorted({self.etichetta, *self.nomi}, key=lambda x: (x != self.etichetta, x)):
            k = parole(n, cfg, self.tipo)
            if k:
                self.chiavi.setdefault(k, n)
        return self


@dataclass
class Giudizio:
    a: Voce
    b: Voce
    probabilita: float
    peso: float
    campi: list[dict]
    esito: str                                  # «probabile» o «possibile»


def distanza_km(a: Voce, b: Voce) -> float | None:
    """Distanza sul grande cerchio (formula dell'emisenoverso)."""
    if None in (a.lat, a.lon, b.lat, b.lon):
        return None
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dp, dl = p2 - p1, math.radians(b.lon - a.lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371 * math.asin(min(1.0, math.sqrt(h)))


def confronta_nomi(a: Voce, b: Voce) -> tuple[str | None, str, str]:
    """(«uguale», «simile» o None, forma di a, forma di b) sulla coppia di forme più vicina."""
    migliore: tuple[str | None, str, str] = (None, "", "")
    for ka in a.chiavi:
        for kb in b.chiavi:
            if ka == kb:
                return "uguale", a.chiavi[ka], b.chiavi[kb]
            if len(ka) != len(kb) or migliore[0]:
                continue
            # parola per parola, nell'ordine e poi in ordine alfabetico («San Severo», «Severo San»)
            for x, y in ((ka, kb), (tuple(sorted(ka)), tuple(sorted(kb)))):
                if all(p == q or (min(len(p), len(q)) >= 4 and jaro_winkler(p, q) >= SOGLIA_SIMILE) for p, q in zip(x, y)):
                    migliore = ("simile", a.chiavi[ka], b.chiavi[kb])
                    break
    return migliore


def _blocchi(voci: list[Voce]) -> dict[tuple[str, str], list[Voce]]:
    """Blocchi per tipo e prime tre lettere di ogni parola distintiva (Christen 2012, cap. 4)."""
    out: dict[tuple[str, str], list[Voce]] = defaultdict(list)
    for v in voci:
        chiavi = {p[:3] for k in v.chiavi for p in k if len(p) >= 3}
        for c in chiavi:
            out[(v.tipo, c)].append(v)
        for archivio, valori in v.esterni.items():
            for x in valori:
                out[(v.tipo, f"{archivio}:{x}")].append(v)
    return out


def candidate(voci: list[Voce], con: set | None = None) -> Iterator[tuple[Voce, Voce]]:
    """Coppie dello stesso tipo che condividono un blocco; con ``con`` almeno una delle due vi appartiene.

    Escono una alla volta: tenerle tutte costa memoria quanto il quadrato dei blocchi. Una coppia che condivide più
    blocchi esce solo nel primo, e per saperlo bastano i blocchi delle due voci."""
    # una parola comunissima non fa blocco
    blocchi = [membri for membri in _blocchi(voci).values() if len(membri) <= 2000]
    di: dict[object, set[int]] = defaultdict(set)
    for n, membri in enumerate(blocchi):
        for v in membri:
            di[v.id].add(n)
    for n, membri in enumerate(blocchi):
        for i, a in enumerate(membri):
            for b in membri[i + 1:]:
                if a.id == b.id or (con is not None and a.id not in con and b.id not in con):
                    continue
                if min(di[a.id] & di[b.id]) == n:
                    yield a, b


def giudica_coppia(a: Voce, b: Voce, pesi: dict | None = None, distanza_massima: float = DISTANZA_MASSIMA
                   ) -> Giudizio | None:
    """Il giudizio sulla coppia, o None se un campo la esclude o il nome non basta a farne una candidata."""
    w = {**PESI, **(pesi or {})}
    campi: list[dict] = []
    comuni = {f"{k}:{x}" for k in a.esterni.keys() & b.esterni.keys() for x in a.esterni[k] & b.esterni[k]}
    for k in a.esterni.keys() & b.esterni.keys():
        if a.esterni[k] and b.esterni[k] and not (a.esterni[k] & b.esterni[k]):
            return None                          # identificativi diversi dello stesso archivio: cose diverse
    livello, fa, fb = confronta_nomi(a, b)
    if livello is None and not comuni:
        return None
    if livello:
        campi.append({"campo": "nome", "livello": livello, "peso": w[f"nome_{livello}"], "a": fa, "b": fb})
    if comuni:
        campi.append({"campo": "identificativi", "livello": "comuni", "peso": w["identificativo_comune"],
                      "a": ", ".join(sorted(comuni)), "b": ""})
    if a.tipo == "place":
        km = distanza_km(a, b)
        if km is not None and km > distanza_massima and not comuni:
            return None                          # omonimi lontani
        if km is not None:
            peso = w["vicini_km"] if km <= DISTANZA_VICINA else 0.0
            campi.append({"campo": "distanza", "livello": "vicini" if peso else "non lontani", "peso": peso,
                          "a": f"{km:.1f} km", "b": ""})
    insieme = (a.compagni & b.compagni) - {a.id, b.id}
    if insieme:
        # contano in proporzione al più piccolo dei due insiemi: due città molto citate hanno sempre qualche
        # compagno in comune, due voci della stessa città quasi tutti
        quota = len(insieme) / max(1, min(len(a.compagni - {b.id}), len(b.compagni - {a.id})))
        livello_c = "molti" if len(insieme) >= 2 and quota >= QUOTA_COMPAGNI else "uno" if quota >= QUOTA_COMPAGNI / 2 else ""
        if livello_c:
            campi.append({"campo": "compagni", "livello": livello_c, "peso": w[f"compagni_{livello_c}"],
                          "a": f"{len(insieme)} in comune ({quota:.0%})", "b": ""})
    if a.tipo == "group" and a.membri & b.membri:
        campi.append({"campo": "membri", "livello": "comuni", "peso": w["membri_comuni"],
                      "a": f"{len(a.membri & b.membri)} in comune", "b": ""})
    if a.fonti and a.fonti == b.fonti and len(a.fonti) == 1:
        campi.append({"campo": "fonte", "livello": "stessa", "peso": w["stessa_fonte"], "a": next(iter(a.fonti)), "b": ""})
    for c in campi:
        c["nome"] = NOMI_CAMPI[c["campo"]]
    peso = w["base"] + sum(c["peso"] for c in campi)
    p = 1 / (1 + math.exp(-peso))
    # il solo nome non basta mai per «probabile»: serve un identificativo, la vicinanza, compagni o membri
    altro = any(c["campo"] in ("identificativi", "compagni", "membri") or (c["campo"] == "distanza" and c["peso"] > 0)
                for c in campi)
    return Giudizio(a, b, round(p, 3), round(peso, 2), campi, "probabile" if altro else "possibile")


def giudica(voci: list[Voce], soglia: float = .6, con: set | None = None, pesi: dict | None = None,
            distanza_massima: float = DISTANZA_MASSIMA, cfg: dict | None = None) -> list[Giudizio]:
    """Le coppie con probabilità almeno ``soglia``, dalla più probabile."""
    cfg = cfg or abbinamento.carica()
    for v in voci:
        if not v.chiavi:
            v.prepara(cfg)
    out = []
    for a, b in candidate(voci, con):
        g = giudica_coppia(a, b, pesi, distanza_massima)
        if g and g.probabilita >= soglia:
            out.append(g)
    out.sort(key=lambda g: (-g.probabilita, str(g.a.id), str(g.b.id)))
    return out


def descrivi(g: Giudizio) -> str:
    """Una riga leggibile, come per le persone: il peso di ogni campo."""
    parti = []
    for c in g.campi:
        valore = f" ({c['a']}{' / ' + c['b'] if c['b'] else ''})" if c["a"] else ""
        parti.append(f"{c['nome']} {c['livello']}{valore} {c['peso']:+.1f}")
    return f"{g.esito}, probabilità {g.probabilita:.2f}: " + "; ".join(parti)
