"""Partecipazioni agli atti e titoli delle persone: raccolta, correzione e lettura nelle schede (REQ-MOD-03).

Sono i fattoidi che non legano due schede: chi partecipa a un atto, con il suo ruolo, e che cosa una persona è detta
(«miles», «magister», «iudex») senza che il passo dica dove o di chi. Li produce il modulo delle relazioni
(``apps.factoids.relazioni``, regole in ``rfm.titoli``) come inferenze, e si decidono nella casella delle proposte come
le relazioni: convalida, rifiuto motivato, correzione del ruolo o del titolo con una voce del vocabolario. Di ciò che si
corregge resta la lettura di prima (``valore_proposto``), così il modulo non la ripropone. Non entrano nelle reti.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict

from django.db.models import Q

from apps.factoids.date_dei_fatti import vale
from apps.factoids.models import Factoid, Mention, ReviewStatus
from apps.sources.versioni import id_in_uso
from rfm import titoli as regole
from rfm.ruoli import CERCHIE, TESTIMONE

#: i due tipi della casella: genere del fattoide e campo che porta la lettura da correggere
GENERI = {"partecipazione": (Factoid.Kind.PARTICIPATION, "role"), "titolo": (Factoid.Kind.ATTRIBUTE, "value")}
MASSIMO_NELLA_SCHEDA = 50
#: le partecipazioni a un evento che non è un atto: le scrive uno studioso, con altri ruoli (REQ-MOD-04, ``eventi``)
DI_UN_EVENTO = Q(event__isnull=False, event__document__isnull=True)


def campo(tipo: str) -> str:
    return GENERI[tipo][1]


def fattoidi(tipo: str):
    """Le partecipazioni o i titoli dei passi delle versioni in uso, con ciò che serve a mostrarli."""
    qs = Factoid.objects.filter(kind=GENERI[tipo][0], segment__document__version_id__in=id_in_uso()).select_related(
        "subject", "event__place", "segment__document__version__source", "decisa_da")
    return qs.exclude(DI_UN_EVENTO) if tipo == "partecipazione" else qs


def vocabolario(tipo: str) -> dict[str, str]:
    """Le letture possibili e come si chiamano, nell'ordine in cui si mostrano."""
    if tipo == "partecipazione":
        return {r["codice"]: r["etichetta"] for r in regole.ruoli()}
    return {t["valore"]: t["valore"] for t in regole.valori()}


def etichetta(f: Factoid) -> str:
    if f.kind == Factoid.Kind.PARTICIPATION:
        return vocabolario("partecipazione").get(f.role, f.role)
    return f.value


def significato(f: Factoid) -> str:
    """Che cosa vuol dire un ruolo, detto a chi decide; per un titolo niente."""
    if f.kind != Factoid.Kind.PARTICIPATION:
        return ""
    detto = next((r["significato"] for r in regole.ruoli() if r["codice"] == f.role), "")
    cerchia = CERCHIE.get(f.value) if f.role == TESTIMONE else None
    return f"{detto}; il testo lo dice {cerchia}" if cerchia else detto


def tratti(voci: list[Factoid]) -> dict[int, list[tuple[int, int, str]]]:
    """Per ogni fattoide, dove sono nel passo la persona e, per un titolo, le parole che lo dicono."""
    if not voci:
        return {}
    per_segmento = defaultdict(list)
    for s, e, padre, kind, a, b in Mention.objects.filter(segment_id__in={f.segment_id for f in voci}).values_list(
            "segment_id", "entity_id", "entity__merged_into_id", "entity__kind", "start", "end"):
        per_segmento[s].append((a, b, kind, {e, padre} - {None}))
    out = {}
    for f in voci:
        menzioni = per_segmento[f.segment_id]
        sue = [(a, b) for a, b, _, schede in menzioni if f.subject_id in schede]
        out[f.pk] = [(a, b, "soggetto") for a, b in sue]
        if f.kind != Factoid.Kind.ATTRIBUTE:
            continue
        letti = regole.titoli_segmento(f.segment.text, [
            regole.Menzione(a, b, kind, f.subject_id if f.subject_id in schede else min(schede)) for a, b, kind, schede in menzioni])
        for t in letti:
            if t.soggetto == f.subject_id and t.valore == (f.valore_proposto or f.value):
                if any(a <= t.estremi[0] and t.estremi[1] <= b for a, b in sue):     # «{princeps}»: è la menzione stessa
                    continue
                out[f.pk].append((*t.estremi, "titolo"))
    return out


# ------------------------------------------------------------------ nella scheda
def titoli_della_scheda(ids: list[int], versioni: list[int]) -> list[dict]:
    """I titoli di una persona, ciascuno una volta, con quanti documenti lo dicono, gli anni e un passo da leggere.

    Mancano quelli rifiutati o rinviati. L'esempio è il primo convalidato, se c'è."""
    per: dict[str, dict] = {}
    documenti = defaultdict(set)
    qs = Factoid.objects.filter(kind=Factoid.Kind.ATTRIBUTE, subject_id__in=ids, segment__document__version_id__in=versioni)
    for f in qs.nelle_reti().order_by("pk").values(
            "value", "status", "provenance", "date_origine", "not_before", "not_after", "segment__document_id",
            "segment__document__date_not_before", "segment__document__date_not_after",
            "segment__document__version_id", "segment__document__version__source__title"):
        t = per.setdefault(f["value"], {
            "valore": f["value"], "etichetta": f["value"], "documenti": 0, "da": None, "a": None,
            "convalidato": False, "provenienza": f["provenance"]})
        documenti[f["value"]].add(f["segment__document_id"])
        deciso = f["status"] in (ReviewStatus.VALIDATED, ReviewStatus.CORRECTED)
        if "documento" not in t or (deciso and not t["convalidato"]):
            t.update(documento=f["segment__document_id"], versione=f["segment__document__version_id"],
                     fonte=f["segment__document__version__source__title"], provenienza=f["provenance"])
        t["convalidato"] = t["convalidato"] or deciso
        da, a = vale(f["date_origine"], f["not_before"], f["not_after"], f["segment__document__date_not_before"],
                     f["segment__document__date_not_after"])
        if da:
            t["da"] = min(t["da"] or 9999, da.year)
        if a:
            t["a"] = max(t["a"] or 0, a.year)
    for v, t in per.items():
        t["documenti"] = len(documenti[v])
    return sorted(per.values(), key=lambda t: (-t["documenti"], t["valore"]))


def atti_della_scheda(ids: list[int], versioni: list[int]) -> tuple[list[dict], int]:
    """Gli atti a cui una persona partecipa, con il ruolo; i primi, e quanti sono in tutto. Senza rifiutati e rinviati."""
    qs = Factoid.objects.filter(kind=Factoid.Kind.PARTICIPATION, subject_id__in=ids,
                                segment__document__version_id__in=versioni).nelle_reti().exclude(DI_UN_EVENTO)
    righe = [{"id": f.pk, "ruolo": f.role, "etichetta": etichetta(f), "atto": str(f.segment.document), "documento": f.segment.document_id,
              "versione": f.segment.document.version_id, "fonte": f.segment.document.version.source.title,
              "da": f.not_before.year if f.not_before else None, "a": f.not_after.year if f.not_after else None,
              "provenienza": f.provenance, "stato": f.status}
             for f in qs.select_related("segment__document__version__source").order_by("not_before", "pk")[:MASSIMO_NELLA_SCHEDA]]
    return righe, len(righe) if len(righe) < MASSIMO_NELLA_SCHEDA else qs.count()
