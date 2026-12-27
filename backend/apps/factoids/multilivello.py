"""Raccolta delle relazioni per l'analisi a più livelli e loro revisione (REQ-ARR-17, 19, 21, REQ-RET-02, REQ-ANA-16).

Si raccolgono, nello stesso ambito di Esplora (fonti, portale, raccolta, periodo, tipi di scheda, vista):

- le **relazioni dei passi** (fattoidi di relazione): dichiarate dalla fonte, trovate dal modulo delle formule,
  aggiunte da uno studioso. Le inferenze non ancora riviste restano fuori, se non si chiedono (REQ-RET-03);
- le **parentele di Wikidata** che un amministratore ha accettato (REQ-ARR-21), tenute distinte: non vengono da
  un passo. Su richiesta anche quelle non ancora decise;
- la **co-presenza** nel testo, come livello a sé, con l'unità scelta (frase, paragrafo, atto).

Ogni scheda è letta nella sua forma canonica e le schede escluse dalle reti restano fuori, come in Esplora.
Le misure sono in ``rfm.multilivello``.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict

from django.db import transaction
from django.db.models import F, Q
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.factoids import date_dei_fatti
from apps.factoids.models import Cert, Factoid, Mention, Provenance, RelationType, ReviewStatus
from apps.factoids.relazioni import tipo_del_vocabolario
from apps.networks import explore as esplora
from apps.networks.services import collect_units, graph_from_units, period_bounds
from apps.prosopography.models import DatoEsterno, Entity
from apps.prosopography.schede import id_versioni_in_uso
from apps.prosopography.vista import Vista
from apps.sources.models import Segment
from rfm import azioni
from rfm import multilivello as mm
from rfm import relazioni as regole
from rfm import tipi_relazione
from rfm.durata import SENZA_DATA, scegli
from rfm.errori import DatiNonValidi

#: rapporto di un archivio esterno (Wikidata, Norman Sicily Project) -> (tipo, la scheda del dato è il soggetto?)
WIKIDATA = {"padre": ("figlio-di", True), "madre": ("figlio-di", True), "figlio o figlia": ("figlio-di", False),
            "coniuge": ("coniuge-di", True), "fratello o sorella": ("fratello-di", True)}
ORIGINE = {Provenance.EDITION: "fonte", Provenance.EDITORIAL: "fonte", Provenance.TRADITION: "fonte",
           Provenance.NORMALIZATION: "fonte", Provenance.INFERENCE: "modulo", Provenance.INTERPRETATION: "studioso",
           Provenance.EXTERNAL: "esterno"}
ESTERNI = ("no", "accettati", "tutti")
# Legami dichiarati restituiti uno per uno, per disegnarli sul grafo di Esplora: oltre, solo il totale.
ELENCO_LEGAMI = 5000


def vocabolario() -> tuple[dict[str, str], dict[str, dict]]:
    """Livelli (codice -> etichetta) e tipi del vocabolario comune."""
    cfg = regole.carica(regole.CONFIG)
    return {**cfg["livelli"], mm.COPRESENZA: "co-presenza nel testo"}, {t["code"]: t for t in cfg["tipi"]}


def con_specifici(codice: str) -> set[str]:
    """Il tipo e tutti i più specifici (REQ-MOD-05), compresi quelli aggiunti dagli amministratori sotto di esso."""
    padri = dict(RelationType.objects.values_list("code", "parent__code"))
    return tipi_relazione.compresi(codice, {**padri, **tipi_relazione.padri(vocabolario()[1])})


def parametri(query, utente=None) -> dict:
    """Ambito come in Esplora, più livelli, parentele esterne, deduzioni e co-presenza."""
    p = esplora.parse(query, utente)
    etichette, _ = vocabolario()
    scelti = query.get("livelli") or ""
    scelti = [x for x in (scelti if isinstance(scelti, list) else str(scelti).split(",")) if x.strip()]
    ignoti = sorted(set(scelti) - set(etichette))
    if ignoti:
        raise esplora.ScopeError(f"livelli non previsti: {', '.join(ignoti)}")
    esterni = (query.get("esterni") or "accettati").strip()
    if esterni not in ESTERNI:
        raise esplora.ScopeError(f"«esterni» vuole {', '.join(ESTERNI)}")
    si = ("1", "true", "sì", "si")
    p.update({
        "livelli": scelti or list(etichette),
        "esterni": esterni,
        "deduzioni": str(query.get("deduzioni", "")).lower() in si,
        "copresenza": str(query.get("copresenza", "1")).lower() in si,
    })
    if mm.COPRESENZA not in p["livelli"]:
        p["copresenza"] = False
    elif not p["copresenza"]:
        p["livelli"] = [x for x in p["livelli"] if x != mm.COPRESENZA]
    if not p["livelli"]:
        raise esplora.ScopeError("scegliere almeno un livello")
    return p


def dichiarate(versioni, tipi_schede, inferenze: bool, periodo, vista, esterni: str = "accettati",
               ristretto: bool = False, fuori: Counter | None = None,
               fuori_livelli: Counter | None = None, vivi=None, durate: dict | None = None,
               fuori_durata: Counter | None = None, da_rivedere: Counter | None = None) -> tuple[list[mm.Legame], dict[int, str]]:
    """Le relazioni dichiarate (passi e parentele esterne) delle ``versioni``, tra schede canoniche della ``vista``.

    ``ristretto``: le parentele esterne solo tra schede citate nelle versioni (l'ambito non è tutto il portale).
    ``fuori`` conta ciò che resta fuori e perché; ``fuori_livelli`` conta per livello le relazioni lasciate fuori
    dai tipi di scheda scelti (un livello che lega persone e luoghi resta vuoto se i luoghi non sono nella rete).

    ``durate`` (REQ-RET-10, ``apps.networks.durata``): nel periodo contano i legami che allora esistevano, e ogni legame
    dice da quando a quando vale; senza, come nelle reti salvate prima, contano gli anni in cui il fatto è attestato.
    ``fuori_durata`` conta per motivo e tipo chi resta fuori dal periodo; ``da_rivedere`` per tipo le inferenze non riviste
    che nel periodo entrerebbero.
    """
    from apps.networks.durata import Tempo
    _, tipi = vocabolario()
    # con ``vivi`` (un ``FiltroVita``, REQ-ANA-35) contano solo le relazioni tra persone che potevano essere in vita
    fuori = fuori if fuori is not None else Counter()
    esclusi = vista.esclusi_comuni()
    canonico: dict[int, int] = {}
    tipo_scheda: dict[int, str] = {}

    def scheda(eid: int) -> int | None:
        c = canonico.get(eid)
        if c is None:
            c = canonico[eid] = vista.canonico(eid)
        return None if vista.esclusa_id(eid, c, esclusi) else c

    legami: list[mm.Legame] = []
    fatti = (Factoid.objects.filter(kind=Factoid.Kind.RELATION, obj__isnull=False, relation_type__isnull=False,
                                    segment__document__version__in=versioni)
             .nelle_reti()
             .values_list("pk", "subject_id", "subject__kind", "obj_id", "obj__kind", "relation_type__code",
                          "provenance", "cert", "status", "date_origine", "not_before", "not_after",
                          "segment__document__date_not_before", "segment__document__date_not_after"))
    candidati = []
    for pk, s, sk, o, ok, codice, prov, cert, stato, origine, nb, na, dnb, dna in fatti.iterator(chunk_size=5000):
        nb, na = date_dei_fatti.vale(origine, nb, na, dnb, dna)
        t = tipi.get(codice, {})
        if sk not in tipi_schede or ok not in tipi_schede:
            fuori["tipo_di_scheda"] += 1
            if fuori_livelli is not None:
                fuori_livelli.update(t.get("livelli") or ["altro"])
            continue
        validato = stato != ReviewStatus.UNREVIEWED or prov != Provenance.INFERENCE
        if not validato and not inferenze:
            fuori["inferenze_non_riviste"] += 1
            if da_rivedere is None:
                continue
        a, b = scheda(s), scheda(o)
        if a is None or b is None:
            fuori["schede_escluse"] += 1
            continue
        candidati.append((pk, a, sk, b, ok, codice, prov, cert, validato, origine, nb, na))

    tempo = Tempo(periodo, vista, durate, vivi)
    # l'ultima attestazione e le rotture servono tutte, anche fuori dal periodo: dicono quando un legame finisce
    tempo.impara((codice, a, b, bool(tipi.get(codice, {}).get("simmetrico")), nb, na)
                 for _, a, _, b, _, codice, _, _, validato, _, nb, na in candidati if validato or inferenze)
    for pk, a, sk, b, ok, codice, prov, cert, validato, origine, nb, na in candidati:
        t = tipi.get(codice, {})
        persone = [e if k == "person" else None for e, k in ((a, sk), (b, ok))]
        quando = tempo.di_un_fatto(codice, a, b, persone, bool(t.get("simmetrico")), origine, nb, na)
        if not validato and not inferenze:                   # non entra: si dice quante entrerebbero
            if quando.motivo is None:
                da_rivedere[codice] += 1
            continue
        if quando.motivo is not None:
            fuori["non_datate" if quando.motivo == SENZA_DATA else "fuori_periodo"] += 1
            if fuori_durata is not None:
                fuori_durata[quando.motivo, codice] += 1
            continue
        if vivi and not all(vivi.ammette(e, quando.da, quando.a) for e in persone if e is not None):
            fuori["non_in_vita"] += 1
            continue
        tipo_scheda[a], tipo_scheda[b] = sk, ok
        legami.append(mm.Legame(a=a, b=b, tipo=codice, livelli=tuple(t.get("livelli") or ["altro"]),
                                origine=ORIGINE.get(prov, "fonte"), certezza=cert or Cert.MEDIUM,
                                simmetrico=bool(t.get("simmetrico")), prova=(f"f{pk}",), validato=validato,
                                durata=quando.durata))

    if esterni != "no" and "person" in tipi_schede:
        nell_ambito = None
        # le schede citate solo in fonti disattivate non contano (REQ-AGG-09), nemmeno con le parentele esterne
        from apps.prosopography.schede import solo_in_fonti_spente
        spente = set(solo_in_fonti_spente(sorted(v.pk for v in versioni)))
        if ristretto:
            nell_ambito = {scheda(e) for e in Mention.objects.filter(segment__document__version__in=versioni).nelle_reti()
                           .values_list("entity_id", flat=True).distinct().iterator(chunk_size=20000)}
        stati = [DatoEsterno.Stato.ACCETTATO] if esterni == "accettati" else \
            [DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.PROPOSTA, DatoEsterno.Stato.INFORMATIVO]
        dati = (DatoEsterno.objects.filter(tipo=DatoEsterno.Tipo.PARENTELA, oggetto__isnull=False, stato__in=stati,
                                           entita__kind="person", oggetto__kind="person")
                .values_list("pk", "entita_id", "oggetto_id", "rapporto", "stato", "archivio", "anno_da", "anno_a"))
        # la stessa parentela in due archivi conta una volta: prima quella accettata, a parità quella di Wikidata
        dati = sorted(dati, key=lambda d: (d[4] != DatoEsterno.Stato.ACCETTATO, d[5] != "wikidata", d[0]))
        visti = set()
        for pk, e, o, rapporto, stato, archivio, anno_da, anno_a in dati:
            if rapporto not in WIKIDATA:
                continue
            a, b = scheda(e), scheda(o)
            if a is None or b is None or {e, o, a, b} & spente \
                    or (nell_ambito is not None and (a not in nell_ambito or b not in nell_ambito)):
                fuori["esterni_fuori_ambito"] += 1
                continue
            codice, soggetto = WIKIDATA[rapporto]
            if not soggetto:
                a, b = b, a
            k = (codice, a, b) if not tipi[codice]["simmetrico"] else (codice, *sorted((a, b)))
            if k in visti:                                   # padre di A e figlio di B: la stessa parentela due volte
                continue
            visti.add(k)
            quando = tempo.di_un_archivio(codice, a, b, anno_da, anno_a)
            if quando.motivo is not None:
                fuori["non_datate" if quando.motivo == SENZA_DATA else "fuori_periodo"] += 1
                if fuori_durata is not None:
                    fuori_durata[quando.motivo, codice] += 1
                continue
            if vivi and not (vivi.ammette(a, quando.da, quando.a) and vivi.ammette(b, quando.da, quando.a)):
                fuori["non_in_vita"] += 1            # senza una durata conta il periodo scelto
                continue
            tipo_scheda[a] = tipo_scheda[b] = "person"
            legami.append(mm.Legame(a=a, b=b, tipo=codice, livelli=tuple(tipi[codice]["livelli"]), origine=archivio,
                                    certezza=Cert.MEDIUM, simmetrico=tipi[codice]["simmetrico"], prova=(f"w{pk}",),
                                    validato=stato == DatoEsterno.Stato.ACCETTATO, durata=quando.durata))
    return legami, tipo_scheda


def raccogli(p: dict) -> tuple[list[mm.Legame], dict[int, str], dict, dict]:
    """Legami dell'ambito ``p``, nomi delle schede, conteggi di ciò che è rimasto fuori e il livello della
    co-presenza già costruito (``{"copresenza": grafo}``, vuoto se non chiesto)."""
    sources = esplora.scope_sources(p)
    versioni = esplora.latest_versions(sources)
    periodo = period_bounds({k: p[k] for k in ("dal", "al") if p[k] is not None})
    fuori = Counter()
    from apps.networks.vita import filtro
    spec = esplora.spec_for(p)
    vista = Vista.da_filtri(spec.filters)                    # con le presenze d'ufficio tolte, se chiesto (REQ-RET-13)
    legami, tipo_scheda = dichiarate(versioni, p["tipi"], p["inferenze"], periodo, vista, p["esterni"],
                                     any(p[k] for k in esplora.SCOPE_KEYS), fuori,
                                     vivi=filtro({"vita": p["vita"]}, vista, periodo), durate=p["durate"])
    if p["legami"]:                                          # solo i rapporti attivi, o le sole parentele (REQ-RET-10)
        restano = set(scegli({x.tipo for x in legami}, p["legami"]))
        legami = [x for x in legami if x.tipo in restano]

    unita = None
    pronti: dict = {}
    if p["copresenza"]:
        u = collect_units(versioni, p["tipi"], p["unita"], p["inferenze"], spec.filters)
        g = graph_from_units(u)
        g.graph["origini"] = g.graph["tipi"] = {mm.COPRESENZA: g.number_of_edges()} if g.number_of_edges() else {}
        pronti[mm.COPRESENZA] = g
        tipo_scheda.update(u.kinds)
        unita = {"unita": p["unita"], "nodi": g.number_of_nodes(), "legami": g.number_of_edges(),
                 "non_datati": len(u.excluded["non_datati"]), "fuori_periodo": len(u.excluded["fuori_periodo"])}

    ids = {x.a for x in legami} | {x.b for x in legami}
    nomi = dict(u.labels) if pronti else {}
    ids -= set(nomi)
    lista = list(ids)
    for i in range(0, len(lista), 20000):
        nomi.update(Entity.objects.filter(pk__in=lista[i:i + 20000]).values_list("pk", "label"))
    info = {"fonti": [{"id": s.pk, "titolo": s.title} for s in sources], "versioni": [v.pk for v in versioni],
            "fuori": dict(fuori), "copresenza": unita, "tipi_di_scheda": dict(Counter(tipo_scheda.values()))}
    return legami, nomi, info, pronti


def valuta(query, utente=None) -> dict:
    """La valutazione, dalla cache se la stessa combinazione è già stata calcolata sugli stessi dati (REQ-NF-06)."""
    from apps.networks.cache import memorizza
    p = parametri(query, utente)
    chiave = {**{k: p[k] for k in ("fonti", "portale", "tipo_fonte", "raccolta", "tipi", "unita", "dal", "al",
                                   "date", "vita", "ufficio", "ufficio_tieni", "ufficio_togli", "persone", "durate", "legami", "inferenze", "livelli", "relazioni", "esterni", "deduzioni", "copresenza")},
              "vista": None if p["vista"].vuota else p["vista"].impronta(),
              "versioni": sorted(v.pk for v in esplora.latest_versions(esplora.scope_sources(p))),
              "formato": 5}                                  # 5: con la durata dei legami
    risultato, in_cache = memorizza("multilivello", chiave, lambda: _valuta(p))
    return {**risultato, "dalla_cache": in_cache}


def _valuta(p: dict) -> dict:
    etichette, tipi = vocabolario()
    legami, nomi, info, pronti = raccogli(p)
    v = mm.valuta(legami, p["livelli"], etichette, nomi, deduzioni=p["deduzioni"], pronti=pronti, tipi=tipi,
                  relazioni=p["relazioni"])
    legami = tipi_relazione.restringi(legami, p["relazioni"])
    return {
        "modulo": f"{mm.MODULO} {mm.VERSIONE}",
        "ambito": {k: p[k] for k in ("fonti", "portale", "tipo_fonte", "raccolta", "tipi", "unita", "dal", "al",
                                      "inferenze", "livelli", "relazioni", "esterni", "deduzioni", "copresenza")},
        "regole": mm.REGOLE if p["deduzioni"] else {},
        "inferenze_incluse": sum(1 for x in legami if not x.validato),
        **info, **asdict(v), **elenco(legami, p["livelli"], tipi),
    }


def elenco(legami: list[mm.Legame], livelli: list[str], tipi: dict | None = None) -> dict:
    """I legami dichiarati uno per uno (non la co-presenza, non le deduzioni), sul primo livello scelto del loro tipo.

    Servono a Esplora per disegnarli sopra la rete delle citazioni e per dire quanti di essi compaiono anche insieme
    nel testo; una stessa coppia con lo stesso tipo conta una volta sola anche se più passi la attestano."""
    visti: dict[tuple, dict] = {}
    for x in legami:
        livello = next((liv for liv in x.livelli if liv in livelli), None)
        if livello is None or x.origine == mm.COPRESENZA:
            continue
        k = (x.tipo, *sorted((x.a, x.b))) if x.simmetrico else (x.tipo, x.a, x.b)
        if k in visti:
            visti[k]["validato"] = visti[k]["validato"] or x.validato
            continue
        visti[k] = {"a": x.a, "b": x.b, "tipo": x.tipo, "livello": livello, "origine": x.origine, "validato": x.validato}
    righe = sorted(visti.values(), key=lambda r: (livelli.index(r["livello"]), r["tipo"], r["a"], r["b"]))
    usati = {r["tipo"] for r in righe[:ELENCO_LEGAMI]}
    return {"legami": righe[:ELENCO_LEGAMI], "legami_totale": len(righe),
            "tipi_etichette": {k: t["label"] for k, t in (tipi or {}).items() if k in usati}}


# ------------------------------------------------------------------ revisione e raccolta a mano
def _deve(cond: bool, messaggio: str) -> None:
    if not cond:
        raise DatiNonValidi(messaggio)


@transaction.atomic
def decidi(f: Factoid, utente, esito: str, nota: str, tipo: str | None = None) -> Factoid:
    """Convalida, correzione del tipo o rifiuto di una relazione; la nota è obbligatoria per rifiutare o correggere."""
    _deve(f.kind == Factoid.Kind.RELATION, "si decidono qui solo le relazioni")
    _deve(esito in ("convalidato", "corretto", "rifiutato"), "esito: convalidato, corretto o rifiutato")
    nota = (nota or "").strip()
    _deve(esito == "convalidato" or bool(nota), "per rifiutare o correggere serve una nota")
    if esito == "corretto":
        _deve(bool(tipo), "per correggere serve il nuovo tipo")
        rt = tipo_del_vocabolario(tipo)
        _deve(rt is not None, f"tipo di relazione sconosciuto: {tipo}")
        if f.tipo_proposto_id is None:               # il primo tipo, quello del modulo: così non lo ripropone
            f.tipo_proposto = f.relation_type
        f.relation_type = rt
        f.sign = _segno(rt)
    f.status, f.nota, f.decisa_da, f.decisa_il = esito, nota, utente, timezone.now()
    f.save(update_fields=["status", "nota", "decisa_da", "decisa_il", "relation_type", "tipo_proposto", "sign"])
    from apps.sources.conflitti import chiudi_superati
    chiudi_superati(utente, nota, fattoide=f)
    _invalida()
    return f


@transaction.atomic
def aggiungi(utente, segmento: int, soggetto: int, oggetto: int, tipo: str, certezza: str, nota: str,
             data: dict | None = None) -> Factoid:
    """Relazione letta da uno studioso in un passo: interpretazione dichiarata, con chi l'ha registrata. ``data`` (``da``,
    ``a``, ``certezza``, ``nota``) è quella del fatto, se il passo o uno studio la dicono; senza, vale quella del passo o
    del documento (REQ-MOD-06)."""
    seg = Segment.objects.filter(pk=segmento).first()
    _deve(seg is not None, "passo inesistente")
    _deve(seg.document.version_id in set(id_versioni_in_uso()),
          "il passo è di una fonte disattivata o di una versione non in uso: la relazione non conterebbe")
    rt = tipo_del_vocabolario(tipo)
    _deve(rt is not None, f"tipo di relazione sconosciuto: {tipo}")
    a, b = Entity.objects.filter(pk=soggetto).first(), Entity.objects.filter(pk=oggetto).first()
    _deve(a is not None and b is not None, "scheda inesistente")
    _deve(a.pk != b.pk, "una relazione lega due schede diverse")
    _deve(certezza in Cert.values, f"certezza: {', '.join(Cert.values)}")
    attese = "place" if rt.oggetto == "luogo" else "person"
    _deve(b.kind == attese or (rt.oggetto != "luogo" and b.kind == "group"),
          f"«{rt.label}» vuole come oggetto {'un luogo' if attese == 'place' else 'una persona o un gruppo'}")
    presenti = set(Mention.objects.filter(segment=seg).values_list("entity_id", flat=True))
    _deve(a.pk in presenti or b.pk in presenti, "almeno una delle due schede deve essere citata nel passo")
    f = Factoid(
        kind=Factoid.Kind.RELATION, segment=seg, subject=a, obj=b, relation_type=rt, sign=_segno(rt),
        provenance=Provenance.INTERPRETATION, resp=f"studioso {utente.get_username()}", cert=certezza,
        status=ReviewStatus.VALIDATED, nota=(nota or "").strip(), decisa_da=utente, decisa_il=timezone.now())
    if data and (data.get("da") or data.get("a")):
        date_dei_fatti.scrivi(f, utente, str(data.get("da") or ""), str(data.get("a") or ""),
                              str(data.get("certezza") or certezza), str(data.get("nota") or nota))
    else:
        for campo, valore in zip(date_dei_fatti.CAMPI, date_dei_fatti.del_passo(seg, date_dei_fatti.certezze_dei_passi([seg.pk]))):
            setattr(f, campo, valore)
    f.save()
    _invalida()
    return f


def _segno(tipo: RelationType) -> int:
    """Il segno segue il tipo (REQ-ARR-22); i tipi che non sono azioni tengono il valore di sempre, 1."""
    s = azioni.segno(tipo.code)
    return 1 if s is None else s


def _invalida() -> None:
    from apps.networks.cache import invalida
    invalida(versioni=())


def tra_schede_diverse(qs):
    """Senza le relazioni tra due schede che nel frattempo sono state unite: non c'è più niente da decidere (REQ-ARR-38).
    Non si cancellano: se l'unione si annulla, tornano."""
    return qs.annotate(
        _soggetto=Coalesce("subject__merged_into", "subject"), _oggetto=Coalesce("obj__merged_into", "obj")).exclude(
        _soggetto=F("_oggetto"))


def relazioni(filtri: dict):
    """Le relazioni per la revisione, con passo e schede; filtri: stato, livello, tipo, fonte, entita, origine.
    Un tipo generale comprende i più specifici (REQ-MOD-05).

    Solo quelle delle versioni in uso: le fonti disattivate non contano da nessuna parte (REQ-AGG-09), e le versioni
    vecchie o non scelte nemmeno (REQ-AGG-08), come nel profilo della scheda e in Esplora."""
    qs = (Factoid.objects.filter(kind=Factoid.Kind.RELATION, obj__isnull=False,
                                 segment__document__version_id__in=id_versioni_in_uso())
          .select_related("subject", "obj", "relation_type", "segment__document__version__source", "decisa_da", "date_da")
          .order_by("segment__document__version__source__title", "segment__document_id", "segment__index", "pk"))
    if s := filtri.get("stato"):
        qs = qs.filter(status=s)
    if t := filtri.get("tipo"):
        qs = qs.filter(relation_type__code__in=con_specifici(t))
    if liv := filtri.get("livello"):
        qs = qs.filter(relation_type__livelli__contains=[liv])
    if f := filtri.get("fonte"):
        qs = qs.filter(segment__document__version__source_id=f)
    if e := filtri.get("entita"):
        try:
            uno = Vista.comune().alias({int(e)})            # anche le schede ricondotte a questa
            altro = Vista.comune().alias({int(filtri["con"])}) if filtri.get("con") else None
        except ValueError:
            return qs.none()
        if altro is None:
            qs = qs.filter(Q(subject_id__in=uno) | Q(obj_id__in=uno))
        else:
            qs = qs.filter(Q(subject_id__in=uno, obj_id__in=altro) | Q(subject_id__in=altro, obj_id__in=uno))
    if o := filtri.get("origine"):
        provs = [k for k, v in ORIGINE.items() if v == o]
        qs = qs.filter(provenance__in=provs)
    return qs
