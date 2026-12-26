"""Schede di persone, luoghi e gruppi: filtri, faccette, riassunti per l'elenco e profilo della singola scheda.

REQ-UI-24 (elenco a schede con faccette) e REQ-UI-25 (scheda come profilo). Il profilo segue il modello a fattoidi
della prosopografia: ogni cosa che si dice di una persona è un'affermazione di un passo di una fonte, con il suo
rimando (Bradley e Short 2005, doi:10.1093/llc/fqi022; Pasin e Bradley 2015, doi:10.1093/llc/fqt037). Per questo
i numeri del profilo sono conteggi di menzioni e di co-presenze nei passi, mai giudizi, e ogni voce porta al testo.

Contano solo le versioni delle fonti in uso (l'ultima, o quella fissata da un amministratore: REQ-AGG-08), così
una fonte importata due volte non raddoppia le menzioni. Le schede ricondotte a questa contano con lei.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from __future__ import annotations

import hashlib
from collections import Counter, defaultdict

from django.core.cache import cache
from django.db.models import Count, F, Max, Min, Q, QuerySet

from apps.factoids import appartenenze, eventi
from apps.factoids.attributi import atti_della_scheda, titoli_della_scheda
from apps.factoids.date_dei_fatti import tre_date
from apps.factoids.models import Factoid, Mention, Provenance
from apps.networks.cache import CHIAVE_MENZIONI, DURATA, chiave, di_versione, generazioni, memorizza
from apps.prosopography.models import DatoEsterno, Entity, ExternalId
from apps.prosopography.vista import Vista
from apps.sources.models import Source, SourceVersion
from apps.sources.versioni import id_in_uso
from rfm import azioni

#: chiavi della fonte stessa, non di un archivio di autorità: non contano come identificazione
SCHEMI_DELLA_FONTE = ("source",)
STATI = ("rivista", "non-rivista", "ricondotta", "esclusa", "tutte")
PRIMI_COMPAGNI = 12
PER_PAGINA = 50                                            # come PAGE_SIZE dell'API
PRIMI_LUOGHI = 10
PRIMI_GRUPPI = 6
PRIMI_FORME = 10
MASSIMO_RELAZIONI = 60
#: i conti di una versione restano in cache finché la versione non cambia; poi scadono da soli
DURATA_CONTI = 30 * 24 * 3600
#: quante versioni contare con una sola interrogazione: poche, perché su un server piccolo stia nella memoria
VERSIONI_ALLA_VOLTA = 10
#: i parametri che scelgono le schede dell'elenco e le faccette (la pagina no: si taglia dopo)
FILTRI = ("q", "kind", "stato", "identificata", "menzioni", "fonte", "ordine")


def id_versioni_in_uso() -> list[int]:
    return id_in_uso()


def conti(versioni: list[int]) -> dict[int, dict[int, tuple]]:
    """Per ogni versione, le sue schede: quante menzioni e gli anni dei documenti (il primo inizio, l'ultima fine).

    È la lettura che costa, perché passa per tutte le menzioni. Una versione importata però non cambia quasi mai: i suoi
    conti restano in cache finché non cambiano le sue menzioni o i suoi documenti, e una modifica altrove (una scheda, un
    identificativo, un'altra fonte) non li fa rifare (REQ-NF-20)."""
    chiavi = _chiavi_dei_conti(versioni)
    pronti = cache.get_many(chiavi.values())
    out = {v: pronti[k] for v, k in chiavi.items() if k in pronti}
    mancano = [v for v in versioni if v not in out]
    for i in range(0, len(mancano), VERSIONI_ALLA_VOLTA):
        blocco = mancano[i:i + VERSIONI_ALLA_VOLTA]
        nuovi: dict[int, dict[int, tuple]] = {v: {} for v in blocco}
        for vid, eid, n, da, a, a2 in (
                Mention.objects.filter(segment__document__version_id__in=blocco).order_by()
                .values_list("segment__document__version_id", "entity_id")
                .annotate(n=Count("pk"), da=Min("segment__document__date_not_before"),
                          a=Max("segment__document__date_not_before"), a2=Max("segment__document__date_not_after"))):
            fine = max((x for x in (a, a2) if x is not None), default=None)
            nuovi[vid][eid] = (n, da and da.year, fine and fine.year)
        cache.set_many({chiavi[v]: x for v, x in nuovi.items()}, DURATA_CONTI)
        out.update(nuovi)
    return out


def _chiavi_dei_conti(versioni: list[int]) -> dict[int, str]:
    g = generazioni([CHIAVE_MENZIONI, *map(di_versione, versioni)])
    return {v: f"schede-conti:{v}:{g[CHIAVE_MENZIONI]}:{g[di_versione(v)]}" for v in versioni}


def indice(versioni: list[int]) -> dict:
    """Ciò che serve a filtrare, contare e ordinare tutte le schede, letto una volta e tenuto in cache.

    ``righe``: (id, tipo, provvisoria, esclusa, identificata, ricondotta a), in ordine di nome; ``menzioni``: quante
    menzioni ha ogni scheda nelle versioni in uso (chi non ne ha manca); ``fonti``: in quali fonti sono. Le menzioni e le
    fonti di una variante contano anche nella scheda principale, come nel profilo. Così ogni combinazione di filtri
    si ricava da qui, senza ricontare centinaia di migliaia di menzioni a ogni clic."""
    return memorizza("schede-indice", {"versioni": versioni}, lambda: _calcola(versioni)[0], una_volta=20)[0]


def riepiloghi(versioni: list[int]) -> dict[int, tuple]:
    """Per ogni scheda con menzioni: quante in ciascuna fonte, e gli anni che copre. Nasce insieme all'indice."""
    trovati = cache.get(chiave("schede-riepiloghi", {"versioni": versioni}))
    return trovati if trovati is not None else _calcola(versioni)[1]


def _calcola(versioni: list[int]) -> tuple[dict, dict]:
    k = chiave("schede-riepiloghi", {"versioni": versioni})        # prima di leggere: vale per i dati di adesso
    fonte_di = dict(SourceVersion.objects.filter(pk__in=versioni).values_list("pk", "source_id"))
    escluse = Vista.esclusi_comuni()
    identificate = set(ExternalId.objects.filter(ignored=False).exclude(scheme__in=SCHEMI_DELLA_FONTE)
                       .values_list("entity_id", flat=True))
    righe = [(pk, kind, provvisoria, pk in escluse, pk in identificate, padre)
             for pk, kind, provvisoria, padre in Entity.objects.order_by("label", "pk")
             .values_list("pk", "kind", "provisional", "merged_into_id")]
    menzioni, per_fonte, anni = _somma(versioni, fonte_di)
    padri = {r[0]: r[5] for r in righe if r[5] is not None}
    proprie = {eid: (menzioni[eid], per_fonte[eid], anni[eid]) for eid in padri if eid in menzioni}
    for eid, (n, fonti, date) in proprie.items():                  # una variante conta anche nella sua scheda principale
        pk = _principale(eid, padri)
        if pk == eid:
            continue
        menzioni[pk] = menzioni.get(pk, 0) + n
        per_fonte[pk] = tuple((Counter(dict(per_fonte.get(pk, ()))) + Counter(dict(fonti))).items())
        anni[pk] = _unisci(anni.get(pk), date)
    riep = {pk: (f, anni[pk] if anni[pk][0] is not None else None) for pk, f in per_fonte.items()}
    cache.set(k, riep, DURATA)
    return {"righe": righe, "menzioni": menzioni, "fonti": {pk: tuple(x for x, _ in f) for pk, f in per_fonte.items()}}, riep


def _unisci(a: tuple | None, b: tuple) -> tuple:
    """Gli anni di due gruppi di menzioni insieme; un estremo che manca non conta."""
    if a is None:
        return b
    return (min((x for x in (a[0], b[0]) if x is not None), default=None),
            max((x for x in (a[1], b[1]) if x is not None), default=None))


def _somma(versioni: list[int], fonte_di: dict[int, int]) -> tuple[dict, dict, dict]:
    """I conti di tutte le versioni in uso sommati per scheda: menzioni, menzioni in ogni fonte, anni. In cache finché
    non cambiano le menzioni di una di loro: se cambia solo una scheda si ritrova la somma già fatta."""
    k = f"schede-somma:{_impronta(_chiavi_dei_conti(versioni).values())}"
    if (pronta := cache.get(k)) is not None:
        return pronta
    menzioni: dict[int, int] = defaultdict(int)
    per_fonte: dict[int, list] = defaultdict(list)
    anni: dict[int, tuple] = {}
    for vid, sue in conti(versioni).items():                       # una versione sola per fonte: le fonti non si ripetono
        fonte = fonte_di[vid]
        for eid, (n, da, a) in sue.items():
            menzioni[eid] += n
            per_fonte[eid].append((fonte, n))
            anni[eid] = _unisci(anni.get(eid), (da, a))
    somma = dict(menzioni), {pk: tuple(f) for pk, f in per_fonte.items()}, anni
    cache.set(k, somma, DURATA_CONTI)
    return somma


def _impronta(chiavi) -> str:
    return hashlib.sha256("|".join(chiavi).encode()).hexdigest()


def scalda() -> None:
    """Prepara l'elenco come si apre la prima volta, perché non lo aspetti chi arriva (REQ-NF-20)."""
    versioni = id_versioni_in_uso()
    apertura = {"menzioni": "con"}
    riassunti(elenco(apertura, versioni)[:PER_PAGINA], versioni)
    faccette(apertura)
    _testi()


def _principale(pk: int, padri: dict[int, int]) -> int:
    """La scheda a cui ``pk`` è ricondotta, seguendo la catena; un ciclo si ferma dov'è."""
    visti = {pk}
    while (padre := padri.get(pk)) is not None and padre not in visti:
        visti.add(padre)
        pk = padre
    return pk


def menzioni_per_scheda(versioni: list[int]) -> dict[int, int]:
    """Quante menzioni ha ogni scheda nelle versioni in uso, con quelle delle sue varianti (chi non ne ha manca)."""
    return indice(versioni)["menzioni"]


def solo_in_fonti_spente(versioni: list[int]) -> list[int]:
    """Le schede citate in fonti disattivate e in nessuna versione in uso (REQ-AGG-09): non si mostrano."""
    def calcola() -> list[int]:
        if not Source.objects.filter(attiva=False).exists():
            return []
        ferme = SourceVersion.objects.filter(source__attiva=False).order_by("pk").values_list("pk", flat=True)
        spente = set().union(*conti(list(ferme)).values())
        return sorted(spente - menzioni_per_scheda(versioni).keys())
    return memorizza("schede-spente", {"versioni": versioni}, calcola)[0]


def _testi() -> dict[int, str]:
    """Il nome preferito e le forme di ogni scheda, in minuscolo: la ricerca li scorre in memoria."""
    def calcola() -> dict[int, str]:
        return {pk: "\n".join([label, *(x for x in forme or () if isinstance(x, str))]).lower()
                for pk, label, forme in Entity.objects.values_list("pk", "label", "attrs__forme")}
    return memorizza("schede-testi", {}, calcola, una_volta=20)[0]


def _con_testo(q: str) -> set[int]:
    """Le schede con ``q`` nel nome preferito o in una delle forme lette nelle fonti."""
    q = q.lower()
    return {pk for pk, testo in _testi().items() if q in testo}


def _sceglie(p, versioni: list[int]):
    """Una funzione che dà le righe dell'indice scelte dai filtri; ``salta`` toglie quello della faccetta che si conta."""
    ind = indice(versioni)
    menzioni, fonti = ind["menzioni"], ind["fonti"]
    q = (p.get("q") or "").strip()
    trovate = _con_testo(q) if q else None
    nascoste = set(solo_in_fonti_spente(versioni))
    base = [r for r in ind["righe"] if r[0] not in nascoste and (trovate is None or r[0] in trovate)]
    kind, ident, fonte = p.get("kind"), p.get("identificata"), (p.get("fonte") or "")
    con_menzioni = {"con": True, "senza": False}.get(p.get("menzioni") or "")
    ident = {"si": True, "no": False}.get(ident or "")
    fonte = None if not fonte else int(fonte) if str(fonte).isdecimal() else -1

    def scegli(salta: str | None = None, stato: str = p.get("stato") or "") -> list[tuple]:
        # una variante sta comunque nella sua scheda principale: «con menzioni» non la toglie dalle ricondotte
        menzionata = None if con_menzioni and stato == "ricondotta" else con_menzioni

        def va(r: tuple) -> bool:
            pk, tipo, provvisoria, esclusa, identificata, padre = r
            if stato == "ricondotta":
                if padre is None:
                    return False
            elif stato != "tutte":                             # le varianti ricondotte stanno nella scheda principale
                if (padre is not None or (stato == "rivista" and provvisoria)
                        or (stato == "non-rivista" and not provvisoria) or (stato == "esclusa" and not esclusa)):
                    return False
            return not ((kind and salta != "kind" and tipo != kind)
                        or (ident is not None and salta != "identificata" and identificata != ident)
                        or (menzionata is not None and salta != "menzioni" and (pk in menzioni) != menzionata)
                        or (fonte is not None and salta != "fonte" and fonte not in fonti.get(pk, ())))
        return [r for r in base if va(r)]
    return scegli


def _chiave(p, versioni: list[int]) -> dict:
    filtri = {k: (p.get(k) or "").strip() for k in FILTRI}
    return {"filtri": {k: v for k, v in filtri.items() if v}, "versioni": versioni}


def elenco(p, versioni: list[int] | None = None) -> list[int]:
    """Gli id delle schede dell'elenco, nell'ordine scelto, dall'indice in cache (REQ-NF-06).

    Anche il risultato di ogni combinazione di filtri resta in cache: le pagine successive e il ritorno all'elenco lo
    ritrovano. La generazione delle schede lo invalida quando cambiano schede, menzioni, fonti, versioni o
    identificativi."""
    versioni = versioni if versioni is not None else id_versioni_in_uso()

    def calcola() -> list[int]:
        ids = [r[0] for r in _sceglie(p, versioni)()]          # in ordine di nome, quello del database
        if p.get("ordine") != "nome":                          # per menzioni; a parità resta l'ordine per nome
            n = menzioni_per_scheda(versioni)                  # (l'ordinamento di Python è stabile)
            ids.sort(key=lambda pk: -n.get(pk, 0))
        return ids
    return memorizza("schede-elenco", _chiave(p, versioni), calcola)[0]


def faccette(p) -> dict:
    """Conteggi per tipo, stato, identificazione, menzioni e fonte; ciascuno con gli altri filtri attivi (Yee et al. 2003)."""
    p = dict(p.items())                                        # QueryDict: un valore per chiave
    versioni = id_versioni_in_uso()
    return memorizza("schede-faccette", _chiave(p, versioni), lambda: _faccette(p, versioni))[0]


def _faccette(p: dict, versioni: list[int]) -> dict:
    scegli = _sceglie(p, versioni)
    ind = indice(versioni)
    per_stato = scegli("stato", "")
    riviste = sum(not r[2] for r in per_stato)
    per_ident = scegli("identificata")
    si = sum(r[4] for r in per_ident)
    per_menzioni = scegli("menzioni")
    con = sum(r[0] in ind["menzioni"] for r in per_menzioni)
    per_fonte = Counter(f for r in scegli("fonte") for f in ind["fonti"].get(r[0], ()))
    titoli = dict(Source.objects.filter(pk__in=per_fonte).values_list("pk", "title"))
    return {"tipi": dict(Counter(r[1] for r in scegli("kind"))),
            "stati": {"rivista": riviste, "non-rivista": len(per_stato) - riviste, "esclusa": sum(r[3] for r in per_stato),
                      "ricondotta": len(scegli("stato", "ricondotta"))},
            "identificata": {"si": si, "no": len(per_ident) - si},
            "menzioni": {"con": con, "senza": len(per_menzioni) - con},
            "fonti": [{"id": f, "titolo": titoli[f], "n": n}
                      for f, n in sorted(per_fonte.items(), key=lambda x: (-x[1], titoli[x[0]]))]}


def riassunti(ids: list[int], versioni: list[int] | None = None) -> dict[int, dict]:
    """Per ogni scheda dell'elenco: in quali fonti compare e in che anni (date proprie dei documenti).

    In cache per pagina: le prime schede dell'elenco sono le più citate, e riassumerle è il passo che costa."""
    versioni = versioni if versioni is not None else id_versioni_in_uso()
    return memorizza("schede-riassunti", {"ids": ids, "versioni": versioni}, lambda: _riassunti(ids, versioni))[0]


def _riassunti(ids: list[int], versioni: list[int]) -> dict[int, dict]:
    riep = riepiloghi(versioni)
    scelti = {pk: riep.get(pk, ((), None)) for pk in ids}
    titoli = dict(Source.objects.filter(pk__in={f for fonti, _ in scelti.values() for f, _ in fonti}).values_list("pk", "title"))
    return {pk: {"fonti": [{"id": f, "titolo": titoli.get(f, ""), "n": n} for f, n in sorted(fonti, key=lambda x: (-x[1], x[0]))],
                 "anni": {"da": anni[0], "a": anni[1]} if anni else None}
            for pk, (fonti, anni) in scelti.items()}


def _vicini(segmenti: QuerySet, ids: list[int], kind: str, quanti: int) -> list[dict]:
    """Le schede di un tipo citate negli stessi passi, per numero di passi in comune."""
    rows = (Mention.objects.filter(segment_id__in=segmenti, entity__kind=kind).exclude(entity_id__in=ids)
            .values("entity_id", "entity__label", "entity__merged_into")
            .annotate(n=Count("segment_id", distinct=True)).order_by("-n", "entity__label")[:quanti * 2])
    uniti: dict[int, dict] = {}
    for r in rows:                                           # una variante ricondotta conta con la sua scheda
        pk = r["entity__merged_into"] or r["entity_id"]
        if pk in ids:
            continue
        uniti.setdefault(pk, {"id": pk, "label": "", "n": 0})["n"] += r["n"]
    for pk, label in Entity.objects.filter(pk__in=uniti).values_list("pk", "label"):
        uniti[pk]["label"] = label
    return sorted(uniti.values(), key=lambda v: (-v["n"], v["label"]))[:quanti]


def _dalle_menzioni(ids: list[int], versioni: list[int]) -> dict:
    """La parte del profilo che si ricava dalle menzioni: conteggi, forme, fonti, anni, compagni di passo."""
    men = Mention.objects.filter(entity_id__in=ids, segment__document__version_id__in=versioni)
    totale = men.count()
    per_prov = dict(men.values_list("provenance").annotate(n=Count("pk")))
    forme = [{"forma": f, "n": n} for f, n in men.values_list("surface").annotate(n=Count("pk")).order_by("-n", "surface")[:PRIMI_FORME]]
    fonti = [{"id": r["segment__document__version__source_id"], "titolo": r["segment__document__version__source__title"],
              "versione": r["segment__document__version_id"], "n": r["n"]}
             for r in (men.values("segment__document__version__source_id", "segment__document__version__source__title",
                                  "segment__document__version_id").annotate(n=Count("pk")).order_by("-n"))]
    anni: Counter = Counter()
    senza_data = 0
    for da, a in men.values_list("segment__document__date_not_before", "segment__document__date_not_after"):
        if da is None:
            senza_data += 1
            continue
        fine = a or da
        span = range(da.year, fine.year + 1)
        for anno in span:                                    # un atto datato a un intervallo pesa per la sua parte
            anni[anno] += 1 / len(span)
    segmenti = men.values("segment_id")
    return {
        "menzioni": {"totale": totale, "dal_testo": totale - per_prov.get(Provenance.INFERENCE, 0),
                     "inferite": per_prov.get(Provenance.INFERENCE, 0), "per_provenienza": per_prov},
        "forme": forme, "fonti": fonti,
        "anni": {"serie": [{"anno": k, "menzioni": round(v, 2)} for k, v in sorted(anni.items())],
                 "da": min(anni) if anni else None, "a": max(anni) if anni else None, "senza_data": senza_data},
        "persone": _vicini(segmenti, ids, Entity.Kind.PERSON, PRIMI_COMPAGNI),
        "luoghi": _vicini(segmenti, ids, Entity.Kind.PLACE, PRIMI_LUOGHI),
        "gruppi": _vicini(segmenti, ids, Entity.Kind.GROUP, PRIMI_GRUPPI),
    }


def dalle_menzioni(ids: list[int], versioni: list[int]) -> dict:
    """La parte del profilo che si ricava dalle menzioni, dalla cache (per le schede più citate è quella che costa)."""
    return memorizza("schede-profilo", {"ids": ids, "versioni": versioni}, lambda: _dalle_menzioni(ids, versioni))[0]


def profilo(entity: Entity, senza_rifiutate: bool = False) -> dict:
    """Riassunto della scheda per la pagina di profilo (REQ-UI-25).

    Ciò che viene dalle menzioni (per una persona citata in migliaia di passi è la parte che costa) sta nella cache
    finché i dati non cambiano; le relazioni, che si decidono una per una nella revisione, si leggono ogni volta. Con
    ``senza_rifiutate`` mancano quelle rifiutate o rinviate: è come lo legge chi non ha un account (REQ-NF-23)."""
    versioni = id_versioni_in_uso()
    ids = [entity.pk, *Entity.objects.filter(merged_into=entity).values_list("pk", flat=True)]
    relazioni = []
    tutte = Factoid.objects.filter(Q(subject_id__in=ids) | Q(obj_id__in=ids), kind=Factoid.Kind.RELATION,
                                   segment__document__version_id__in=versioni)
    if senza_rifiutate:
        tutte = tutte.nelle_reti()
    fatti = (tutte.select_related("relation_type", "subject", "obj", "segment__document__version__source")
             .order_by("relation_type__label", "pk")[:MASSIMO_RELAZIONI])
    for f in fatti:
        soggetto = f.subject_id in ids
        altro = f.obj if soggetto else f.subject
        tipo = f.relation_type
        relazioni.append({
            "id": f.pk, "tipo": tipo.label if tipo else f.value,
            "lettura": (tipo.label if soggetto else (tipo.inverse_label or tipo.label)) if tipo else f.value,
            "azione": azioni.descrivi(tipo.code, f.value) if tipo else None,
            "categoria": tipo.core_category if tipo else "", "altro": {"id": altro.pk, "label": altro.label} if altro else None,
            "fonte": f.segment.document.version.source.title, "versione": f.segment.document.version_id,
            "documento": f.segment.document_id, "provenienza": f.provenance, "stato": f.status,
            "date": tre_date(f),
        })
    n_rel = tutte.count()
    atti, n_atti = atti_della_scheda(ids, versioni)
    # cariche ed eventi di un archivio esterno che un amministratore ha accettato (REQ-ARR-21), con la provenienza
    accettati = [{"id": d.pk, "tipo": d.tipo, "etichetta": d.etichetta or d.oggetto_qid, "tempo": d.tempo,
                  "archivio": d.archivio, "elemento": d.elemento}
                 for d in DatoEsterno.objects.filter(
                     entita_id__in=ids, tipo__in=[DatoEsterno.Tipo.CARICA, DatoEsterno.Tipo.EVENTO],
                     stato=DatoEsterno.Stato.ACCETTATO).order_by(F("anno_da").asc(nulls_last=True), "pk")]
    return {
        "scheda": entity.pk,
        "ricondotte": [{"id": pk, "label": lab} for pk, lab in Entity.objects.filter(pk__in=ids[1:]).order_by("label").values_list("pk", "label")],
        **dalle_menzioni(ids, versioni),
        "relazioni": relazioni, "relazioni_totale": n_rel, "accettati": accettati,
        "titoli": titoli_della_scheda(ids, versioni), "atti": atti, "atti_totale": n_atti,
        "appartenenze": appartenenze.della_scheda(ids, senza_rifiutate), "eventi": eventi.della_scheda(ids, senza_rifiutate),
    }
