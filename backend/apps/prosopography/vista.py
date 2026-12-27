"""Vista personale delle schede: le decisioni di un utente sovrapposte alla base comune (REQ-MOD-08, 09, 10).

La base comune non cambia. Una ``Vista`` dice, per ogni scheda, a quale scheda canonica va ricondotta e se entra
nelle reti; la vista comune usa solo ``merged_into`` e ``escluso_dalle_reti`` delle schede, quella personale vi
sovrappone le decisioni dell'utente:

* ``unisci`` A → B: per l'utente A è la stessa persona di B (vince sull'unione comune di A, se c'è);
* ``separa`` A: per l'utente A non è ricondotta a nessuno, anche se nella base comune lo è;
* ``escludi`` / ``includi``: A esce dalle reti o vi rientra, qualunque cosa dica la base comune.

Le operazioni si registrano nei filtri delle reti salvate (``decisioni``), con un'impronta: la stessa rete si
ricalcola anche se poi l'utente cambia idea. Unire due schede è un'identificazione, cioè un'ipotesi
prosopografica, distinta dalle attestazioni e attribuita a chi la propone (Bradley e Short 2005; Pasin e Bradley
2015): prima di salvarla si segnalano i problemi che la rendono dubbia (stessa frase, tempi lontani, identificativi
esterni diversi). Vedi docs/decisioni-personali.md.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from django.db.models import Max, Min
from django.utils import timezone

from apps.prosopography.decisioni import CONFRONTO
from apps.prosopography.models import DecisionePersonale, Entity, ExternalId, Proposta
from rfm.errori import DatiNonValidi

#: anni di distanza tra le menzioni oltre i quali due schede difficilmente sono la stessa persona (una vita adulta)
DISTANZA_ANNI = 60


@dataclass
class Vista:
    unisci: dict[int, int] = field(default_factory=dict)
    separa: frozenset[int] = frozenset()
    escludi: frozenset[int] = frozenset()
    includi: frozenset[int] = frozenset()
    #: le presenze d'ufficio che la rete toglie (REQ-RET-13): non sono decisioni sulle schede e non entrano nell'impronta
    #: della vista; stanno per numero nei filtri della rete
    tolte: frozenset[int] = frozenset()
    _padri: dict[int, int] | None = field(default=None, repr=False, compare=False)

    # ---------------------------------------------------------------- costruzione
    @classmethod
    def comune(cls) -> "Vista":
        return cls()

    @classmethod
    def di_utente(cls, utente) -> "Vista":
        if not getattr(utente, "is_authenticated", False):
            return cls()
        ops = {t: [] for t in DecisionePersonale.Tipo.values}
        for d in DecisionePersonale.objects.filter(utente=utente).order_by("pk"):
            ops[d.tipo].append([d.entita_id, d.bersaglio_id] if d.tipo == "unisci" else d.entita_id)
        return cls.da_operazioni(ops)

    @classmethod
    def da_operazioni(cls, ops: dict | None) -> "Vista":
        ops = ops or {}
        return cls(unisci={int(a): int(b) for a, b in ops.get("unisci", [])},
                   separa=frozenset(int(x) for x in ops.get("separa", [])),
                   escludi=frozenset(int(x) for x in ops.get("escludi", [])),
                   includi=frozenset(int(x) for x in ops.get("includi", [])))

    @classmethod
    def da_filtri(cls, filters: dict | None) -> "Vista":
        vista = cls.da_operazioni((filters or {}).get("decisioni", {}).get("operazioni"))
        vista.tolte = frozenset((filters or {}).get("ufficio", {}).get("tolte", ()))
        return vista

    # ---------------------------------------------------------------- descrizione
    @property
    def vuota(self) -> bool:
        return not (self.unisci or self.separa or self.escludi or self.includi)

    def operazioni(self) -> dict:
        """Forma canonica, ordinata: la stessa vista dà sempre gli stessi filtri e la stessa impronta."""
        return {"unisci": sorted([a, b] for a, b in self.unisci.items()), "separa": sorted(self.separa),
                "escludi": sorted(self.escludi), "includi": sorted(self.includi)}

    def impronta(self) -> str:
        return hashlib.sha256(json.dumps(self.operazioni(), sort_keys=True).encode()).hexdigest()

    def filtri(self) -> dict:
        """Da mettere nei filtri della specifica di rete; vuoto per la vista comune (impronte invariate)."""
        return {} if self.vuota else {"decisioni": {"impronta": self.impronta(), "operazioni": self.operazioni()}}

    def numero(self) -> int:
        return len(self.unisci) + len(self.separa) + len(self.escludi) + len(self.includi)

    # ---------------------------------------------------------------- risoluzione
    def _padre_comune(self, eid: int) -> int | None:
        if self._padri is None:
            self._padri = dict(Entity.objects.exclude(merged_into=None).values_list("pk", "merged_into"))
        return self._padri.get(eid)

    def padre(self, eid: int) -> int | None:
        if eid in self.unisci:
            return self.unisci[eid]
        if eid in self.separa:
            return None
        return self._padre_comune(eid)

    def canonico(self, eid: int) -> int:
        """La scheda a cui ``eid`` è ricondotta in questa vista, seguendo la catena; un ciclo si ferma dov'è."""
        seen = {eid}
        while (p := self.padre(eid)) is not None and p not in seen:
            seen.add(p)
            eid = p
        return eid

    def ciclo(self, eid: int) -> bool:
        """Vero se, risalendo da ``eid``, si torna a ``eid``."""
        seen = {eid}
        while (p := self.padre(eid)) is not None:
            if p in seen:
                return True
            seen.add(p)
            eid = p
        return False

    def esclusa(self, entity: Entity, canonico: int | None = None) -> bool:
        c = self.canonico(entity.pk) if canonico is None else canonico
        if entity.pk in self.escludi or c in self.escludi:
            return True
        if entity.pk in self.includi or c in self.includi:
            return False
        return bool(entity.attrs.get("escluso_dalle_reti")) or (
            c != entity.pk and Entity.objects.filter(pk=c, attrs__escluso_dalle_reti=True).exists())

    @staticmethod
    def esclusi_comuni() -> set[int]:
        """Le schede escluse dalle reti nella base comune (per leggere le menzioni senza caricare le schede)."""
        return set(Entity.objects.filter(attrs__escluso_dalle_reti=True).values_list("pk", flat=True))

    def esclusa_id(self, eid: int, canonico: int, esclusi_comuni: set[int]) -> bool:
        """Come :meth:`esclusa`, con le esclusioni comuni già lette. Se è esclusa la scheda principale restano fuori
        anche le varianti ricondotte a lei, altrimenti rientrerebbe nelle reti con le loro menzioni (REQ-VAL-D7)."""
        if eid in self.escludi or canonico in self.escludi or canonico in self.tolte:
            return True
        if eid in self.includi or canonico in self.includi:
            return False
        return eid in esclusi_comuni or canonico in esclusi_comuni

    def alias(self, canonici) -> set[int]:
        """Tutte le schede che in questa vista sono ricondotte a una delle schede date (comprese)."""
        canonici = set(canonici)
        if self._padri is None:
            self._padre_comune(0)
        candidati = set(self._padri) | set(self.unisci)
        return canonici | {e for e in candidati if self.canonico(e) in canonici}


# ------------------------------------------------------------------ verifiche prima di decidere
def _anni(ids: set[int]) -> tuple[int, int] | None:
    from apps.factoids.models import Mention
    r = (Mention.objects.filter(entity_id__in=ids)
         .aggregate(a=Min("segment__document__date_not_before"), b=Max("segment__document__date_not_after"),
                    c=Min("segment__document__date_not_after"), d=Max("segment__document__date_not_before")))
    inizio = [x for x in (r["a"], r["c"]) if x]
    fine = [x for x in (r["b"], r["d"]) if x]
    return (min(inizio).year, max(fine).year) if inizio and fine else None


def verifica(utente, entita: Entity, tipo: str, bersaglio: Entity | None) -> tuple[list[str], list[dict]]:
    """Errori (la decisione non si può prendere) e avvisi (si può, ma va confermata)."""
    from apps.factoids.models import Mention
    vista = Vista.di_utente(utente)
    errori: list[str] = []
    avvisi: list[dict] = []
    if tipo == "unisci":
        if bersaglio is None:
            return ["serve la scheda a cui ricondurre questa"], []
        if bersaglio.kind != entita.kind:
            errori.append(f"le schede sono di tipo diverso ({entita.get_kind_display()} e {bersaglio.get_kind_display()})")
        # se il bersaglio è già ricondotto a questa scheda, hanno lo stesso canonico: niente cerchi possibili
        if vista.canonico(entita.pk) == vista.canonico(bersaglio.pk):
            errori.append("nella tua vista le due schede sono già la stessa")
        if errori:
            return errori, []
        a, b = vista.alias({vista.canonico(entita.pk)}), vista.alias({vista.canonico(bersaglio.pk)})
        segmenti_a = set(Mention.objects.filter(entity_id__in=a).values_list("segment_id", flat=True))
        insieme = Mention.objects.filter(entity_id__in=b, segment_id__in=segmenti_a).values("segment_id").distinct().count()
        if insieme:
            avvisi.append({"codice": "stessa_frase", "livello": "alto", "valore": insieme,
                           "messaggio": f"compaiono insieme in {insieme} {'frase' if insieme == 1 else 'frasi'}: "
                                        "di solito sono due persone diverse"})
        ya, yb = _anni(a), _anni(b)
        if ya and yb:
            distanza = max(ya[0], yb[0]) - min(ya[1], yb[1])
            if distanza > DISTANZA_ANNI:
                avvisi.append({"codice": "tempi_lontani", "livello": "alto", "valore": distanza,
                               "messaggio": f"le menzioni sono lontane {distanza} anni ({ya[0]}–{ya[1]} e {yb[0]}–{yb[1]})"})
        ids_a = {(s, v) for s, v in ExternalId.objects.filter(entity_id__in=a, ignored=False).values_list("scheme", "value")}
        ids_b = {(s, v) for s, v in ExternalId.objects.filter(entity_id__in=b, ignored=False).values_list("scheme", "value")}
        diversi = sorted({s for s, _ in ids_a} & {s for s, _ in ids_b} - {s for s, _ in ids_a & ids_b})
        if diversi:
            avvisi.append({"codice": "identificativi_diversi", "livello": "alto", "valore": diversi,
                           "messaggio": f"hanno identificativi esterni diversi ({', '.join(diversi)})"})
        if vista.esclusa(bersaglio):
            avvisi.append({"codice": "bersaglio_escluso", "livello": "info", "valore": bersaglio.pk,
                           "messaggio": "la scheda a cui la riconduci è esclusa dalle reti: lo sarà anche questa"})
    elif tipo == "separa":
        if entita.merged_into_id is None:
            errori.append("nella base comune questa scheda non è ricondotta a nessuna: non c'è niente da separare")
    elif tipo == "escludi" and vista.esclusa(entita):
        errori.append("la scheda è già esclusa dalle tue reti")
    elif tipo == "includi" and not vista.esclusa(entita):
        errori.append("la scheda è già nelle tue reti")
    return errori, avvisi


# ------------------------------------------------------------------ dalla vista personale alla base comune
def applica_proposta(proposta: Proposta, amministratore, accetta: bool, motivazione: str) -> Proposta:
    """Esito di una proposta. Se accettata, la decisione entra nella base comune e quella personale, ora
    superflua, si toglie; la base comune cambia solo qui, per mano di un amministratore."""
    e = proposta.entita
    e.refresh_from_db()                      # più proposte decise insieme: la precedente può averla appena cambiata
    if accetta:
        if proposta.tipo == "unisci":
            # niente cerchi: il bersaglio non può essere (o essere ricondotto a) la scheda stessa
            # (letto dal database: in una decisione a più proposte la precedente può averlo appena ricondotto)
            if any(a.get("modulo") == CONFRONTO for a in proposta.avvisi):
                # la propone un modulo, sulle schede di allora: se intanto una è stata ricondotta a un'altra vale quella,
                # e l'unione già fatta non si disfa (REQ-ARR-38)
                from apps.factoids.citazioni import principale
                proposta.entita = e = Entity.objects.get(pk=principale(e).pk)
                proposta.bersaglio = principale(Entity.objects.get(pk=proposta.bersaglio_id))
                if e.pk == proposta.bersaglio_id:
                    raise DatiNonValidi(f"le due schede sono già la stessa, «{e.label}»: non c'è niente da unire")
            b, visti = proposta.bersaglio_id, set()
            while b is not None and b not in visti:
                if b == e.pk:
                    raise DatiNonValidi(f"unione circolare: «{proposta.bersaglio.label}» è già ricondotta a «{e.label}»")
                visti.add(b)
                b = Entity.objects.filter(pk=b).values_list("merged_into_id", flat=True).first()
            e.merged_into = proposta.bersaglio
        elif proposta.tipo == "separa":
            prima, e.merged_into = e.merged_into_id, None
        elif proposta.tipo == "escludi":
            e.attrs["escluso_dalle_reti"] = True
            e.attrs["motivo_esclusione"] = f"proposta {proposta.pk}: {proposta.nota or motivazione}".strip()
        else:
            e.attrs.pop("escluso_dalle_reti", None)
            e.attrs.pop("motivo_esclusione", None)
            e.attrs.pop("esclusa_da_anomalia", None)
        storia = e.attrs.setdefault("storia", [])
        storia.append({"proposta": proposta.pk, "tipo": proposta.tipo, "bersaglio": proposta.bersaglio_id,
                       **({"da_scheda": prima} if proposta.tipo == "separa" and prima else {}),   # così nessuno le riunisce
                       "da": proposta.autore.get_username(), "accettata_da": amministratore.get_username(),
                       "il": timezone.now().isoformat(timespec="seconds")})
        e.save()
        if proposta.tipo == "unisci":
            from apps.factoids.citazioni import principale
            from apps.sources.conflitti import schede_unite
            schede_unite(principale(e), motivazione or proposta.nota)
        DecisionePersonale.objects.filter(utente=proposta.autore, entita=e, tipo=proposta.tipo,
                                          bersaglio=proposta.bersaglio).delete()
    proposta.stato = Proposta.Stato.ACCETTATA if accetta else Proposta.Stato.RIFIUTATA
    proposta.motivazione = motivazione
    proposta.decisa_da = amministratore
    proposta.decisa_il = timezone.now()
    proposta.save()
    return proposta


# ------------------------------------------------------------------ correggere un'unione della base comune (REQ-MOD-11)
def _storia(e: Entity, **voce) -> None:
    e.attrs.setdefault("storia", []).append({**voce, "il": timezone.now().isoformat(timespec="seconds")})


def separa_comune(entita: Entity, amministratore, motivo: str) -> Entity:
    """Annulla l'unione di ``entita`` nella base comune: torna una scheda a sé. Solo un amministratore, con il motivo;
    la storia della scheda ricorda da dove era ricondotta, così l'operazione si può rifare."""
    if entita.merged_into_id is None:
        raise DatiNonValidi("la scheda non è ricondotta a nessuna")
    if not motivo.strip():
        raise DatiNonValidi("serve il motivo")
    _storia(entita, tipo="separa", bersaglio=entita.merged_into_id, da=amministratore.get_username(), motivo=motivo.strip())
    entita.merged_into = None
    entita.save()
    return entita


def inverti_unione(entita: Entity, amministratore, motivo: str) -> Entity:
    """Rovescia un'unione A → B in B → A: ``entita`` (A) diventa la scheda principale. Le altre varianti ricondotte a B
    passano ad A, così nessuna resta appesa a una variante. Restituisce A."""
    principale = entita.merged_into
    if principale is None:
        raise DatiNonValidi("la scheda non è ricondotta a nessuna")
    if not motivo.strip():
        raise DatiNonValidi("serve il motivo")
    chi = amministratore.get_username()
    for v in Entity.objects.filter(merged_into=principale).exclude(pk=entita.pk):
        _storia(v, tipo="sposta", da_scheda=principale.pk, bersaglio=entita.pk, da=chi, motivo=motivo.strip())
        v.merged_into = entita
        v.save()
    _storia(principale, tipo="inverti", bersaglio=entita.pk, da=chi, motivo=motivo.strip())
    principale.merged_into = entita
    principale.save()
    _storia(entita, tipo="inverti", da_scheda=principale.pk, da=chi, motivo=motivo.strip())
    entita.merged_into = None
    entita.save()
    return entita
