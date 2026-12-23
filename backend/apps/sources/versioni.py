"""Versioni di una fonte: quale si usa, com'è rispetto alla precedente, se rispetta lo schema dichiarato.

- Vale l'ultima versione **ammessa** di ogni fonte: accettata o accettata con riserva. L'esito fa da cancello
  (REQ-VAL-G8): una versione nuova in quarantena non sostituisce quella in uso finché un amministratore non la
  accetta, e intanto resta «trattenuta»; una rifiutata non entra mai. Se una fonte non ha ancora nessuna versione
  ammessa (la prima importazione) vale la più recente non rifiutata: la fonte entra comunque, segnalata.
- Un amministratore può fissare una versione, con il motivo (``Source.versione_in_uso``): reti, Esplora e
  controlli del portale usano allora quella, e il pannello avvisa che ne esiste una più recente (REQ-AGG-08).
- A ogni importazione, rielaborazione e ricontrollo la versione si confronta con quella importata prima
  (``rfm.confronto``) e si valida contro gli schemi che dichiara (``rfm.schema``); i cambiamenti e i file
  non validi diventano anomalie che un amministratore decide (REQ-VAL-16, REQ-VAL-11).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import logging
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from apps.sources.models import Source, SourceVersion
from rfm import confronto as rfm_confronto
from rfm import schema as rfm_schema
from rfm.errori import DatiNonValidi

log = logging.getLogger(__name__)


# ---------------------------------------------------------------- versione in uso
AMMESSE = (SourceVersion.Outcome.ACCETTATO, SourceVersion.Outcome.RISERVA)
DA_DECIDERE = (SourceVersion.Outcome.QUARANTENA, SourceVersion.Outcome.IN_ATTESA)


def ultima(source: Source) -> SourceVersion | None:
    return SourceVersion.objects.filter(source=source).order_by("-retrieved_at", "-pk").first()


def _scegli(versioni: list[SourceVersion]) -> SourceVersion | None:
    """Dalle versioni di una fonte, dalla più vecchia alla più recente: l'ultima ammessa, altrimenti l'ultima non
    rifiutata (una fonte senza versioni ammesse entra comunque), altrimenti nessuna."""
    ammesse = [v for v in versioni if v.outcome in AMMESSE]
    if ammesse:
        return ammesse[-1]
    buone = [v for v in versioni if v.outcome != SourceVersion.Outcome.RIFIUTATO]
    return buone[-1] if buone else None


def automatica(source: Source) -> SourceVersion | None:
    """La versione che il cancello dell'esito sceglie, senza contare quella fissata a mano."""
    return _scegli(list(SourceVersion.objects.filter(source=source).order_by("retrieved_at", "pk")))


def in_uso(source: Source) -> SourceVersion | None:
    v = source.versione_in_uso
    return v if v is not None and v.source_id == source.pk else automatica(source)


def trattenute(source: Source, uso: SourceVersion | None = None) -> list[SourceVersion]:
    """Versioni più recenti di quella in uso, ferme al cancello: in quarantena o in attesa di un esito."""
    uso = uso if uso is not None else in_uso(source)
    qs = SourceVersion.objects.filter(source=source, outcome__in=DA_DECIDERE).order_by("-retrieved_at", "-pk")
    if uso is not None:
        qs = qs.filter(retrieved_at__gte=uso.retrieved_at).exclude(pk=uso.pk)
    return list(qs)


def versioni_in_uso(sources=None, anche_disattivate: bool = False) -> list[SourceVersion]:
    """La versione da usare per ogni fonte (tutte, o quelle indicate): la fissata, altrimenti quella che sceglie
    il cancello dell'esito. Le fonti disattivate non hanno versione in uso (REQ-AGG-09), salvo ``anche_disattivate``."""
    return _in_uso(SourceVersion.objects.select_related("source"), sources, anche_disattivate)


def id_in_uso() -> list[int]:
    """Gli id delle versioni in uso di tutte le fonti attive, senza leggere altro.

    Una versione porta con sé diagnosi, indicatori, metadati e confronto, anche centinaia di KB: chi vuole sapere solo
    quali contano (le schede lo chiedono a ogni richiesta) non deve rileggerli per tutte le versioni di tutte le fonti."""
    return [v.pk for v in _in_uso(SourceVersion.objects.only("pk", "source_id", "outcome", "retrieved_at"))]


def _in_uso(base, sources=None, anche_disattivate: bool = False) -> list[SourceVersion]:
    qs = base.order_by("source_id", "retrieved_at", "pk")
    if not anche_disattivate:
        qs = qs.filter(source__attiva=True)
    if sources is not None:
        qs = qs.filter(source__in=sources)
    tutte: dict[int, list[SourceVersion]] = {}
    for v in qs:
        tutte.setdefault(v.source_id, []).append(v)
    per_fonte: dict[int, SourceVersion] = {}
    for sid, vv in tutte.items():
        scelta = _scegli(vv)
        if scelta is not None:
            per_fonte[sid] = scelta
    fissate = dict(Source.objects.filter(pk__in=tutte, versione_in_uso__isnull=False)
                   .values_list("pk", "versione_in_uso"))
    if fissate:
        scelte = {v.pk: v for v in base.filter(pk__in=fissate.values())}
        for sid, vid in fissate.items():
            if vid in scelte and scelte[vid].source_id == sid:
                per_fonte[sid] = scelte[vid]
    return list(per_fonte.values())


def fissa(source: Source, version: SourceVersion | None, motivo: str, user=None) -> Source:
    """Fissa una versione (con motivo obbligatorio se non è l'ultima) o torna all'ultima con ``None``."""
    if version is not None and version.source_id != source.pk:
        raise DatiNonValidi("la versione non appartiene a questa fonte")
    if version is not None and version == automatica(source):
        version = None                               # scegliere quella della regola equivale a seguirla
    if version is not None and not (motivo or "").strip():
        raise DatiNonValidi("serve il motivo per usare una versione diversa dall'ultima")
    from apps.sources.conservazione import segue_la_versione_in_uso
    with segue_la_versione_in_uso([source]):         # le decisioni già prese passano alla versione che si userà
        source.versione_in_uso = version
        source.versione_motivo = (motivo or "").strip() if version else ""
        source.versione_scelta_da = user if getattr(user, "is_authenticated", False) else None
        source.versione_scelta_il = timezone.now()
        source.save(update_fields=["versione_in_uso", "versione_motivo", "versione_scelta_da", "versione_scelta_il"])
    return source


def attiva(source: Source, accesa: bool, motivo: str, user=None, avvisa: bool = True) -> Source:
    """Disattiva (con il motivo) o riattiva una fonte (REQ-AGG-09). Disattivata, la fonte resta con le sue versioni ma
    non conta da nessuna parte e non si aggiorna di notte; riattivata, torna com'era."""
    if not accesa and not (motivo or "").strip():
        raise DatiNonValidi("serve il motivo per disattivare una fonte")
    source.attiva = accesa
    source.disattivata_motivo = "" if accesa else motivo.strip()
    source.disattivata_da = None if accesa or not getattr(user, "is_authenticated", False) else user
    source.disattivata_il = None if accesa else timezone.now()
    source.save(update_fields=["attiva", "disattivata_motivo", "disattivata_da", "disattivata_il"])
    if not avvisa:                               # un gruppo intero: una notifica sola, da chi chiama
        return source
    from apps.notifications.servizi import ad_amministratori
    chi = user.get_username() if getattr(user, "is_authenticated", False) else "il sistema"
    ad_amministratori("versione", f"{'Riattivata' if accesa else 'Disattivata'} «{source.title}»",
                      testo=f"{chi}: {motivo.strip()}" if motivo.strip() else chi,
                      collegamento=f"/amministrazione?scheda=edizioni&fonte={source.pk}", escludi=user)
    return source


def stato(source: Source) -> dict:
    """Per il pannello: tutte le versioni, quale è in uso e perché."""
    versioni = list(SourceVersion.objects.filter(source=source).order_by("-retrieved_at", "-pk"))
    usata = in_uso(source)
    return {
        "fonte": source.pk, "titolo": source.title, "slug": source.slug, "portale": source.portal,
        "in_uso": usata.pk if usata else None, "ultima": versioni[0].pk if versioni else None,
        "fissata": source.versione_in_uso_id is not None and usata is not None and usata.pk != versioni[0].pk,
        "motivo": source.versione_motivo, "scelta_il": source.versione_scelta_il,
        "attiva": source.attiva, "disattivata_motivo": source.disattivata_motivo, "disattivata_il": source.disattivata_il,
        "disattivata_da": source.disattivata_da.get_username() if source.disattivata_da else None,
        "scelta_da": source.versione_scelta_da.get_username() if source.versione_scelta_da else None,
        "versioni": [{"id": v.pk, "etichetta": v.label or v.sha256[:12], "importata": v.retrieved_at,
                      "esito": v.outcome, "conformita_schema": (v.indicators or {}).get("conformita_schema"),
                      "confronto": riassunto(v.confronto)} for v in versioni],
    }


# ---------------------------------------------------------------- confronto e schema
def precedente(version: SourceVersion) -> SourceVersion | None:
    """La versione della stessa fonte importata subito prima (per una nuova versione: l'ultima esistente)."""
    qs = SourceVersion.objects.filter(source=version.source)
    if version.pk:
        qs = qs.exclude(pk=version.pk)
        if version.retrieved_at:
            qs = qs.filter(retrieved_at__lte=version.retrieved_at)
    return qs.order_by("-retrieved_at", "-pk").first()


def cartella_schemi() -> Path:
    return Path(settings.SOURCE_STORE) / "_schemi"


def verifica_schema(stored: Path) -> dict:
    try:
        return rfm_schema.verifica(stored, rfm_schema.Schemi(cartella=cartella_schemi()))
    except Exception as exc:                          # file non leggibile: si registra, non si blocca
        log.warning("schema di %s non verificato", stored, exc_info=exc)
        return {"errore": f"file non verificabile ({type(exc).__name__})", "conformita": None}


def confronta(version: SourceVersion, corpus, connector) -> dict:
    prima = precedente(version)
    if prima is None:
        return {}
    base = {"precedente": prima.pk, "precedente_etichetta": prima.label or prima.sha256[:12]}
    try:
        vecchio = connector.load(prima.stored_path, prima.source.slug)
    except Exception as exc:
        log.warning("versione precedente %s non leggibile", prima.pk, exc_info=exc)
        return {**base, "errore": f"la versione precedente non si legge più ({type(exc).__name__})"}
    return {**base, **rfm_confronto.confronta(vecchio, corpus)}


def prepara(version: SourceVersion, corpus, connector, stored: Path) -> tuple[dict, dict]:
    """Schema e confronto della versione; aggiunge le segnalazioni al corpus prima della validazione."""
    schema = verifica_schema(stored)
    conf = confronta(version, corpus, connector)
    corpus.issues = list(corpus.issues) + rfm_schema.segnalazioni(schema) + rfm_confronto.segnalazioni(
        conf, conf.get("precedente_etichetta", ""))
    return schema, conf


def regressioni_indicatori(version: SourceVersion, indicatori: dict, soglie: list[dict], validator, conf: dict,
                           parametri: dict | None = None) -> None:
    """Indicatori peggiorati rispetto alla versione precedente: nel confronto e tra le anomalie."""
    prima = SourceVersion.objects.filter(pk=conf.get("precedente")).first() if conf else None
    if prima is None:
        return
    righe = rfm_confronto.regressioni_indicatori(prima.indicators, indicatori, soglie, parametri)
    conf["indicatori"] = righe
    for s in rfm_confronto.segnalazioni_indicatori(righe, conf.get("precedente_etichetta", "")):
        validator._add(s["level"], s["rule"], s["target"], s["message"], **s["evidence"])


def riassunto(conf: dict) -> dict | None:
    """Poche cifre per gli elenchi: che cosa cambia rispetto alla precedente."""
    if not conf:
        return None
    if "errore" in conf:
        return {"precedente": conf.get("precedente_etichetta"), "errore": conf["errore"]}
    m, s, d = conf["menzioni"], conf["segmenti"], conf["documenti"]
    return {"precedente": conf.get("precedente_etichetta"), "stesso_testo": conf["stesso_testo"],
            "documenti_rimossi": len(d["rimossi"]), "documenti_aggiunti": len(d["aggiunti"]),
            "segmenti_cambiati": s["testo_cambiato"], "segmenti_rimossi": s["rimossi"], "segmenti_aggiunti": s["aggiunti"],
            "menzioni_rimosse": m["rimosse"], "menzioni_aggiunte": m["aggiunte"], "cambio_tipo": m["cambio_tipo"],
            "cambio_voce": m["cambio_entita"], "identificativi_persi": len(conf["entita"]["identificativi_persi"]),
            "indicatori_peggiorati": len(conf.get("indicatori", []))}
