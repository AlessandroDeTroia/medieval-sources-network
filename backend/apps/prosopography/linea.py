"""Linea del tempo di una persona: ciò che dicono gli archivi esterni accanto alle menzioni datate (REQ-UI-11).

Tre provenienze che non si mescolano mai:

- le menzioni marcate nella fonte (dal testo, dal curatore o da uno studioso);
- le menzioni dedotte da un modulo del portale (inferenza);
- date, cariche ed eventi di un archivio esterno (Wikidata, Norman Sicily Project), che non sono affermazioni di una
  fonte: ogni voce dice il suo archivio.

Contano le sole date proprie dei documenti, come nel profilo della scheda: una data ereditata dalla fonte metterebbe la
persona in anni che nessun atto le dà (docs/date-ereditate.md). Un atto datato a più anni pesa per la sua parte in
ciascuno.

Le incoerenze si segnalano e non si correggono. Le regole sulle menzioni fuori dalla vita sono quelle dei controlli
dell'intera base (REQ-VAL-G7): un anno di margine dopo la morte, e chi è detto «quondam» o «bone memorie» è un defunto
nominato come tale. Se gli archivi non concordano vale il primo nell'ordine scelto (REQ-ARR-35).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from django.db.models import F
from django.db.models.functions import Greatest, Least, Substr

from apps.factoids.models import Mention, Provenance, ReviewStatus
from apps.networks.cache import memorizza
from apps.prosopography.gerarchia import ordine, scelte
from apps.prosopography.models import DatoEsterno, Entity
from apps.prosopography.schede import id_versioni_in_uso
from apps.sources.models import Document
from rfm.coerenza import Date, vita_impossibile
from rfm.gerarchia import discordi, prevalenti
from rfm.vita import dopo_la_morte, insieme, prima_della_nascita

Tipo, Stato = DatoEsterno.Tipo, DatoEsterno.Stato
DATE = (Tipo.NASCITA, Tipo.FLORUIT, Tipo.MORTE)
FATTI = (Tipo.CARICA, Tipo.EVENTO)
#: dello stesso fatto letto da due proprietà o da due schede unite resta quello con lo stato più avanzato
PRECEDENZA = {Stato.ACCETTATO: 0, Stato.PROPOSTA: 1, Stato.INFORMATIVO: 2}
#: quanti documenti si nominano per ogni incoerenza; il numero dice sempre quanti sono in tutto
ESEMPI = 5


def _dati(ids: list[int], stati: Iterable[str] | None) -> list[DatoEsterno]:
    qs = DatoEsterno.objects.filter(entita_id__in=ids, tipo__in=[*DATE, *FATTI]).exclude(stato=Stato.RIFIUTATO)
    if stati is not None:
        qs = qs.filter(stato__in=stati)
    unici: dict[tuple, DatoEsterno] = {}
    for d in sorted(qs, key=lambda d: (PRECEDENZA[d.stato], -d.riferimenti, d.pk)):
        unici.setdefault((d.archivio, d.tipo, d.oggetto_qid or d.etichetta, d.anno_da, d.anno_a), d)
    return sorted(unici.values(), key=lambda d: (_primo(d) is None, _primo(d) or 0, d.pk))


def _primo(d: DatoEsterno) -> int | None:
    return d.anno_da if d.anno_da is not None else d.anno_a


def _menzioni(ids: list[int], versioni: list[int]) -> list[tuple]:
    """``(documento, primo anno, ultimo anno, inferita, di un defunto, quante)``; gli anni sono None senza data propria."""
    from apps.quality.portal import POSTUMO, VICINI
    righe = (Mention.objects.filter(entity_id__in=ids, segment__document__version_id__in=versioni)
             .exclude(status=ReviewStatus.REJECTED)
             .annotate(prima=Substr("segment__text", Greatest(F("start") - VICINI + 1, 1), Least(F("start"), VICINI)))
             .values_list("segment__document_id", "segment__document__date_not_before",
                          "segment__document__date_not_after", "provenance", "prima"))
    conti: Counter = Counter()
    for doc, da, a, provenienza, prima in righe.iterator(chunk_size=5000):
        conti[(doc, da and da.year, da and (a or da).year, provenienza == Provenance.INFERENCE,
               bool(POSTUMO.search(prima or "")))] += 1
    return [(*k, n) for k, n in sorted(conti.items(), key=lambda x: (x[0][1] or 0, x[0][0]))]


def _estremi(righe: list[tuple] | None) -> dict | None:
    """L'intervallo delle date che valgono per un tipo, con l'archivio che le dà."""
    if not righe:
        return None
    da, a = insieme([(r[2], r[3]) for r in righe])
    return {"da": da, "a": a, "archivio": righe[0][0]}


def linea_del_tempo(entity: Entity, stati: Iterable[str] | None = None) -> dict:
    """``stati``: quali dati esterni mostrare (tutti tranne i rifiutati, se manca)."""
    ids = [entity.pk, *Entity.objects.filter(merged_into=entity).values_list("pk", flat=True)]
    versioni = id_versioni_in_uso()
    dati = _dati(ids, stati)
    righe = [(d.archivio, d.tipo, d.anno_da, d.anno_a) for d in dati if d.tipo in DATE]
    valgono = prevalenti(righe, ordine())
    vita = {t: _estremi(valgono.get(t)) for t in (Tipo.NASCITA, Tipo.MORTE)}
    nascita = vita[Tipo.NASCITA]["da"] if vita[Tipo.NASCITA] else None
    morte = vita[Tipo.MORTE]["a"] if vita[Tipo.MORTE] else None
    incoerenze = _date_in_contrasto(righe, vita)
    if nascita is not None and morte is not None and nascita > morte:
        nascita = morte = None                       # date che si contraddicono non dicono chi è fuori posto

    usata = scelte(dati)
    fatti, fuori_posto = [], []
    for d in dati:
        fuori = ""
        if d.tipo in FATTI:
            fine = d.anno_a if d.anno_a is not None else d.anno_da
            fuori = ("dopo" if dopo_la_morte(d.anno_da, morte) else "prima" if prima_della_nascita(fine, nascita) else "")
        if fuori:
            t = Tipo.MORTE if fuori == "dopo" else Tipo.NASCITA
            fuori_posto.append({"codice": f"fatto_{fuori}", "fatto": d.pk, "archivio": vita[t]["archivio"],
                                "anno": morte if fuori == "dopo" else nascita})
        fatti.append({"id": d.pk, "tipo": d.tipo, "etichetta": d.etichetta or d.oggetto_qid, "da": d.anno_da, "a": d.anno_a,
                      "tempo": d.tempo, "archivio": d.archivio, "elemento": d.elemento, "riferimenti": d.riferimenti,
                      "stato": d.stato, "prevale": usata.get(d.pk), "fuori": fuori})

    menzioni = memorizza("schede-linea", {"ids": ids, "versioni": versioni}, lambda: _menzioni(ids, versioni))[0]
    serie, senza_data, defunto = {}, 0, 0
    casi: dict[str, Counter] = {"dopo": Counter(), "prima": Counter()}
    for doc, da, a, inferita, di_un_defunto, n in menzioni:
        if da is None:
            senza_data += n
            continue
        tardi, presto = dopo_la_morte(da, morte), prima_della_nascita(a, nascita)
        if tardi and di_un_defunto:
            defunto += n
        elif tardi or presto:
            casi["dopo" if tardi else "prima"][doc] += n
        for anno in range(da, a + 1):
            x = serie.setdefault(anno, {"marcate": 0.0, "inferite": 0.0, "fuori": 0.0})
            peso = n / (a - da + 1)
            x["inferite" if inferita else "marcate"] += peso
            if (tardi and not di_un_defunto) or presto:
                x["fuori"] += peso
    for fuori, documenti in casi.items():
        if documenti:
            t = Tipo.MORTE if fuori == "dopo" else Tipo.NASCITA
            incoerenze.append({"codice": f"menzioni_{fuori}", "archivio": vita[t]["archivio"],
                               "anno": morte if fuori == "dopo" else nascita, "menzioni": sum(documenti.values()),
                               "documenti": len(documenti), "esempi": _esempi(list(documenti)[:ESEMPI])})
    return {"scheda": entity.pk, "vita": vita, "fatti": fatti, "incoerenze": incoerenze + fuori_posto,
            "menzioni": {"serie": [{"anno": k, **{c: round(v, 2) for c, v in x.items()}} for k, x in sorted(serie.items())],
                         "senza_data": senza_data, "di_un_defunto": defunto}}


def _date_in_contrasto(righe: list[tuple], vita: dict) -> list[dict]:
    """Nascita e morte che non stanno insieme, e archivi che non hanno nemmeno un anno in comune."""
    n, m = vita[Tipo.NASCITA], vita[Tipo.MORTE]
    out = []
    if n and m and vita_impossibile(Date((n["da"], n["a"]), (m["da"], m["a"]))):
        out.append({"codice": "date_impossibili", "nascita": n, "morte": m})
    diversi = discordi(righe)
    for t in DATE:
        if t in diversi:
            per_archivio: dict[str, list[tuple]] = {}
            for r in righe:
                if r[1] == t and (r[2] is not None or r[3] is not None):
                    per_archivio.setdefault(r[0], []).append(r)
            out.append({"codice": "archivi_discordi", "tipo": t, "date": [_estremi(x) for x in per_archivio.values()]})
    return out


def _esempi(ids: list[int]) -> list[dict]:
    docs = Document.objects.filter(pk__in=ids).select_related("version__source").in_bulk()
    return [{"documento": pk, "versione": d.version_id, "titolo": d.title or d.xml_id, "fonte": d.version.source.title,
             "da": d.date_not_before.year, "a": (d.date_not_after or d.date_not_before).year}
            for pk in ids if (d := docs.get(pk))]
