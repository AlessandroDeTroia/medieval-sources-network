"""API della chiave di Textor (REQ-CON-12) e delle proposte verso Textor (REQ-CON-11, REQ-CON-13): solo per gli
amministratori.

``GET`` dice se la chiave c'è, con l'indizio, chi l'ha salvata e l'ultima verifica; ``POST`` la salva cifrata (o la
sostituisce); ``DELETE`` la toglie; ``POST …/verifica/`` la prova su Textor. Nessuna risposta contiene la chiave,
nemmeno per gli amministratori: si tratta come una password.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from collections import Counter

from django.db.models import Count
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.notifications.models import Attivita
from apps.sources import chiavi, textor_proposte, verso_textor
from apps.sources.models import InvioTextor, Segment, VoceTextor
from rfm.errori import LAVORO_FALLITO, DatiNonValidi, messaggio

SERVIZIO = textor_proposte.SERVIZIO
LAVORO_RIFERIMENTI = "apps.sources.tasks.aggiorna_riferimenti_dei_passi"


@sensitive_post_parameters("chiave")
@sensitive_variables("chiave")
@api_view(["GET", "POST", "DELETE"])
@permission_classes([permissions.IsAdminUser])
def textor_chiave(request):
    if request.method == "GET":
        return Response(chiavi.stato(SERVIZIO))
    if request.method == "DELETE":
        chiavi.rimuovi(SERVIZIO)
        return Response(chiavi.stato(SERVIZIO))
    chiave = request.data.get("chiave") if hasattr(request.data, "get") else None
    if not isinstance(chiave, str):
        return Response({"detail": "Manca la chiave."}, status=400)
    try:
        _, avvisi = chiavi.salva(SERVIZIO, chiave, request.user)
    except chiavi.ChiaveNonValida as e:
        return Response({"detail": messaggio(e)}, status=400)
    return Response({**chiavi.stato(SERVIZIO), "avvisi": avvisi})


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def textor_verifica(request):
    try:
        return Response(textor_proposte.verifica())
    except textor_proposte.SenzaChiave as e:
        return Response({"detail": messaggio(e)}, status=404)


# ------------------------------------------------------------------ proposte verso Textor (REQ-CON-11, REQ-CON-13)
def _filtri(q) -> dict:
    origini = [o for o in str(q.get("origine") or "").split(",") if o]
    sconosciute = [o for o in origini if o not in verso_textor.ORIGINI]
    if sconosciute:
        raise DatiNonValidi(f"origine: {', '.join(verso_textor.ORIGINI)}")
    fonte = q.get("fonte")
    try:
        fonte = int(fonte) if fonte not in (None, "") else None
    except (TypeError, ValueError) as exc:
        raise DatiNonValidi("«fonte» vuole un numero") from exc
    return {"origini": origini or None, "fonte": fonte, "testo": str(q.get("q") or "")[:200]}


def _candidate(ctx, f: dict):
    return verso_textor.filtra(verso_textor.elenca(ctx, f["origini"], f["fonte"]), f["testo"])


def _passo(c) -> dict | None:
    m = c.menzione
    seg, a, b = ((m.segment, m.start, m.end) if m else
                 (c.dati["data"].segmento, c.dati["data"].start, c.dati["data"].end) if "data" in c.dati else (None, 0, 0))
    if seg is None:
        return None
    t = seg.text
    i, j = max(0, a - 90), min(len(t), b + 90)
    return {"prima": ("…" if i else "") + t[i:a], "tratto": t[a:b], "dopo": t[b:j] + ("…" if j < len(t) else ""),
            "riferimento": seg.riferimento.get("ref", ""), "documento": seg.document_id}


def _riga(ctx, c, costruisci: bool = True) -> dict:
    out = {"chiave": c.chiave, "origine": c.origine, "descrizione": c.descrizione, "edizione": c.edizione,
           "fonte": {"id": c.fonte.pk, "titolo": c.fonte.title, "slug": c.fonte.slug}, "versione": c.versione.pk,
           "passo": _passo(c), "tipo": None, "voce": None, "motivo": ""}
    if costruisci:
        try:
            voce, _ = verso_textor.costruisci(ctx, c)
            out.update(tipo=voce["type"], voce=voce)
        except verso_textor.Escluso as exc:
            out["motivo"] = messaggio(exc)
    return out


def _scelti(ctx, d) -> list:
    if d.get("filtri") is not None:
        if not isinstance(d["filtri"], dict):
            raise DatiNonValidi("«filtri» vuole un oggetto, come i parametri dell'elenco")
        return _candidate(ctx, _filtri(d["filtri"]))
    voci = d.get("voci")
    if not isinstance(voci, list) or not voci or not all(isinstance(v, str) for v in voci):
        raise DatiNonValidi("scegli che cosa inviare: «voci» (un elenco di chiavi) o «filtri»")
    per = {c.chiave: c for c in verso_textor.elenca(ctx)}
    mancano = [v for v in voci if v not in per]
    if mancano:
        raise DatiNonValidi(f"non più da inviare (già inviate o cambiate): {', '.join(mancano[:5])}")
    return [per[v] for v in dict.fromkeys(voci)]


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def textor_candidate(request):
    """Che cosa si può proporre a Textor e non è ancora stato inviato: ``origine`` (citazione, menzione, data, unione,
    wikidata, anche più d'una), ``fonte``, ``q``; ``inizio`` e ``quante`` (al più 100). Per la pagina, la voce che
    partirebbe o il perché non può partire."""
    try:
        f = _filtri(request.query_params)
        inizio = max(0, int(request.query_params.get("inizio") or 0))
        quante = min(100, max(1, int(request.query_params.get("quante") or 30)))
    except ValueError as exc:
        return Response({"detail": messaggio(exc)}, status=400)
    ctx = verso_textor.Contesto()
    tutte = _candidate(ctx, {**f, "origini": None})
    per_origine = Counter(c.origine for c in tutte)
    scelte = [c for c in tutte if not f["origini"] or c.origine in f["origini"]]
    fonti = Counter((c.fonte.pk, c.fonte.title, c.edizione) for c in tutte)
    return Response({
        "totale": len(scelte), "inizio": inizio, "quante": quante,
        "per_origine": {o: per_origine.get(o, 0) for o in verso_textor.ORIGINI},
        "origini": verso_textor.ORIGINI,
        "fonti": [{"id": i, "titolo": t, "edizione": e, "candidate": n} for (i, t, e), n in sorted(fonti.items(), key=lambda x: x[0][1])],
        "fonti_textor": len(ctx.versioni), "chiave": chiavi.stato(SERVIZIO)["configurata"],
        "risultati": [_riga(ctx, c) for c in scelte[inizio:inizio + quante]],
        "senza_riferimento": _senza_riferimento(ctx),
    })


def _ultimo_lavoro(slug: str) -> dict | None:
    a = (Attivita.objects.filter(compito=LAVORO_RIFERIMENTI, oggetto__in=[f"riferimenti:{slug}", "riferimenti:tutte"])
         .order_by("-creata_il").first())
    if a is None:
        return None
    return {"task": a.task_id, "stato": a.stato, "esito": a.esito,
            "il": (a.finita_il or a.iniziata_il or a.creata_il).isoformat()}


def _senza_riferimento(ctx) -> list[dict]:
    """Le versioni in uso con passi senza riferimento DTS (importate prima di REQ-CON-10): le loro marcature e date
    non possono partire finché i riferimenti non si riempiono. Con l'ultimo lavoro che ha provato a riempirli."""
    conti = {r["document__version"]: r["n"] for r in Segment.objects.filter(document__version__in=ctx.versioni, riferimento={})
             .values("document__version").annotate(n=Count("pk"))}
    return [{"fonte": {"id": v.source_id, "titolo": v.source.title, "slug": v.source.slug}, "versione": v.pk,
             "passi": conti[v.pk], "lavoro": _ultimo_lavoro(v.source.slug)}
            for v in sorted(ctx.versioni, key=lambda v: v.source.title) if conti.get(v.pk)]


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def textor_riferimenti(request):
    """Riempie in coda i riferimenti DTS dei passi (``fonte``: lo slug di una fonte di Textor in uso; senza, tutte).
    Lo stesso lavoro del comando ``riferimenti_dei_passi``; si segue nelle Attività."""
    from apps.notifications.attivita import avviata_da
    from apps.sources.tasks import aggiorna_riferimenti_dei_passi
    fonte = request.data.get("fonte") if hasattr(request.data, "get") else None
    ctx = verso_textor.Contesto()
    if fonte not in (None, "") and fonte not in {v.source.slug for v in ctx.versioni}:
        return Response({"detail": "«fonte» non è una fonte di Textor in uso"}, status=400)
    fonte = fonte or None
    oggetti = [f"riferimenti:{fonte}", "riferimenti:tutte"] if fonte else None
    in_corso = Attivita.objects.filter(compito=LAVORO_RIFERIMENTI, stato__in=[Attivita.Stato.IN_CODA, Attivita.Stato.IN_CORSO])
    if oggetti:
        in_corso = in_corso.filter(oggetto__in=oggetti)
    gia = in_corso.order_by("-creata_il").first()
    if gia is not None:
        return Response({"detail": "Lo stesso lavoro è già in coda o in corso: si segue nelle Attività.", "task": gia.task_id},
                        status=409)
    r = aggiorna_riferimenti_dei_passi.delay(fonte)
    avviata_da(r.id, request.user)
    payload = {"task": r.id}
    if r.ready():                                  # esecuzione immediata (collaudo)
        if r.failed():
            return Response({"task": r.id, "detail": str(r.result)}, status=502)
        payload["esito"] = r.get()
    return Response(payload, status=202)


def _anteprima_json(esito: dict, scelti: list) -> dict:
    per = {c.chiave: c for c in scelti}
    return {
        "impronta": esito["impronta"],
        "richieste": [{"edizione": r.edizione, "corpo": r.corpo,
                       "voci": [{"chiave": c.chiave, "origine": c.origine, "descrizione": c.descrizione,
                                 "controllo": esito["controlli"].get(c.chiave)} for c in r.candidati]}
                      for r in esito["richieste"]],
        "escluse": [{"chiave": c.chiave, "descrizione": per[c.chiave].descrizione, "motivo": m} for c, m in esito["escluse"]],
        "voci": sum(len(r.corpo["items"]) for r in esito["richieste"]),
    }


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def textor_anteprima(request):
    """Le richieste esatte che partirebbero, per edizione, con le voci escluse e il perché: ``voci`` (chiavi) o
    ``filtri``. Le marcature del primo testo si controllano sul TEI che Textor pubblica con DTS (``dts``: false per
    saltare il controllo). Nulla si invia: l'invio chiede l'``impronta`` di questa anteprima."""
    d = request.data
    ctx = verso_textor.Contesto()
    try:
        scelti = _scelti(ctx, d)
        esito = verso_textor.anteprima(ctx, scelti, dts=d.get("dts", True) is not False)
    except ValueError as exc:
        return Response({"detail": messaggio(exc)}, status=400)
    return Response({**_anteprima_json(esito, scelti), "chiave": chiavi.stato(SERVIZIO)["configurata"]})


def _invio_json(i: InvioTextor) -> dict:
    voci = list(i.voci.all())
    stato = i.risposta_stato if isinstance(i.risposta_stato, dict) else {}
    su_textor = {x["index"]: x for x in stato.get("items") or [] if isinstance(x, dict) and isinstance(x.get("index"), int)}
    return {"id": i.pk, "edizione": i.edizione, "id_esterno": i.id_esterno, "id_textor": i.id_textor, "stato": i.stato,
            "stato_nome": i.get_stato_display(), "codice_http": i.codice_http, "messaggio": i.messaggio,
            "tentativi": i.tentativi, "inviato_da": i.inviato_da.username if i.inviato_da else None,
            "creato_il": i.creato_il, "inviato_il": i.inviato_il, "stato_letto_il": i.stato_letto_il,
            "chiusa": verso_textor.chiusa(i),
            "richiesta": i.richiesta, "risposta": i.risposta,
            "esiti": dict(Counter(v.esito or "da leggere" for v in voci)),
            "voci": [{"posizione": v.posizione, "origine": v.origine, "origine_id": v.origine_id, "tipo": v.tipo,
                      "descrizione": v.descrizione, "esito": v.esito, "esito_nome": dict(VoceTextor.Esito.choices).get(v.esito, v.esito),
                      "nota_textor": v.nota_textor, "esito_il": v.esito_il,
                      "modificata": su_textor.get(v.posizione, {}).get("modified") is True,
                      "decisa_il": str(su_textor.get(v.posizione, {}).get("decided_at") or "")[:10]} for v in voci]}


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def textor_invia(request):
    """Invia ciò che l'anteprima ha mostrato: le stesse ``voci`` o gli stessi ``filtri`` e la ``conferma`` (l'impronta
    dell'anteprima). Se nel frattempo la richiesta è cambiata, non parte nulla (409)."""
    d = request.data
    ctx = verso_textor.Contesto()
    try:
        scelti = _scelti(ctx, d)
        invii = verso_textor.invia(ctx, scelti, str(d.get("conferma") or ""), request.user)
    except textor_proposte.SenzaChiave as exc:
        return Response({"detail": messaggio(exc)}, status=400)
    except chiavi.ChiaveIllegibile:
        return Response({"detail": textor_proposte.SPIEGAZIONI["illeggibile"]}, status=400)
    except verso_textor.Cambiata as exc:
        return Response({"detail": messaggio(exc)}, status=409)
    except ValueError as exc:
        return Response({"detail": messaggio(exc)}, status=400)
    return Response({"invii": [_invio_json(i) for i in invii]})


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def textor_invii(request):
    """Gli invii a Textor, dal più recente, con le voci e il loro esito."""
    qs = InvioTextor.objects.select_related("inviato_da").prefetch_related("voci")[:200]
    return Response({"risultati": [_invio_json(i) for i in qs],
                     "esiti": dict(Counter(VoceTextor.objects.values_list("esito", flat=True)))})


@api_view(["POST", "DELETE"])
@permission_classes([permissions.IsAdminUser])
def textor_invio(request, pk: int):
    """``POST`` riprova un invio che Textor non ha ricevuto (stesso identificativo); ``DELETE`` lo annulla e le sue
    voci tornano tra le candidate."""
    invio = InvioTextor.objects.filter(pk=pk).first()
    if invio is None:
        return Response({"detail": "invio inesistente"}, status=404)
    try:
        if request.method == "DELETE":
            return Response({"annullate": verso_textor.annulla(invio)})
        return Response(_invio_json(verso_textor.riprova(invio)))
    except textor_proposte.SenzaChiave as exc:
        return Response({"detail": messaggio(exc)}, status=400)
    except ValueError as exc:
        return Response({"detail": messaggio(exc)}, status=400)


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def textor_stato(request):
    """Legge subito da Textor lo stato delle proposte inviate (lo fa anche ogni notte)."""
    try:
        return Response(verso_textor.leggi_stato())
    except textor_proposte.SenzaChiave as exc:
        return Response({"detail": messaggio(exc)}, status=400)
    except chiavi.ChiaveIllegibile:
        return Response({"detail": textor_proposte.SPIEGAZIONI["illeggibile"]}, status=400)
    except OSError:
        return Response({"detail": textor_proposte.SPIEGAZIONI["irraggiungibile"]}, status=502)
    except RuntimeError as exc:
        return Response({"detail": messaggio(exc, LAVORO_FALLITO)}, status=502)
