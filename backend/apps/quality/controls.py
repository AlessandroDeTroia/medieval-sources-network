"""Controlli rieseguibili: dopo l'importazione, su richiesta e a intervalli regolari.

Ogni esecuzione è registrata (``ValidationRun``) con la politica usata. Le anomalie trovate si
confrontano con quelle già registrate tramite una chiave stabile (regola e oggetto):

- un'anomalia già nota resta la stessa, con la sua decisione, e se ne aggiorna il messaggio;
- un'anomalia nuova entra con la decisione predefinita della politica, «automatica, non rivista»;
- un'anomalia che il controllo non rileva più si chiude come «non più rilevata»: resta nello
  storico, e la decisione dello studioso, se c'è, non si tocca.

Così i controlli si possono ripetere quando cambiano le regole, la politica o i dati del portale,
senza perdere il lavoro di revisione (documento dei requisiti, «Gestione delle anomalie»).

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.quality.models import Anomaly, ValidationRun
from apps.sources.models import SourceVersion
from rfm.validation import Validator

#: ciò che una decisione scrive tra le prove dell'anomalia, da tenere quando un controllo le aggiorna
PROVE_DELLA_DECISIONE = ("stato_precedente", "unione", "divisione", "decisa_prima")
#: quante anomalie si confrontano e si scrivono insieme
BLOCCO = 1000


@dataclass
class Finding:
    """Un'anomalia trovata da un controllo, prima del confronto con quelle registrate."""
    rule: str
    level: str
    target: str
    message: str
    severity: str = ""
    decision: str = ""
    evidence: dict = field(default_factory=dict)
    code: str = ""
    tiene_fuori: bool = False

    @property
    def key(self) -> str:
        return Anomaly.make_key(self.rule, self.target)


def policy_path() -> Path:
    return Path(settings.RFM_CONFIG_DIR) / "policy.json"


def load_policy() -> dict:
    return json.loads(policy_path().read_text(encoding="utf-8"))


def policy_sha256() -> str:
    return hashlib.sha256(policy_path().read_bytes()).hexdigest()


def apply_policy(f: Finding, policy: dict) -> Finding:
    rule = policy["rules"].get(f.rule, Validator.FALLBACK)
    f.severity = f.severity or rule["severity"]
    f.decision = f.decision or rule["decision"]
    return f


@transaction.atomic
def sync(version: SourceVersion | None, findings: Iterable[Finding], run: ValidationRun) -> dict:
    """Confronta le anomalie trovate con quelle registrate per la stessa versione (o per il portale).

    Si procede a blocchi: di quelle registrate si tiene in memoria solo la chiave, perché sull'intera base sono decine
    di migliaia e ognuna porta le sue prove."""
    policy = load_policy()
    note: dict[str, int] = {}                          # chiave → anomalia registrata
    attive: set[int] = set()
    for pk, key, active in (Anomaly.objects.filter(version=version).order_by("pk")
                            .values_list("pk", "key", "active").iterator(chunk_size=5000)):
        note[key] = pk
        if active:
            attive.add(pk)
    # se una chiave è registrata due volte conta l'ultima; l'altra resta com'è
    attive.intersection_update(note.values())
    now = timezone.now()
    stats = Counter()
    per_rule: Counter = Counter()
    seen: set[str] = set()
    gravi = 0
    trovate = enumerate(findings, start=1)
    while blocco := list(islice(trovate, BLOCCO)):
        da_vedere: list[tuple[int, Finding]] = []
        for i, f in blocco:
            if f.key in seen:                          # la stessa anomalia due volte nello stesso controllo
                continue
            seen.add(f.key)
            apply_policy(f, policy)
            per_rule[f.rule] += 1
            da_vedere.append((i, f))
        existing = Anomaly.objects.in_bulk([note[f.key] for _i, f in da_vedere if f.key in note])
        new: list[Anomaly] = []
        cambiate: list[Anomaly] = []
        uguali: list[int] = []
        for i, f in da_vedere:
            a = existing.get(note.get(f.key))
            if a is None:
                new.append(Anomaly(version=version, code=f.code or f"A{i:04d}", key=f.key, level=f.level, rule=f.rule,
                                   severity=f.severity, target=f.target, message=f.message, evidence=f.evidence,
                                   decision=f.decision, tiene_fuori=f.tiene_fuori, first_run=run, last_run=run))
                stats["nuove"] += 1
                gravi += f.severity == "alta"
                continue
            attive.discard(a.pk)
            if not a.active:
                stats["riapparse"] += 1
            stats["ancora_presenti"] += 1
            # ciò che serve ad annullare una decisione resta; una decisione che tiene fuori il dato non si scorda
            prove = {**f.evidence, **{k: a.evidence[k] for k in PROVE_DELLA_DECISIONE if k in (a.evidence or {})}}
            fuori = f.tiene_fuori or (a.tiene_fuori and a.decision_status == Anomaly.DecisionStatus.REVIEWED)
            if (a.level, a.severity, a.message, a.evidence, a.active, a.resolved_at, a.tiene_fuori) == (
                    f.level, f.severity, f.message, prove, True, None, fuori):
                uguali.append(a.pk)                    # nulla da riscrivere: solo l'ultimo controllo che l'ha vista
                continue
            a.level, a.severity, a.message, a.evidence = f.level, f.severity, f.message, prove
            a.tiene_fuori = fuori
            a.active, a.resolved_at, a.last_run = True, None, run
            cambiate.append(a)
        # in blocco: le anomalie ancora presenti sono migliaia, una scrittura ciascuna era il collo di bottiglia
        Anomaly.objects.bulk_update(cambiate, ["level", "severity", "message", "evidence", "active", "resolved_at",
                                               "last_run", "tiene_fuori"], batch_size=500)
        Anomaly.objects.filter(pk__in=uguali).update(last_run=run)
        Anomaly.objects.bulk_create(new)
    gone = sorted(attive)                              # quelle rimaste non le ha più trovate nessuna regola
    for k in range(0, len(gone), 5000):
        Anomaly.objects.filter(pk__in=gone[k:k + 5000]).update(active=False, resolved_at=now, last_run=run)
    stats["non_piu_rilevate"] = len(gone)
    result = {"nuove": stats["nuove"], "ancora_presenti": stats["ancora_presenti"],
              "riapparse": stats["riapparse"], "non_piu_rilevate": stats["non_piu_rilevate"],
              "totale": len(seen), "per_regola": dict(sorted(per_rule.items()))}
    run.stats = result
    run.finished_at = timezone.now()
    run.save(update_fields=["stats", "finished_at"])
    if gravi:
        from apps.notifications.models import Notifica
        from apps.notifications.servizi import ad_amministratori
        dove = f"«{version.source.title}»" if version is not None else "l'intera base"
        ad_amministratori(Notifica.Tipo.ANOMALIE, f"{gravi} {'anomalia grave nuova' if gravi == 1 else 'anomalie gravi nuove'} in {dove}",
                          collegamento=f"/revisione?versione={version.pk}&gravita=alta" if version is not None else "/revisione?gravita=alta",
                          chiave=f"controllo:{run.pk}", esito=Notifica.Esito.ERRORE)
    return result


def start_run(scope: str, trigger: str, version: SourceVersion | None = None, user=None) -> ValidationRun:
    return ValidationRun.objects.create(scope=scope, version=version, trigger=trigger,
                                        requested_by=user if getattr(user, "is_authenticated", False) else None,
                                        policy_sha256=policy_sha256())


def findings_from_validator(validator: Validator) -> list[Finding]:
    return [Finding(rule=a.rule, level=a.level, target=a.target, message=a.message, severity=a.severity,
                    decision=a.decision, evidence=a.evidence, code=a.id, tiene_fuori=a.tiene_fuori) for a in validator.anomalies]


def revalidate_version(version: SourceVersion, trigger: str = ValidationRun.Trigger.REQUEST, user=None) -> ValidationRun:
    """Riesegue le regole dell'edizione e dei dati estratti sul file conservato della versione.

    Le decisioni già prese restano: questo controllo aggiorna solo l'elenco delle anomalie. Se il file
    non si legge più, l'esecuzione registra l'errore e le anomalie restano come erano.
    """
    run = start_run(ValidationRun.Scope.VERSION, trigger, version, user)
    try:
        from apps.sources.opzioni import connettore
        connector = connettore(version.source.connector)
        corpus = connector.load(version.stored_path, version.source.slug)
        corpus.meta.update({k: v for k, v in version.meta.items() if k not in corpus.meta})
        from apps.sources import versioni
        schema, conf = versioni.prepara(version, corpus, connector, version.stored_path)
        validator = Validator(policy_path()).run(corpus)
        # gli indicatori della versione non si ricalcolano qui: si confrontano quelli registrati all'importazione
        from apps.sources.services import current_thresholds
        versioni.regressioni_indicatori(version, version.indicators, current_thresholds(
            list(version.source.corpora.values_list("id", flat=True))), validator, conf,
            validator.policy.get("parametri", {}).get("confronto_versioni"))
        version.schema, version.confronto = schema, conf
        version.save(update_fields=["schema", "confronto"])
    except Exception as exc:                            # file assente o non leggibile: si registra, non si blocca
        run.error = f"{type(exc).__name__}: {exc}"
        run.finished_at = timezone.now()
        run.save(update_fields=["error", "finished_at"])
        return run
    sync(version, findings_from_validator(validator), run)
    return run


def validate_portal(trigger: str = ValidationRun.Trigger.REQUEST, user=None) -> ValidationRun:
    """Controlli sull'intera base di dati e sulle reti (livello 5 della validazione)."""
    from apps.quality.portal import portal_findings
    run = start_run(ValidationRun.Scope.PORTAL, trigger, None, user)
    sync(None, portal_findings(load_policy()), run)
    return run


def esegui(trigger: str = ValidationRun.Trigger.REQUEST, user=None, versions: bool = True,
           portal: bool = True) -> Iterator[ValidationRun]:
    """Tutti i controlli, uno alla volta: la versione in uso di ciascuna fonte (l'ultima, o quella fissata), poi
    l'intera base. Le versioni si leggono una per una, perché ognuna porta diagnosi e metadati anche di centinaia di KB."""
    if versions:
        from apps.sources.versioni import id_in_uso
        for pk in id_in_uso():
            version = SourceVersion.objects.select_related("source").filter(pk=pk).first()
            if version is None:                        # eliminata mentre si controllavano le altre
                continue
            run = revalidate_version(version, trigger, user)
            run._state.fields_cache.pop("version", None)    # chi raccoglie le esecuzioni non trattiene le versioni
            del version
            yield run
    if portal:
        yield validate_portal(trigger, user)


def run_all(trigger: str = ValidationRun.Trigger.REQUEST, user=None, versions: bool = True,
            portal: bool = True) -> list[ValidationRun]:
    return list(esegui(trigger, user, versions, portal))
