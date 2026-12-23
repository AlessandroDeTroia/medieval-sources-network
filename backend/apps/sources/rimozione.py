"""Scollegare o eliminare edizioni, una alla volta o un gruppo intero (REQ-AGG-10).

Due strade, da scegliere sapendo che cosa comportano:

- **scollegare** (disattivare, REQ-AGG-09): la fonte resta con tutte le versioni e le schede, ma non conta più da
  nessuna parte e non si aggiorna di notte; si ricollega quando si vuole, com'era. Per un gruppo, una volta sola per
  tutte le sue fonti;
- **eliminare**: spariscono le versioni con documenti, frasi, menzioni, affermazioni e anomalie, e le schede che
  restano senza menzioni. Restano invece le schede su cui qualcuno ha lavorato (decisioni, proposte, dati esterni,
  regole, schede unite a esse) e l'edizione nel catalogo, che non si segue più e si può reimportare.

:func:`riepilogo` dice prima, con i numeri, che cosa cambierebbe; l'eliminazione chiede di scrivere il nome per
conferma ed è un lavoro in coda, che compare tra le Attività in corso.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from django.db import transaction
from django.db.models import Q

from apps.factoids.models import Factoid, Mention
from apps.prosopography.models import DatoEsterno, Entity, Proposta
from apps.prosopography.models import DecisionePersonale as Decisione
from apps.sources.models import Document, Edizione, GruppoFonti, Segment, Source, SourceVersion
from rfm.errori import DatiNonValidi


class ConfermaMancante(DatiNonValidi):
    pass


def _schede_di(fonti: list[int]) -> set[int]:
    return set(Mention.objects.filter(segment__document__version__source_id__in=fonti)
               .values_list("entity_id", flat=True).distinct())


def _protette(ids: set[int]) -> set[int]:
    """Schede su cui qualcuno ha lavorato: non si eliminano anche se restano senza menzioni."""
    from apps.quality.models import MappingRule
    from apps.prosopography.models import Membership
    if not ids:
        return set()
    lista = list(ids)
    p: set[int] = set()
    p |= set(Decisione.objects.filter(entita_id__in=lista).values_list("entita_id", flat=True))
    p |= set(Decisione.objects.filter(bersaglio_id__in=lista).values_list("bersaglio_id", flat=True))
    p |= set(Proposta.objects.filter(entita_id__in=lista).values_list("entita_id", flat=True))
    p |= set(Proposta.objects.filter(bersaglio_id__in=lista).values_list("bersaglio_id", flat=True))
    p |= set(DatoEsterno.objects.filter(entita_id__in=lista).values_list("entita_id", flat=True))
    p |= set(DatoEsterno.objects.filter(oggetto_id__in=lista).values_list("oggetto_id", flat=True))
    p |= set(MappingRule.objects.filter(entity_id__in=lista).values_list("entity_id", flat=True))
    p |= set(Membership.objects.filter(person_id__in=lista).values_list("person_id", flat=True))
    p |= set(Membership.objects.filter(group_id__in=lista).values_list("group_id", flat=True))
    # una scheda a cui ne è stata unita un'altra che resta (perché è altrove o protetta) resta anche lei
    figli = list(Entity.objects.filter(merged_into_id__in=lista).values_list("pk", "merged_into_id"))
    while True:
        nuove = {padre for figlio, padre in figli if (figlio not in ids or figlio in p) and padre not in p}
        if not nuove:
            return p & ids
        p |= nuove


def _altrove(ids: set[int], fonti: list[int]) -> set[int]:
    """Schede che hanno menzioni o affermazioni anche fuori da queste fonti."""
    if not ids:
        return set()
    lista = list(ids)
    fuori = Mention.objects.filter(entity_id__in=lista).exclude(segment__document__version__source_id__in=fonti)
    a = set(fuori.values_list("entity_id", flat=True).distinct())
    fatti = Factoid.objects.filter(Q(subject_id__in=lista) | Q(obj_id__in=lista)).exclude(
        segment__document__version__source_id__in=fonti)
    a |= set(fatti.values_list("subject_id", flat=True)) | set(fatti.exclude(obj=None).values_list("obj_id", flat=True))
    return a & ids


def riepilogo(fonti: list[Source]) -> dict:
    """Che cosa cambierebbe scollegando o eliminando queste fonti, con i numeri."""
    from apps.networks.models import NetworkRun
    from apps.quality.models import Anomaly
    ids = [s.pk for s in fonti]
    versioni = SourceVersion.objects.filter(source_id__in=ids)
    schede = _schede_di(ids)
    restano = _altrove(schede, ids)
    sole = schede - restano
    protette = _protette(sole)
    reti = NetworkRun.objects.filter(versions__source_id__in=ids).distinct()
    return {
        "fonti": [{"id": s.pk, "nome": s.title, "attiva": s.attiva} for s in fonti],
        "attive": sum(1 for s in fonti if s.attiva),
        "versioni": versioni.count(),
        "documenti": Document.objects.filter(version__source_id__in=ids).count(),
        "frasi": Segment.objects.filter(document__version__source_id__in=ids).count(),
        "menzioni": Mention.objects.filter(segment__document__version__source_id__in=ids).count(),
        "anomalie": Anomaly.objects.filter(version__source_id__in=ids).count(),
        "schede": {"coinvolte": len(schede), "anche_altrove": len(restano), "da_eliminare": len(sole - protette),
                   "conservate": len(protette)},
        "reti_salvate": reti.count(),
        "edizioni_nel_catalogo": Edizione.objects.filter(fonte_id__in=ids).count(),
    }


def conferma(nome_atteso: str, scritto: str) -> None:
    if (scritto or "").strip() != nome_atteso.strip():
        raise ConfermaMancante(f"per confermare scrivi esattamente «{nome_atteso}»")


def attiva_gruppo(gruppo: GruppoFonti, accesa: bool, motivo: str, user=None) -> list[Source]:
    """Scollega o ricollega tutte le fonti di un gruppo, una volta sola (REQ-AGG-10)."""
    from apps.sources.versioni import attiva
    if not accesa and not (motivo or "").strip():
        raise DatiNonValidi("serve il motivo per scollegare le fonti")
    fonti = list(gruppo.fonti.order_by("ordine_nel_gruppo", "title"))
    with transaction.atomic():
        cambiate = [attiva(s, accesa, motivo, user, avvisa=False) for s in fonti if s.attiva != accesa]
    if cambiate:
        from apps.notifications.servizi import ad_amministratori
        chi = user.get_username() if getattr(user, "is_authenticated", False) else "il sistema"
        ad_amministratori("versione", f"{'Ricollegate' if accesa else 'Scollegate'} {len(cambiate)} fonti di «{gruppo.nome}»",
                          testo=f"{chi}: {motivo.strip()}" if (motivo or "").strip() else chi,
                          collegamento="/fonti", escludi=user)
    return cambiate


def elimina(ids: list[int], user=None, gruppo: int | None = None) -> dict:
    """Elimina le fonti con tutto ciò che viene da loro e le schede rimaste senza menzioni e non protette."""
    fonti = list(Source.objects.filter(pk__in=ids).order_by("title"))
    ids = [s.pk for s in fonti]
    nomi = [s.title for s in fonti]
    with transaction.atomic():
        schede = _schede_di(ids)
        sole = schede - _altrove(schede, ids)
        protette = _protette(sole)
        seguite = Edizione.objects.filter(fonte_id__in=ids, segui=True).update(segui=False)
        esito = {"fonti": len(fonti), "versioni": 0, "documenti": 0, "menzioni": 0}
        for s in fonti:
            esito["versioni"] += s.versions.count()
            esito["documenti"] += Document.objects.filter(version__source=s).count()
            esito["menzioni"] += Mention.objects.filter(segment__document__version__source=s).count()
            s.delete()
        da_eliminare = list(sole - protette)
        esito["schede_eliminate"] = Entity.objects.filter(pk__in=da_eliminare, mentions__isnull=True).delete()[1].get(
            "prosopography.Entity", 0) if da_eliminare else 0
        esito["schede_conservate"] = len(protette)
        esito["edizioni_non_piu_seguite"] = seguite
        if gruppo:
            GruppoFonti.objects.filter(pk=gruppo).delete()
            esito["gruppo_eliminato"] = True
    from apps.notifications.servizi import ad_amministratori
    chi = user.get_username() if getattr(user, "is_authenticated", False) else "il sistema"
    elenco = ", ".join(f"«{n}»" for n in nomi[:5]) + (f" e altre {len(nomi) - 5}" if len(nomi) > 5 else "")
    ad_amministratori("versione", f"Eliminate {len(nomi)} fonti" if len(nomi) > 1 else f"Eliminata {elenco}",
                      testo=f"{chi}: {elenco}; {esito['schede_eliminate']} schede eliminate, "
                            f"{esito['schede_conservate']} conservate perché qualcuno ci ha lavorato",
                      collegamento="/fonti", escludi=user)
    return esito
