"""Le date di vita da usare quando più archivi esterni ne danno, secondo l'ordine scelto in Arricchimenti (REQ-ARR-35).

La regola è in ``rfm.gerarchia``. La usano «solo persone in vita» di Esplora, i controlli sulle menzioni fuori dalla vita
e la scelta tra schede omonime. L'ordine è un'opzione della regola «gerarchia-archivi» (REQ-UI-30).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable

from apps.prosopography.models import DatoEsterno, Entity, OpzioniModulo
from rfm.gerarchia import ARCHIVI, discordi, prevalenti

REGOLA = "gerarchia-archivi"
TIPI = (DatoEsterno.Tipo.NASCITA, DatoEsterno.Tipo.MORTE, DatoEsterno.Tipo.FLORUIT)


def ordine() -> list[str]:
    from apps.sources.opzioni import valori
    return valori("rule", REGOLA)["ordine"]


def _per_scheda(canonica: Callable[[int], int]) -> dict[int, list[tuple]]:
    righe: dict[int, list[tuple]] = defaultdict(list)
    for eid, *dato in (DatoEsterno.objects.filter(tipo__in=TIPI, entita__kind=Entity.Kind.PERSON)
                       .exclude(stato=DatoEsterno.Stato.RIFIUTATO)
                       .values_list("entita_id", "archivio", "tipo", "anno_da", "anno_a")):
        righe[canonica(eid)].append(tuple(dato))
    return righe


def date_di_vita(canonica: Callable[[int], int] = lambda e: e) -> dict[int, dict[str, list[tuple]]]:
    """Per scheda e tipo, le righe ``(archivio, tipo, anno_da, anno_a)`` che valgono; le date rifiutate non contano."""
    in_ordine = ordine()
    return {e: prevalenti(righe, in_ordine) for e, righe in _per_scheda(canonica).items()}


def scelte(dati: Iterable[DatoEsterno]) -> dict[int, bool]:
    """Per i dati di una scheda: quali date valgono e quali no, solo dove le danno almeno due archivi."""
    righe = [(d.archivio, d.tipo, d.anno_da, d.anno_a, d.pk) for d in dati
             if d.tipo in TIPI and d.stato != DatoEsterno.Stato.RIFIUTATO]
    archivi = defaultdict(set)
    for r in righe:
        archivi[r[1]].add(r[0])
    valgono = {r[4] for v in prevalenti(righe, ordine()).values() for r in v}
    return {r[4]: r[4] in valgono for r in righe if len(archivi[r[1]]) > 1}


def riepilogo() -> dict:
    """Per il pannello: gli archivi nell'ordine in vigore, quante persone hanno date in ciascuno e quante discordano."""
    canon = dict(Entity.objects.filter(merged_into__isnull=False).values_list("pk", "merged_into"))
    persone: dict[str, int] = defaultdict(int)
    in_contrasto = 0
    for righe in _per_scheda(lambda e: canon.get(e, e)).values():
        for a in {r[0] for r in righe}:
            persone[a] += 1
        in_contrasto += bool(discordi(righe))
    riga = OpzioniModulo.objects.filter(tipo="rule", nome=REGOLA).select_related("aggiornate_da").first()
    return {"archivi": [{"archivio": a, "nome": ARCHIVI[a], "persone": persone[a]} for a in ordine()],
            "discordi": in_contrasto, "predefinito": list(ARCHIVI),
            "aggiornata_da": riga.aggiornate_da.get_username() if riga and riga.aggiornate_da else None,
            "aggiornata_il": riga.aggiornate_il if riga else None}
