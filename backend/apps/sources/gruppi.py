"""Fonti in elenco, gruppi di fonti e nomi scelti (REQ-UI-27).

La pagina «Fonti e corpus» mostra a tutti un elenco delle fonti, raccolte per gruppo, con le informazioni generali
(portale, tipo, curatori, licenza, periodo, versione in uso, quanto contiene) e lo stato della revisione della
versione in uso (anomalie riviste e da rivedere, segnalazioni, esito). Il riepilogo prima dei dettagli segue
Shneiderman 1996 (doi:10.1109/VL.1996.545307); i gruppi di più volumi riducono la lista a ciò che lo storico
riconosce come una sola opera, come le collezioni di Pasin, Bradley 2015 (doi:10.1093/llc/fqt037).

Un amministratore:
- raccoglie più fonti in un gruppo (es. i Registri della cancelleria angioina), con l'ordine dei volumi;
- sceglie un nome diverso da quello del portale e lo riporta al predefinito quando vuole: ogni scelta si può
  annullare (Nielsen, Molich 1990, doi:10.1145/97243.97281, «controllo e libertà dell'utente»).

Il gruppo non è un corpus: non porta date e non entra nella datazione ereditata.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.text import slugify

from apps.factoids.models import Mention
from apps.quality.models import Anomaly
from apps.sources.models import Document, Edizione, GruppoFonti, Source, SourceVersion
from apps.sources.versioni import versioni_in_uso
from rfm.errori import DatiNonValidi


def _chi(user):
    return user if getattr(user, "is_authenticated", False) else None


# ---------------------------------------------------------------- nome
def nome_predefinito(source: Source) -> str:
    """Il titolo dato dal portale: quello del catalogo, se l'edizione c'è, altrimenti quello registrato all'importazione."""
    ed = Edizione.objects.filter(fonte=source).exclude(titolo="").first()
    return (ed.titolo if ed else source.titolo_portale) or source.title


def rinomina(source: Source, nome: str, user=None) -> Source:
    """Sceglie un nome (``nome`` non vuoto) o torna a quello del portale (``nome`` vuoto)."""
    nome = (nome or "").strip()
    if len(nome) > 300:
        raise DatiNonValidi("il nome può avere al massimo 300 caratteri")
    predefinito = nome_predefinito(source)
    source.titolo_portale = predefinito
    if not nome or nome == predefinito:
        source.title, source.nome_scelto = predefinito, False
        source.nome_scelto_da = source.nome_scelto_il = None
    else:
        source.title, source.nome_scelto = nome, True
        source.nome_scelto_da, source.nome_scelto_il = _chi(user), timezone.now()
    source.save(update_fields=["title", "titolo_portale", "nome_scelto", "nome_scelto_da", "nome_scelto_il"])
    return source


def segui_portale(source: Source, titolo: str) -> None:
    """Il portale ha cambiato il titolo: lo si registra, e lo si mostra solo se il nome non è stato scelto."""
    campi = ["titolo_portale"]
    source.titolo_portale = titolo[:300]
    if not source.nome_scelto:
        source.title = titolo[:300]
        campi.append("title")
    source.save(update_fields=campi)


# ---------------------------------------------------------------- gruppi
def _slug_libero(nome: str, escludi: int | None = None) -> str:
    base = slugify(nome)[:45] or "gruppo"
    slug, n = base, 2
    while GruppoFonti.objects.filter(slug=slug).exclude(pk=escludi).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


def _metti(gruppo: GruppoFonti | None, fonti: list[int], ordine: dict | None = None) -> None:
    for i, fid in enumerate(fonti, start=1):
        Source.objects.filter(pk=fid).update(gruppo=gruppo, ordine_nel_gruppo=(ordine or {}).get(fid, i) if gruppo else None)


@transaction.atomic
def salva_gruppo(nome: str, descrizione: str = "", fonti: list[int] | None = None, gruppo: GruppoFonti | None = None,
                 user=None) -> GruppoFonti:
    """Crea o modifica un gruppo. ``fonti``, se dato, è l'elenco completo e ordinato: chi ne esce torna senza gruppo,
    chi entra lascia il gruppo in cui era (una fonte sta in un solo gruppo)."""
    nome = (nome or "").strip()
    if not nome:
        raise DatiNonValidi("serve il nome del gruppo")
    if fonti is not None:
        fonti = [int(f) for f in dict.fromkeys(fonti)]
        trovate = set(Source.objects.filter(pk__in=fonti).values_list("pk", flat=True))
        if len(trovate) != len(fonti):
            raise DatiNonValidi("una o più fonti non esistono")
    if gruppo is None:
        gruppo = GruppoFonti.objects.create(slug=_slug_libero(nome), nome=nome, descrizione=(descrizione or "").strip(),
                                            creato_da=_chi(user))
    else:
        gruppo.nome, gruppo.descrizione = nome, (descrizione or "").strip()
        gruppo.save(update_fields=["nome", "descrizione"])
    if fonti is not None:
        Source.objects.filter(gruppo=gruppo).exclude(pk__in=fonti).update(gruppo=None, ordine_nel_gruppo=None)
        _metti(gruppo, fonti)
    return gruppo


def sposta(source: Source, gruppo: GruppoFonti | None) -> Source:
    """Mette una fonte in un gruppo, in fondo, o la toglie dal suo (``gruppo`` vuoto)."""
    if gruppo is not None and source.gruppo_id != gruppo.pk:
        ultimo = max((o or 0 for o in gruppo.fonti.values_list("ordine_nel_gruppo", flat=True)), default=0)
        source.gruppo, source.ordine_nel_gruppo = gruppo, ultimo + 1
    elif gruppo is None:
        source.gruppo, source.ordine_nel_gruppo = None, None
    source.save(update_fields=["gruppo", "ordine_nel_gruppo"])
    return source


def sciogli_gruppo(gruppo: GruppoFonti) -> None:
    """Toglie il gruppo; le fonti restano tutte, senza gruppo."""
    Source.objects.filter(gruppo=gruppo).update(ordine_nel_gruppo=None)
    gruppo.delete()


def proposte_di_gruppo() -> list[dict]:
    """Gruppi suggeriti dal catalogo del portale: edizioni importate dello stesso gruppo di catalogo ancora senza gruppo
    qui (es. «I Registri, un archivio per volume»). Solo una proposta: il gruppo lo crea un amministratore."""
    righe = (Edizione.objects.filter(fonte__isnull=False, fonte__gruppo__isnull=True).exclude(gruppo="")
             .values("portale", "gruppo").annotate(n=Count("fonte", distinct=True)).filter(n__gte=2).order_by("-n"))
    out = []
    for r in righe:
        fonti = list(Source.objects.filter(edizioni__portale=r["portale"], edizioni__gruppo=r["gruppo"], gruppo__isnull=True)
                     .distinct().order_by("title").values_list("pk", flat=True))
        out.append({"portale": r["portale"], "gruppo_catalogo": r["gruppo"], "fonti": fonti})
    return out


# ---------------------------------------------------------------- elenco per tutti
def panoramica() -> dict:
    """Le fonti con informazioni generali e stato della revisione della versione in uso, e i gruppi."""
    fonti = list(Source.objects.select_related("gruppo", "versione_in_uso").prefetch_related("corpora")
                 .order_by("title"))
    usate = {v.source_id: v for v in versioni_in_uso(anche_disattivate=True)}
    vids = [v.pk for v in usate.values()]
    da_rivedere = Q(active=True, decision_status=Anomaly.DecisionStatus.AUTO)
    anomalie = {r["version"]: r for r in Anomaly.objects.filter(version__in=vids).values("version").annotate(
        totale=Count("pk", filter=Q(active=True)),
        riviste=Count("pk", filter=Q(active=True) & ~Q(decision_status=Anomaly.DecisionStatus.AUTO)),
        da_rivedere=Count("pk", filter=da_rivedere),
        alta=Count("pk", filter=da_rivedere & Q(severity="alta")),
        media=Count("pk", filter=da_rivedere & Q(severity="media")),
        bassa=Count("pk", filter=da_rivedere & Q(severity="bassa")),
        segnalate=Count("pk", distinct=True, filter=da_rivedere & Q(segnalazioni__isnull=False)))}
    documenti = dict(Document.objects.filter(version__in=vids).values_list("version").annotate(n=Count("pk")))
    men = {r["segment__document__version"]: r for r in Mention.objects.filter(segment__document__version__in=vids)
           .values("segment__document__version").annotate(
               menzioni=Count("pk"), persone=Count("entity", distinct=True, filter=Q(entity__kind="person")),
               luoghi=Count("entity", distinct=True, filter=Q(entity__kind="place")))}
    versioni = dict(SourceVersion.objects.values_list("source").annotate(n=Count("pk")))
    vuoto = {"totale": 0, "riviste": 0, "da_rivedere": 0, "alta": 0, "media": 0, "bassa": 0, "segnalate": 0}
    from config.pubblico import licenza, testo_aperto
    righe = []
    for s in fonti:
        v = usate.get(s.pk)
        a = {k: anomalie.get(v.pk, {}).get(k, 0) for k in vuoto} if v else dict(vuoto)
        m = men.get(v.pk, {}) if v else {}
        righe.append({
            "id": s.pk, "slug": s.slug, "nome": s.title, "titolo_portale": s.titolo_portale or s.title,
            "nome_scelto": s.nome_scelto, "portale": s.portal, "indirizzo": s.portal_url, "tipo": s.kind,
            "curatori": s.editor, "licenza": licenza(v) if v else s.licence, "testo_aperto": bool(v and testo_aperto(v)),
            "corpus": [c.name for c in s.corpora.all()],
            "copertura": [s.copertura_da, s.copertura_a], "redazione": [s.redazione_da, s.redazione_a],
            "datazione": {"copertura": s.copertura_origine, "redazione": s.redazione_origine,
                          "redazione_certezza": s.redazione_cert, "nota": s.datazione_nota},
            "gruppo": s.gruppo_id, "ordine": s.ordine_nel_gruppo,
            "attiva": s.attiva, "disattivata_motivo": s.disattivata_motivo,
            "versioni": versioni.get(s.pk, 0),
            "in_uso": ({"id": v.pk, "etichetta": v.label or v.sha256[:12], "importata": v.retrieved_at, "esito": v.outcome,
                        "fissata": s.versione_in_uso_id == v.pk} if v else None),
            "contenuto": {"documenti": documenti.get(v.pk, 0) if v else 0, "menzioni": m.get("menzioni", 0),
                          "persone": m.get("persone", 0), "luoghi": m.get("luoghi", 0)},
            "revisione": a,
        })
    return {"fonti": righe, "gruppi": gruppi_di()}


def gruppi_di(ids=None) -> list[dict]:
    """I gruppi in ordine di nome: tutti, o quelli indicati."""
    qs = GruppoFonti.objects.order_by("nome")
    return [{"id": g.pk, "slug": g.slug, "nome": g.nome, "descrizione": g.descrizione}
            for g in (qs if ids is None else qs.filter(pk__in=ids))]
