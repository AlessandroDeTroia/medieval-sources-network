"""Coda unica delle proposte (REQ-UI-36): tutto ciò che aspetta la decisione di un amministratore, in un posto solo.

Nove tipi, ciascuno con le sue regole, che qui restano quelle di sempre (le funzioni che decidono sono le stesse
delle code separate):

- ``conflitto``: decisioni già prese su un punto che la fonte aggiornata ha cambiato (REQ-AGG-05), solo delle versioni in
  uso; accettare tiene la decisione, rifiutare segue la fonte;
- ``scheda``: proposte per la base comune (unire, separare, cambiare tipo… REQ-MOD-10);
- ``citazione``: proposte sulla marcatura di un passo (REQ-MOD-13);
- ``data``: date scritte nel testo e non marcate (REQ-ARR-32), solo delle versioni in uso;
- ``wikidata``: parentele da Wikidata o dal Norman Sicily Project assenti dalla base (REQ-ARR-21, REQ-ARR-34),
  cariche, eventi e identificativi VIAF e GND da Wikidata (REQ-ARR-21) e luoghi riconosciuti su GeoNames (REQ-ARR-16), senza le presenze dei Regesta, che sono un'altra cosa;
- ``concordanza``: due documenti di edizioni diverse che il portale propone come lo stesso atto, una copia o un
  regesto (REQ-VAL-32), solo tra versioni in uso; chi decide può cambiare la relazione proposta;
- ``relazione``: relazioni dei passi ancora da rivedere (REQ-ARR-17), di ogni origine, solo delle versioni in uso;
- ``partecipazione``: chi partecipa a un atto e con quale ruolo (REQ-MOD-03); si può correggere il ruolo;
- ``titolo``: titoli e uffici di una persona letti senza luogo né gruppo (REQ-MOD-03); si può correggere il titolo.

Con una scheda scelta, ``ruolo`` dice come deve comparire: ``proposta`` (la scheda di cui si propone qualcosa, il
soggetto di una relazione o di un dato), ``bersaglio`` (la scheda verso cui la si unisce, l'oggetto) o ``entrambe``.
Nelle citazioni e nelle date la scheda conta in tutti e due i casi; nelle concordanze, se è citata in uno dei due
documenti.

Lo stato si legge allo stesso modo per tutti: ``attesa``, ``accettata`` (per relazioni, partecipazioni e titoli: convalidati o corretti),
``rifiutata``. Un filtro che non vale per un tipo lo esclude: con una fonte scelta non compaiono le proposte sulle
schede, che non hanno una fonte; con un livello o un'origine restano solo le relazioni.

L'elenco «tutti i tipi» li mette uno dopo l'altro, prima i conflitti e quelli che vengono da una persona (schede, citazioni), poi
quelli dei moduli (date, Wikidata, concordanze, relazioni, partecipazioni, titoli), ciascuno dal più vecchio o dal più recente; così le pagine sono
esatte anche con migliaia di relazioni.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from __future__ import annotations

from dataclasses import dataclass, field

from django.db import transaction
from django.db.models import Case, F, Q, When
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.factoids import attributi, citazioni, multilivello
from apps.factoids.models import Conflitto, Factoid, PropostaMenzione, ReviewStatus
from apps.factoids.relazioni import tipo_del_vocabolario
from apps.prosopography.decisioni import togli_superate
from apps.prosopography.models import DatoEsterno, Entity, Proposta
from apps.prosopography.vista import Vista, applica_proposta
from apps.prosopography.wikidata import decidi as decidi_dato
from apps.sources.concordanze import decidi as decidi_concordanza
from apps.sources.conflitti import chiudi_superati
from apps.sources.conflitti import decidi as decidi_conflitto
from apps.sources.models import Concordanza, DataNelTesto
from apps.sources.non_marcate import decidi_data, leggi_correzione
from apps.sources.versioni import id_in_uso
from rfm.errori import DatiNonValidi, messaggio

#: archivi che danno proposte: parentele i primi due, cariche, eventi e identificativi Wikidata, luoghi GeoNames
ARCHIVI_ESTERNI = ("wikidata", "norman-sicily", "geonames")
TIPI = ("conflitto", "scheda", "citazione", "data", "wikidata", "concordanza", "relazione", "partecipazione", "titolo")
#: i tipi che sono fattoidi di un passo: si decidono in blocco e si correggono
FATTOIDI = ("relazione", "partecipazione", "titolo")
STATI = ("attesa", "accettata", "rifiutata")
#: che cosa propone un archivio esterno: si sceglie con ``dato``
DATI = tuple(str(t) for t in (DatoEsterno.Tipo.PARENTELA, DatoEsterno.Tipo.CARICA, DatoEsterno.Tipo.EVENTO,
                              DatoEsterno.Tipo.IDENTIFICATIVO, DatoEsterno.Tipo.LUOGO))
ESITI = ("accetta", "rifiuta", "correggi")
#: oltre questo numero una scelta «tutte quelle dei filtri» si restringe prima di decidere
MASSIMO_IN_BLOCCO = 20_000
#: chi decide deve sempre motivare per questi tipi (anche accettando); per gli altri solo rifiutando o correggendo
MOTIVO_SEMPRE = frozenset({"conflitto", "data", "wikidata", "concordanza"})

#: i tipi che, decisi, possono superare le proposte dei moduli ancora in attesa
SUPERANO = ("conflitto", "scheda", "citazione", "wikidata", "relazione")

_STATI_FATTOIDE = {"attesa": [ReviewStatus.UNREVIEWED, ReviewStatus.DEFERRED], "rifiutata": [ReviewStatus.REJECTED],
                   "accettata": [ReviewStatus.VALIDATED, ReviewStatus.CORRECTED]}
_STATI_DI = {
    "conflitto": {"attesa": [Conflitto.Stato.APERTO], "accettata": [Conflitto.Stato.TENUTA, Conflitto.Stato.ALTROVE],
                  "rifiutata": [Conflitto.Stato.SEGUITA]},
    "scheda": {"attesa": [Proposta.Stato.IN_ATTESA], "accettata": [Proposta.Stato.ACCETTATA],
               "rifiutata": [Proposta.Stato.RIFIUTATA]},
    "citazione": {"attesa": [PropostaMenzione.Stato.IN_ATTESA], "accettata": [PropostaMenzione.Stato.ACCETTATA],
                  "rifiutata": [PropostaMenzione.Stato.RIFIUTATA]},
    "data": {"attesa": [DataNelTesto.Stato.PROPOSTA], "accettata": [DataNelTesto.Stato.ACCETTATA],
             "rifiutata": [DataNelTesto.Stato.RIFIUTATA]},
    "wikidata": {"attesa": [DatoEsterno.Stato.PROPOSTA], "accettata": [DatoEsterno.Stato.ACCETTATO],
                 "rifiutata": [DatoEsterno.Stato.RIFIUTATO]},
    "concordanza": {"attesa": [Concordanza.Stato.PROPOSTA], "accettata": [Concordanza.Stato.ACCETTATA],
                    "rifiutata": [Concordanza.Stato.RIFIUTATA]},
    **{t: _STATI_FATTOIDE for t in FATTOIDI},
}
_CAMPO_STATO = {"conflitto": "stato", "scheda": "stato", "citazione": "stato", "data": "stato", "wikidata": "stato", "concordanza": "stato",
               **{t: "status" for t in FATTOIDI}}


def stato_di(tipo: str, valore: str) -> str:
    """Lo stato comune (attesa, accettata, rifiutata) di uno stato proprio del tipo."""
    for comune, propri in _STATI_DI[tipo].items():
        if valore in propri:
            return comune
    return valore


@dataclass
class Filtri:
    tipi: tuple[str, ...] = TIPI
    stato: str = "attesa"                 # attesa, accettata, rifiutata o "" per tutti
    scheda: int | None = None             # con le schede ricondotte a essa
    ruolo: str = "entrambe"               # la scheda come «proposta» (soggetto), come «bersaglio» (oggetto) o entrambe
    fonte: int | None = None
    testo: str = ""
    livello: str = ""                     # solo relazioni
    origine: str = ""                     # solo relazioni: fonte, modulo, studioso
    tipo_relazione: str = ""              # solo relazioni
    dato: str = ""                        # solo archivi esterni: parentela, carica, evento…
    ordine: str = "vecchie"               # vecchie o recenti
    errori: list[str] = field(default_factory=list)

    @classmethod
    def da(cls, q) -> Filtri:
        """Dai parametri di una richiesta (GET) o dal corpo di una decisione in blocco."""
        f = cls()
        get = q.get
        tipi = get("tipi") or get("tipo") or ""
        if isinstance(tipi, str):
            tipi = [t for t in tipi.split(",") if t]
        if tipi:
            sconosciuti = [t for t in tipi if t not in TIPI]
            if sconosciuti:
                f.errori.append(f"tipo sconosciuto: {', '.join(sconosciuti)} (tipi: {', '.join(TIPI)})")
            f.tipi = tuple(t for t in TIPI if t in tipi)
        stato = get("stato")
        if stato is not None:
            stato = "" if stato in ("", "tutte", "tutti") else str(stato)
            if stato and stato not in STATI:
                f.errori.append(f"stato: {', '.join(STATI)} o tutte")
            f.stato = stato
        for nome in ("scheda", "fonte"):
            v = get(nome)
            if v not in (None, ""):
                try:
                    setattr(f, nome, int(v))
                except (TypeError, ValueError):
                    f.errori.append(f"«{nome}» vuole un numero")
        ruolo = str(get("ruolo") or "entrambe")
        if ruolo not in ("entrambe", "proposta", "bersaglio"):
            f.errori.append("ruolo: entrambe, proposta o bersaglio")
        f.ruolo = ruolo
        f.testo = str(get("q") or get("testo") or "").strip()[:200]
        f.livello = str(get("livello") or "")
        f.origine = str(get("origine") or "")
        f.tipo_relazione = str(get("tipo_relazione") or "")
        if f.origine and f.origine not in set(multilivello.ORIGINE.values()):
            f.errori.append(f"origine: {', '.join(sorted(set(multilivello.ORIGINE.values())))}")
        f.dato = str(get("dato") or "")
        if f.dato and f.dato not in DATI:
            f.errori.append(f"dato: {', '.join(DATI)}")
        ordine = str(get("ordine") or "vecchie")
        f.ordine = ordine if ordine in ("vecchie", "recenti") else "vecchie"
        return f

    def vale_per(self, tipo: str) -> bool:
        """Un filtro che non ha senso per un tipo lo esclude."""
        if tipo not in self.tipi:
            return False
        if (self.livello or self.origine or self.tipo_relazione) and tipo != "relazione":
            return False
        if self.dato and tipo != "wikidata":
            return False
        return not (self.fonte is not None and tipo in ("scheda", "wikidata"))


def _alias(scheda: int) -> set[int]:
    return Vista.comune().alias({scheda}) | set(Entity.objects.filter(merged_into_id=scheda).values_list("pk", flat=True))


def queryset(tipo: str, f: Filtri, utente):
    """Le voci di un tipo con i filtri, nell'ordine scelto; None se il tipo non entra (filtro o permessi)."""
    if not f.vale_per(tipo):
        return None
    staff = bool(getattr(utente, "is_staff", False))
    if not staff and tipo not in ("scheda", "citazione"):
        return None                       # chi non amministra vede solo le sue proposte
    ids = _alias(f.scheda) if f.scheda is not None else None
    t = f.testo

    def ruolo(principale: str, altra: str) -> Q:
        """La scheda scelta come principale (di cui si propone, soggetto) o come bersaglio (unione, oggetto)."""
        a, b = Q(**{f"{principale}__in": ids}), Q(**{f"{altra}__in": ids})
        return a if f.ruolo == "proposta" else b if f.ruolo == "bersaglio" else a | b
    if tipo == "conflitto":
        qs = Conflitto.objects.filter(versione_id__in=id_in_uso()).select_related(
            "versione__source", "segmento__document", "decisa_da", "fattoide", "data")
        if ids is not None:
            sue = Q()
            for pk in ids:
                sue |= Q(decisione__schede__contains=[pk])
            qs = qs.filter(sue)
        if f.fonte is not None:
            qs = qs.filter(versione__source_id=f.fonte)
        if t:
            qs = qs.filter(Q(descrizione__icontains=t) | Q(passo_prima__icontains=t) | Q(segmento__text__icontains=t))
    elif tipo == "scheda":
        qs = Proposta.objects.select_related("entita", "bersaglio", "autore", "decisa_da")
        if ids is not None:
            qs = qs.filter(ruolo("entita_id", "bersaglio_id"))
        if t:
            qs = qs.filter(Q(entita__label__icontains=t) | Q(bersaglio__label__icontains=t) | Q(nota__icontains=t))
    elif tipo == "citazione":
        qs = PropostaMenzione.objects.select_related("autore", "decisa_da", "entita", "segmento", "versione__source")
        if ids is not None:
            qs = qs.filter(entita_id__in=ids)
        if f.fonte is not None:
            qs = qs.filter(versione__source_id=f.fonte)
        if t:
            qs = qs.filter(Q(testo__icontains=t) | Q(entita__label__icontains=t) | Q(nuova_label__icontains=t)
                           | Q(nota__icontains=t))
    elif tipo == "data":
        # le proposte rimaste su una versione vecchia sono doppioni di quelle che il modulo fa sulla nuova
        qs = DataNelTesto.objects.filter(segmento__document__version_id__in=id_in_uso()).select_related(
            "segmento__document__version__source", "decisa_da")
        if ids is not None:
            qs = qs.filter(segmento__mentions__entity_id__in=ids).distinct()
        if f.fonte is not None:
            qs = qs.filter(segmento__document__version__source_id=f.fonte)
        if t:
            qs = qs.filter(Q(testo__icontains=t) | Q(segmento__document__title__icontains=t))
    elif tipo == "concordanza":
        in_uso = id_in_uso()
        qs = Concordanza.objects.filter(documento_a__version_id__in=in_uso, documento_b__version_id__in=in_uso
                                        ).select_related("documento_a__version__source", "documento_b__version__source",
                                                         "decisa_da")
        if ids is not None:
            qs = qs.filter(Q(documento_a__segments__mentions__entity_id__in=ids)
                           | Q(documento_b__segments__mentions__entity_id__in=ids)).distinct()
        if f.fonte is not None:
            qs = qs.filter(Q(documento_a__version__source_id=f.fonte) | Q(documento_b__version__source_id=f.fonte))
        if t:
            qs = qs.filter(Q(documento_a__title__icontains=t) | Q(documento_b__title__icontains=t)
                           | Q(documento_a__xml_id__icontains=t) | Q(documento_b__xml_id__icontains=t)
                           | Q(tavola__icontains=t))
    elif tipo == "wikidata":
        qs = DatoEsterno.objects.filter(archivio__in=ARCHIVI_ESTERNI).exclude(tipo=DatoEsterno.Tipo.PRESENZA).filter(
            stato__in=[DatoEsterno.Stato.PROPOSTA, DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.RIFIUTATO]
        ).select_related("entita", "oggetto", "decisa_da")
        if ids is not None:
            qs = qs.filter(ruolo("entita_id", "oggetto_id"))
        if f.dato:
            qs = qs.filter(tipo=f.dato)
        if t:
            qs = qs.filter(Q(entita__label__icontains=t) | Q(etichetta__icontains=t) | Q(oggetto__label__icontains=t))
    elif tipo in attributi.GENERI:
        qs = attributi.fattoidi(tipo)
        if ids is not None:
            qs = qs.none() if f.ruolo == "bersaglio" else qs.filter(subject_id__in=ids)      # non c'è un oggetto
        if f.fonte is not None:
            qs = qs.filter(segment__document__version__source_id=f.fonte)
        if t:
            detti = [k for k, nome in attributi.vocabolario(tipo).items() if t.casefold() in nome.casefold()]
            campo = attributi.campo(tipo)
            qs = qs.filter(Q(subject__label__icontains=t) | Q(**{f"{campo}__icontains": t}) | Q(**{f"{campo}__in": detti})
                           | Q(segment__document__title__icontains=t))
    else:
        qs = multilivello.relazioni({k: v for k, v in (("livello", f.livello), ("origine", f.origine),
                                                       ("tipo", f.tipo_relazione)) if v})
        if ids is not None:
            qs = qs.filter(ruolo("subject_id", "obj_id"))
        if f.fonte is not None:
            qs = qs.filter(segment__document__version__source_id=f.fonte)
        if t:
            qs = qs.filter(Q(subject__label__icontains=t) | Q(obj__label__icontains=t)
                           | Q(relation_type__label__icontains=t))
        if f.stato == "attesa":
            qs = multilivello.tra_schede_diverse(qs)
    if not staff:
        qs = qs.filter(autore=utente)
    if f.stato:
        qs = qs.filter(**{f"{_CAMPO_STATO[tipo]}__in": _STATI_DI[tipo][f.stato]})
    return qs.order_by("pk" if f.ordine == "vecchie" else "-pk")


def conteggi(f: Filtri, utente) -> dict[str, int]:
    """Quante voci per tipo con tutti i filtri tranne la scelta dei tipi: i numeri accanto a ogni tipo."""
    tutti = Filtri(**{**f.__dict__, "tipi": TIPI, "errori": []})
    out = {}
    for tipo in TIPI:
        qs = queryset(tipo, tutti, utente)
        if qs is not None:
            out[tipo] = qs.count()
    return out


def pagina(f: Filtri, utente, inizio: int, quante: int) -> tuple[list[tuple[str, object]], int]:
    """Una pagina dell'elenco: i tipi uno dopo l'altro. Restituisce le voci (tipo, oggetto) e il totale."""
    pezzi = [(tipo, qs, qs.count()) for tipo in TIPI if (qs := queryset(tipo, f, utente)) is not None]
    totale = sum(n for _, _, n in pezzi)
    voci, salta, resta = [], inizio, quante
    for tipo, qs, n in pezzi:
        if resta <= 0:
            break
        if salta >= n:
            salta -= n
            continue
        for o in qs[salta:salta + resta]:
            voci.append((tipo, o))
        resta -= min(n - salta, resta)
        salta = 0
    return voci, totale


def chiave(tipo: str, pk: int) -> str:
    return f"{tipo}:{pk}"


def leggi_chiavi(chiavi) -> dict[str, list[int]]:
    """Da ["relazione:12", "scheda:3"] a {"relazione": [12], "scheda": [3]}, nell'ordine dato e senza doppioni."""
    if not isinstance(chiavi, list) or not all(isinstance(c, str) for c in chiavi):
        raise DatiNonValidi("«voci» vuole un elenco come [\"relazione:12\", \"scheda:3\"]")
    per: dict[str, list[int]] = {}
    for c in dict.fromkeys(chiavi):
        tipo, _, pk = c.partition(":")
        if tipo not in TIPI or not pk.isdigit():
            raise DatiNonValidi(f"voce non valida: {c}")
        per.setdefault(tipo, []).append(int(pk))
    return per


# ------------------------------------------------------------------ decidere
class Decisione:
    """Lo stesso esito per molte voci, anche di tipi diversi; ``prova`` dice che cosa succederebbe senza decidere.

    Ogni voce si decide da sé (una che non si può decidere non ferma le altre, e si dice perché). Relazioni, partecipazioni e titoli si
    decidono in blocco con un aggiornamento solo, e la cache delle reti si svuota una volta alla fine."""

    def __init__(self, utente, esito: str, motivazione: str = "", tipo_relazione: str | None = None,
                 relazione_concordanza: str | None = None, data_corretta: dict | None = None,
                 valore_corretto: str | None = None):
        if esito not in ESITI:
            raise DatiNonValidi(f"esito: {', '.join(ESITI)}")
        self.relazione_concordanza = relazione_concordanza or None
        if self.relazione_concordanza and self.relazione_concordanza not in Concordanza.Relazione.values:
            raise DatiNonValidi(f"relazione della concordanza: {', '.join(Concordanza.Relazione.values)}")
        self.utente, self.esito = utente, esito
        self.motivazione = (motivazione or "").strip()
        self.tipo_relazione = tipo_relazione or None
        self.data_corretta = data_corretta
        if data_corretta is not None and (esito != "correggi" or not isinstance(data_corretta, dict)):
            raise DatiNonValidi("«data_corretta» vuole un oggetto con start, end, da, a e vale solo per correggere")
        self.valore_corretto = valore_corretto or None          # il ruolo di una partecipazione o il titolo giusto
        if self.valore_corretto and (esito != "correggi" or data_corretta is not None or self.tipo_relazione):
            raise DatiNonValidi("«valore_corretto» vale solo per correggere un ruolo o un titolo")
        self.rt = None
        if esito == "correggi" and data_corretta is None and self.valore_corretto is None:
            if not self.tipo_relazione:
                raise DatiNonValidi("per correggere serve il tipo di relazione giusto")
            self.rt = tipo_del_vocabolario(self.tipo_relazione)
            if self.rt is None:
                raise DatiNonValidi(f"tipo di relazione sconosciuto: {self.tipo_relazione}")

    def _motivo_mancante(self, tipo: str) -> str | None:
        if self.motivazione:
            return None
        if tipo in MOTIVO_SEMPRE:
            return "serve una motivazione"
        if self.esito == "rifiuta":
            return "per rifiutare serve una motivazione"
        if self.esito == "correggi":
            return "per correggere serve una nota"
        return None

    def _non_si_corregge(self, tipo: str) -> str | None:
        """Perché questa correzione non vale per un tipo; None se vale o se non si sta correggendo."""
        if self.esito != "correggi":
            return None
        if self.data_corretta is not None:
            return None if tipo == "data" else "tratto e data si correggono solo in una data"
        if self.valore_corretto is None:
            return None if tipo == "relazione" else "si corregge il tipo solo di una relazione"
        if tipo not in attributi.GENERI:
            return "si correggono così solo i ruoli e i titoli"
        return None if self.valore_corretto in attributi.vocabolario(tipo) else (
            "ruolo sconosciuto" if tipo == "partecipazione" else "titolo sconosciuto")

    def _oggetti(self, tipo: str, ids: list[int]) -> dict[int, object]:
        f = Filtri(tipi=(tipo,), stato="")
        qs = queryset(tipo, f, self.utente)
        return {} if qs is None else {o.pk: o for o in qs.filter(pk__in=ids)}

    def applica(self, per: dict[str, list[int]], prova: bool = False) -> dict:
        decise: list[str] = []
        errori: list[dict] = []
        per_tipo: dict[str, dict[str, int]] = {}
        relazioni_cambiate = False
        conflitti_aperti = set() if prova else _conflitti_aperti()
        for tipo in TIPI:
            ids = per.get(tipo)
            if not ids:
                continue
            conto = per_tipo.setdefault(tipo, {"decise": 0, "saltate": 0})

            def salta(pk: int, perche: str, tipo=tipo, conto=conto):
                errori.append({"voce": chiave(tipo, pk), "errore": perche})
                conto["saltate"] += 1

            if motivo := self._non_si_corregge(tipo):
                for pk in ids:
                    salta(pk, motivo)
                continue
            if self.data_corretta is not None and len(ids) > 1:
                for pk in ids:
                    salta(pk, "le date si correggono una per volta")
                continue
            if motivo := self._motivo_mancante(tipo):
                for pk in ids:
                    salta(pk, motivo)
                continue
            oggetti = self._oggetti(tipo, ids)
            if tipo in FATTOIDI:
                relazioni_cambiate |= self._fattoidi(tipo, ids, oggetti, prova, decise, salta, conto)
                continue
            for pk in ids:
                o = oggetti.get(pk)
                if o is None:
                    salta(pk, "voce inesistente")
                    continue
                stato = stato_di(tipo, getattr(o, _CAMPO_STATO[tipo]))
                if stato != "attesa":
                    salta(pk, f"è già {stato}")
                    continue
                if prova:
                    if self.data_corretta is not None:
                        try:
                            leggi_correzione(o, self.data_corretta)
                        except ValueError as exc:
                            salta(pk, messaggio(exc))
                            continue
                    conto["decise"] += 1
                    decise.append(chiave(tipo, pk))
                    continue
                try:
                    with transaction.atomic():
                        self._uno(tipo, o)
                except (ValueError, citazioni.PropostaError) as exc:
                    salta(pk, messaggio(exc))
                    continue
                conto["decise"] += 1
                decise.append(chiave(tipo, pk))
        if relazioni_cambiate and not prova:
            multilivello._invalida()
        # rimesso a posto un punto se ne chiudono altri, che non sono tra le voci decise: chi guarda l'elenco li vede uscire
        chiuse = {chiave("conflitto", pk) for pk in conflitti_aperti - _conflitti_aperti()} - set(decise) if conflitti_aperti else set()
        # e le proposte dei moduli che queste decisioni hanno superato (REQ-ARR-38): alla fine, perché possono essere tra le voci
        if not prova and any(per_tipo.get(t, {}).get("decise") for t in SUPERANO):
            chiuse |= {chiave(tipo, pk) for tipo, ids in togli_superate().items() for pk in ids}
        return {"decise": decise, "errori": errori, "per_tipo": per_tipo, "prova": prova, "chiuse": sorted(chiuse)}

    def _uno(self, tipo: str, o) -> None:
        accetta = self.esito == "accetta"
        if tipo == "conflitto":
            decidi_conflitto(o, self.utente, accetta, self.motivazione)
        elif tipo == "scheda":
            applica_proposta(o, self.utente, accetta, self.motivazione)
        elif tipo == "citazione":
            citazioni.decidi(o, self.utente, accetta, self.motivazione)
        elif tipo == "data":
            decidi_data(o, self.utente, accetta or self.data_corretta is not None, self.motivazione, self.data_corretta)
        elif tipo == "wikidata":
            decidi_dato(o, self.utente, accetta, self.motivazione)
        elif tipo == "concordanza":
            decidi_concordanza(o, self.utente, accetta, self.motivazione,
                               self.relazione_concordanza if accetta else None)

    def _fattoidi(self, tipo, ids, oggetti, prova, decise, salta, conto) -> bool:
        buone = []
        for pk in ids:
            r = oggetti.get(pk)
            if r is None:
                salta(pk, f"{tipo} inesistente o di una fonte non in uso")
            elif r.status not in _STATI_FATTOIDE["attesa"]:
                salta(pk, f"è già {stato_di(tipo, r.status)}")
            elif self.valore_corretto is not None and getattr(r, attributi.campo(tipo)) == self.valore_corretto:
                salta(pk, "ha già questo ruolo" if tipo == "partecipazione" else "ha già questo titolo")
            elif self.rt is not None and (self.rt.oggetto == "luogo") != (r.obj.kind == "place"):
                salta(pk, f"«{self.rt.label}» vuole come oggetto "
                          f"{'un luogo' if self.rt.oggetto == 'luogo' else 'una persona o un gruppo'}")
            elif self.rt is not None and r.relation_type_id == self.rt.pk:
                salta(pk, "ha già questo tipo")
            else:
                buone.append(pk)
        conto["decise"] += len(buone)
        decise.extend(chiave(tipo, pk) for pk in buone)
        if prova or not buone:
            return False
        stato = {"accetta": ReviewStatus.VALIDATED, "rifiuta": ReviewStatus.REJECTED, "correggi": ReviewStatus.CORRECTED}
        campi = {"status": stato[self.esito], "nota": self.motivazione, "decisa_da": self.utente,
                 "decisa_il": timezone.now()}
        if self.rt is not None:
            campi["relation_type"] = self.rt
            campi["tipo_proposto"] = Coalesce("tipo_proposto", "relation_type")      # il modulo non lo ripropone
        if self.valore_corretto is not None:
            campi[attributi.campo(tipo)] = self.valore_corretto
            # resta la prima lettura, quella del modulo
            campi["valore_proposto"] = Case(When(valore_proposto="", then=F(attributi.campo(tipo))), default=F("valore_proposto"))
        with transaction.atomic():
            Factoid.objects.filter(pk__in=buone, status__in=_STATI_FATTOIDE["attesa"]).update(**campi)
            chiudi_superati(self.utente, self.motivazione, fattoide__in=buone)
        return tipo == "relazione"                   # partecipazioni e titoli non entrano nelle reti


def _conflitti_aperti() -> set[int]:
    return set(Conflitto.objects.filter(stato=Conflitto.Stato.APERTO).values_list("pk", flat=True))


def scelte_dai_filtri(f: Filtri, utente) -> dict[str, list[int]]:
    """Le voci in attesa che rispondono ai filtri, per decidere «tutte quelle dei filtri»."""
    f = Filtri(**{**f.__dict__, "stato": "attesa", "errori": []})
    per, n = {}, 0
    for tipo in TIPI:
        qs = queryset(tipo, f, utente)
        if qs is None:
            continue
        ids = list(qs.values_list("pk", flat=True)[:MASSIMO_IN_BLOCCO + 1 - n])
        n += len(ids)
        if ids:
            per[tipo] = ids
        if n > MASSIMO_IN_BLOCCO:
            raise DatiNonValidi(f"più di {MASSIMO_IN_BLOCCO} voci: restringi i filtri")
    return per


def da_decidere() -> dict:
    """Quante voci aspettano un amministratore, per tipo: il numero sulla voce del menu (REQ-UI-32)."""
    out = citazioni.da_decidere()
    out.pop("totale", None)
    out["wikidata"] = DatoEsterno.objects.filter(archivio__in=ARCHIVI_ESTERNI, stato=DatoEsterno.Stato.PROPOSTA).exclude(
        tipo=DatoEsterno.Tipo.PRESENZA).count()
    in_uso = id_in_uso()
    out["conflitti"] = Conflitto.objects.filter(stato=Conflitto.Stato.APERTO, versione_id__in=in_uso).count()
    out["concordanze"] = Concordanza.objects.filter(stato=Concordanza.Stato.PROPOSTA, documento_a__version_id__in=in_uso,
                                                    documento_b__version_id__in=in_uso).count()
    out["relazioni"] = multilivello.tra_schede_diverse(multilivello.relazioni({})).filter(status__in=_STATI_DI["relazione"]["attesa"]).count()
    for nome, tipo in (("partecipazioni", "partecipazione"), ("titoli", "titolo")):
        out[nome] = attributi.fattoidi(tipo).filter(status__in=_STATI_FATTOIDE["attesa"]).count()
    return {**out, "totale": sum(out.values())}
