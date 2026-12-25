"""Periodo coperto e redazione di una fonte, inferiti dal connettore (REQ-ARR-30).

La datazione ereditata (``rfm.datazione``, REQ-ARR-26) usa il periodo coperto della fonte per i documenti e le
frasi senza data propria. Questo modulo lo ricava dal file stesso, in quest'ordine:

1. **intestazione TEI** dell'opera (``teiHeader``):
   - periodo coperto: le date dell'ambientazione (``profileDesc/settingDesc``), le date dichiarate come periodo
     (``date[@type='coverage' | 'temporal' | 'period' | 'periodo' | 'copertura']``), il periodo nella
     classificazione (``textClass//term[@type='period' | 'periodo' | 'coverage']``);
   - redazione: la data di creazione dell'opera (``profileDesc/creation``) o, in mancanza, quella del testimone
     manoscritto (``msDesc//origDate``, ``history//origDate``);
   - non si guardano mai pubblicazione, edizione moderna, revisioni e codifica (``publicationStmt``,
     ``editionStmt``, ``revisionDesc``, ``encodingDesc``): sono date di oggi, non della fonte (TEI P5, cap. 2);
2. **anni dichiarati dall'edizione** a stampa da cui viene il testo (per esempio «(1266-1270)» nel volume dei
   Registri), quando il connettore li legge;
3. **date dei documenti** (le unità documentarie con data): dal più antico al più recente;
4. **date marcate nel testo** (``date``, ``origDate`` con ``@when``, ``@notBefore``, ``@notAfter``, ``@from``,
   ``@to``): l'ultima risorsa, per le opere narrative senza documenti.

Le date si leggono dagli attributi normalizzati di TEI (``@when``, ``@notBefore``, ``@notAfter``, ``@from``,
``@to`` e le varianti ``-iso``); senza attributi, dagli anni scritti nel contenuto. Un anno solo vale dal 1°
gennaio al 31 dicembre, un mese dal primo all'ultimo giorno. Le date fuori dagli anni plausibili della politica
(``date_bounds``) si scartano e si elencano: sono quasi sempre anni di pubblicazione o refusi.

La redazione non si eredita mai nei documenti (vedi ``rfm.datazione``): serve a descrivere la fonte.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import calendar
import json
import re
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from rfm import attribuzione

NS = {"tei": "http://www.tei-c.org/ns/1.0"}
FUORI = ("[not(ancestor::tei:publicationStmt or ancestor::tei:editionStmt or ancestor::tei:revisionDesc"
         " or ancestor::tei:encodingDesc)]")
TIPI_PERIODO = "@type='coverage' or @type='temporal' or @type='period' or @type='periodo' or @type='copertura'"

#: (campo, espressione relativa a un teiHeader, descrizione per la nota)
REGOLE_INTESTAZIONE = [
    ("copertura", f".//tei:profileDesc//tei:settingDesc//*[self::tei:date or self::tei:time]{FUORI}",
     "data dell'ambientazione (settingDesc)"),
    ("copertura", f".//tei:date[{TIPI_PERIODO}]{FUORI}", "data dichiarata come periodo coperto"),
    ("copertura", f".//tei:textClass//tei:term[@type='period' or @type='periodo' or @type='coverage']{FUORI}",
     "periodo nella classificazione (textClass)"),
    ("redazione", f".//tei:profileDesc/tei:creation//*[self::tei:date or self::tei:origDate]{FUORI}",
     "data di creazione dell'opera (creation)"),
    ("redazione_testimone", f".//tei:sourceDesc//*[self::tei:msDesc or self::tei:history]//tei:origDate{FUORI}",
     "data del testimone manoscritto (origDate)"),
]
DATE_NEL_TESTO = ".//*[self::tei:date or self::tei:origDate][@when or @notBefore or @notAfter or @from or @to " \
                 "or @when-iso or @notBefore-iso or @notAfter-iso or @from-iso or @to-iso]"

_ISO = re.compile(r"^(\d{3,4})(?:-(\d{2}))?(?:-(\d{2}))?")
_ANNI = re.compile(r"(?<!\d)(\d{3,4})(?!\d)")


def limiti_della_politica(percorso: str | Path | None = None) -> tuple[int, int]:
    p = Path(percorso) if percorso else Path(__file__).parent / "config" / "policy.json"
    try:
        b = json.loads(p.read_text(encoding="utf-8")).get("date_bounds", {})
        return int(b.get("min_year", 500)), int(b.get("max_year", 1600))
    except (OSError, ValueError):
        return 500, 1600


def _iso(valore: str, fine: bool) -> date | None:
    """«1266» → 1° gennaio (o 31 dicembre se ``fine``); «1266-05» → primo (o ultimo) del mese; «1266-05-03»."""
    m = _ISO.match((valore or "").strip())
    if not m:
        return None
    y = int(m.group(1))
    try:
        if m.group(3):
            return date(y, int(m.group(2)), int(m.group(3)))
        if m.group(2):
            mese = int(m.group(2))
            return date(y, mese, calendar.monthrange(y, mese)[1] if fine else 1)
        return date(y, 12, 31) if fine else date(y, 1, 1)
    except ValueError:
        return None


def _attr(el, nome: str) -> str:
    return el.get(nome) or el.get(f"{nome}-iso") or ""


def intervallo_di(el) -> tuple[date, date] | None:
    """L'intervallo di un elemento data di TEI: attributi normalizzati, altrimenti anni scritti nel contenuto."""
    when = _attr(el, "when")
    inizio, fine = _attr(el, "from") or _attr(el, "notBefore") or when, _attr(el, "to") or _attr(el, "notAfter") or when
    da, a = _iso(inizio, fine=False), _iso(fine, fine=True)
    if da or a:
        da = da or _iso(fine, fine=False)               # un estremo solo vale per tutti e due
        a = a or _iso(inizio, fine=True)
        if da > a:                                       # estremi scritti al contrario
            da, a = _iso(fine, fine=False) or a, _iso(inizio, fine=True) or da
        return da, a
    anni = [int(x) for x in _ANNI.findall(" ".join(el.itertext()))]
    return (date(min(anni), 1, 1), date(max(anni), 12, 31)) if anni else None


def _plausibile(i: tuple[date, date], limiti: tuple[int, int]) -> bool:
    return limiti[0] <= i[0].year and i[1].year <= limiti[1]


def _periodo(intervalli: list[tuple[date, date]], origine: str, nota: str) -> dict | None:
    if not intervalli:
        return None
    return {"da": min(x for x, _ in intervalli).isoformat(), "a": max(y for _, y in intervalli).isoformat(),
            "origine": origine, "nota": nota, "elementi": len(intervalli)}


def dalle_intestazioni(intestazioni: Iterable, limiti: tuple[int, int], ns: dict = NS) -> tuple[dict, list[dict]]:
    """Periodo coperto e redazione dalle intestazioni TEI dell'opera; con le date scartate perché implausibili."""
    trovati: dict[str, list] = {}
    certezze: dict[str, set] = {}
    note: dict[str, list[str]] = {}
    scartate: list[dict] = []
    for h in intestazioni:
        for campo, espressione, descrizione in REGOLE_INTESTAZIONE:
            for el in h.xpath(espressione, namespaces=ns):
                i = intervallo_di(el)
                if not i:
                    continue
                if not _plausibile(i, limiti):
                    scartate.append({"campo": campo, "da": i[0].isoformat(), "a": i[1].isoformat(), "dove": descrizione})
                    continue
                trovati.setdefault(campo, []).append(i)
                certezze.setdefault(campo, set()).add(attribuzione.certezza(el.get("cert")))
                if descrizione not in note.setdefault(campo, []):
                    note[campo].append(descrizione)
    out = {}
    for campo in ("copertura", "redazione", "redazione_testimone"):
        p = _periodo(trovati.get(campo, []), "tei", "; ".join(note.get(campo, [])) + " nell'intestazione TEI")
        if p:
            if campo != "copertura":
                # con più date vale la più incerta; se nessuna porta @cert resta vuota: la certezza non si indovina
                p["certezza"] = next((c for c in ("low", "medium", "high") if c in certezze[campo]), "")
            out[campo] = p
    if "redazione" not in out and "redazione_testimone" in out:
        # la data del manoscritto dice solo che l'opera non è posteriore: come data di redazione è poco certa
        out["redazione"] = {**out["redazione_testimone"], "certezza": "low"}
    out.pop("redazione_testimone", None)
    return out, scartate


def dai_documenti(documenti: dict[str, dict] | Iterable[dict], limiti: tuple[int, int]) -> tuple[dict | None, int]:
    """Dal documento datato più antico al più recente; le date implausibili non contano (si contano a parte)."""
    voci = documenti.values() if isinstance(documenti, dict) else documenti
    intervalli, scartate = [], 0
    for d in voci:
        prima, dopo = d.get("not_before") or "", d.get("not_after") or ""
        nb, na = _iso(prima or dopo, False), _iso(dopo or prima, True)
        if not (nb and na):
            continue
        i = (nb, na) if nb <= na else (_iso(dopo, False) or na, _iso(prima, True) or nb)
        if _plausibile(i, limiti):
            intervalli.append(i)
        else:
            scartate += 1
    p = _periodo(intervalli, "documenti", f"dal documento datato più antico al più recente ({len(intervalli)} documenti datati)")
    return p, scartate


def dalle_date_nel_testo(testi: Iterable, limiti: tuple[int, int], ns: dict = NS) -> tuple[dict | None, int]:
    intervalli, scartate = [], 0
    for t in testi:
        for el in t.xpath(DATE_NEL_TESTO, namespaces=ns):
            i = intervallo_di(el)
            if not i:
                continue
            if _plausibile(i, limiti):
                intervalli.append(i)
            else:
                scartate += 1
    p = _periodo(intervalli, "testo", f"dalla data più antica alla più recente marcate nel testo ({len(intervalli)} date)")
    return p, scartate


def inferisci(intestazioni: Iterable = (), documenti: dict | None = None, testi: Iterable = (),
              anni_edizione: list[int] | tuple[int, int] | None = None, nota_edizione: str = "",
              limiti: tuple[int, int] | None = None, ns: dict = NS) -> dict:
    """Periodo coperto (TEI → anni dell'edizione → documenti → testo) e redazione (solo TEI), con ciò che si è scartato.

    Il risultato va in ``corpus.meta["datazione"]``: ``{"copertura": {da, a, origine, nota, elementi} | None,
    "redazione": … (con la sua certezza) | None, "scartate": [...], "documenti_scartati": n, "date_nel_testo_scartate": n}``.
    """
    limiti = limiti or limiti_della_politica()
    dal_tei, scartate = dalle_intestazioni(intestazioni, limiti, ns)
    esito = {"copertura": dal_tei.get("copertura"), "redazione": dal_tei.get("redazione"), "scartate": scartate,
             "documenti_scartati": 0, "date_nel_testo_scartate": 0}
    if not esito["copertura"] and anni_edizione and len(anni_edizione) == 2:
        i = (date(int(anni_edizione[0]), 1, 1), date(int(anni_edizione[1]), 12, 31))
        if _plausibile(i, limiti) and i[0] <= i[1]:
            esito["copertura"] = _periodo([i], "tei", nota_edizione or "anni dichiarati dall'edizione a stampa")
    if not esito["copertura"] and documenti:
        esito["copertura"], esito["documenti_scartati"] = dai_documenti(documenti, limiti)
    if not esito["copertura"]:
        esito["copertura"], esito["date_nel_testo_scartate"] = dalle_date_nel_testo(testi, limiti, ns)
    return esito
