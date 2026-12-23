"""Controlli sull'identità delle schede dentro l'intera base (REQ-VAL-51), oltre a quelli di ``apps.quality.portal``.

- ``doppione_stessa_fonte``: due schede della stessa fonte sono forse la stessa persona, lo stesso luogo o lo stesso
  gruppo. Le persone con ``rfm.doppioni``, i luoghi e i gruppi con ``rfm.abbinamento_luoghi``. È la metà «identità
  divise» di REQ-VAL-22; l'altra metà, più persone in una scheda sola, è in ``apps.quality.unite``.
- ``identificativi_in_contrasto``: una scheda, con le sue varianti, porta due identificativi diversi dello stesso
  archivio. Di solito due persone o due luoghi uniti per errore, o un'identificazione sbagliata.

Contano solo le versioni in uso delle fonti attive e le menzioni non rifiutate. Una coppia già proposta come unione, in
attesa o rifiutata, o nata da una scheda divisa, non si ripete qui: si decide una volta sola.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict

from apps.factoids.models import Mention, ReviewStatus
from apps.prosopography.divisioni import coppie_divise
from apps.prosopography.models import Entity, ExternalId, Proposta
from apps.quality.controls import Finding
from apps.quality.portal import BASE, _canonica
from rfm import abbinamento, abbinamento_luoghi, doppioni
from rfm.regesta import geonames_id

#: archivi che danno un solo identificativo a ogni persona o luogo; VIAF no, perché raggruppa schede di biblioteche
#: diverse e ne ha spesso più d'una per la stessa persona
UNIVOCI = {"wikidata": "Wikidata", "geonames": "GeoNames", "pleiades": "Pleiades", "gnd": "GND"}
#: «identita» che i connettori scrivono sulle schede ricavate dal testo; le altre sono voci di un indice
DAL_TESTO = {"nome pieno", "document_key", "corpus_key", "mention"}
COSA = {"person": "la stessa persona", "place": "lo stesso luogo", "group": "lo stesso gruppo"}
SOGLIA_LUOGHI = .6


def _codice(archivio: str, valore: str) -> str:
    """La parte che identifica: Wikidata e GeoNames si scrivono con URI diversi per la stessa voce."""
    if archivio == "geonames":
        return geonames_id(valore) or valore
    return valore.rstrip("/").rsplit("/", 1)[-1]


def _padri() -> dict[int, int]:
    return dict(Entity.objects.filter(merged_into__isnull=False).values_list("pk", "merged_into"))


def _identificativi(padri: dict[int, int]) -> dict[int, dict[str, dict[str, int]]]:
    """Scheda principale → archivio → codice → scheda (principale o variante) che lo porta."""
    out: dict[int, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(dict))
    for eid, archivio, valore in (ExternalId.objects.filter(ignored=False, scheme__in=UNIVOCI).order_by("pk")
                                  .values_list("entity_id", "scheme", "value")):
        out[_canonica(eid, padri)][archivio].setdefault(_codice(archivio, valore), eid)
    return out


def identificativi_in_contrasto() -> list[Finding]:
    padri = _padri()
    trovate = [(pk, archivio, codici) for pk, per_archivio in _identificativi(padri).items()
               for archivio, codici in per_archivio.items() if len(codici) > 1]
    schede = Entity.objects.in_bulk({pk for pk, _a, _c in trovate} | {e for *_x, c in trovate for e in c.values()})
    out = []
    for pk, archivio, codici in sorted(trovate, key=lambda t: (t[0], t[1])):
        unite = sorted({schede[e].label for e in codici.values() if e != pk})
        out.append(Finding(
            # l'archivio sta nell'oggetto perché la stessa scheda può avere un contrasto in Wikidata e uno in GeoNames
            rule="identificativi_in_contrasto", level=BASE, target=f"entita-{pk}, {archivio}",
            message=f"«{schede[pk].label}» ha {len(codici)} identificativi {UNIVOCI[archivio]} diversi: "
                    f"{', '.join(sorted(codici))}"
                    + (f"; vengono anche da schede unite a questa: {', '.join(f'«{x}»' for x in unite)}" if unite else ""),
            evidence={"entita": pk, "archivio": archivio, "identificativi": sorted(codici),
                      "schede": {c: e for c, e in sorted(codici.items())}}))
    return out


class _Fonte:
    """Ciò che una fonte dice delle sue schede, letto dalle menzioni della versione in uso."""

    def __init__(self):
        self.frasi: dict[int, set[int]] = defaultdict(set)      # scheda → frasi
        self.schede: dict[int, set[int]] = defaultdict(set)     # frase → schede
        self.anni: dict[int, tuple[int, int]] = {}
        self.forme: dict[int, set[str]] = defaultdict(set)

    def aggiungi(self, scheda: int, frase: int, forma: str, da, a) -> None:
        self.frasi[scheda].add(frase)
        self.schede[frase].add(scheda)
        self.forme[scheda].add(forma)
        if da or a:
            x, y = (da or a).year, (a or da).year
            prima = self.anni.get(scheda, (x, y))
            self.anni[scheda] = (min(x, prima[0]), max(y, prima[1]))

    def accanto(self, scheda: int) -> set[int]:
        return {x for f in self.frasi[scheda] for x in self.schede[f]} - {scheda}


def stessa_fonte(params: dict) -> list[Finding]:
    """Coppie di schede della stessa fonte che sono forse una sola. L'opzione ``stessa_fonte`` dice quali segnalare:
    solo le «probabili» (predefinito), anche le «possibili», o nessuna."""
    quali = params.get("stessa_fonte", "probabili")
    if quali == "no":
        return []
    from apps.sources.versioni import versioni_in_uso
    padri = _padri()
    schede = {e.pk: e for e in Entity.objects.filter(merged_into__isnull=True)
              .only("pk", "kind", "label", "attrs", "latitude", "longitude") if not e.attrs.get("escluso_dalle_reti")}
    esterni = {pk: {a: set(c) for a, c in per.items()} for pk, per in _identificativi(padri).items()}
    nomi = {pk: abbinamento.analizza(e.label) for pk, e in schede.items() if e.kind == "person"}
    gia = {frozenset((_canonica(a, padri), _canonica(b, padri))) for a, b in
           Proposta.objects.filter(tipo="unisci", bersaglio__isnull=False).exclude(stato=Proposta.Stato.ACCETTATA)
           .values_list("entita_id", "bersaglio_id")} | coppie_divise()
    trovate: dict[tuple[int, int], tuple] = {}                   # la stessa coppia in più fonti: la prova più forte
    fonti: dict[tuple[int, int], list[str]] = defaultdict(list)
    for v in versioni_in_uso():
        f = _Fonte()
        for eid, frase, forma, da, a in (
                Mention.objects.filter(segment__document__version=v).exclude(status=ReviewStatus.REJECTED)
                .values_list("entity_id", "segment_id", "surface", "segment__document__date_not_before",
                             "segment__document__date_not_after").iterator(chunk_size=5000)):
            pk = _canonica(eid, padri)
            if pk in schede:
                f.aggiungi(pk, frase, forma, da, a)
        for modulo, g in _persone(f, v.source.slug, schede, nomi, esterni, params) + _luoghi(f, v.source.slug, schede, esterni, params):
            if g.esito != "probabile" and quali != "tutte":
                continue
            k = tuple(sorted((g.a.id, g.b.id)))
            if frozenset(k) in gia:
                continue
            fonti[k].append(v.source.title)
            if k not in trovate or g.probabilita > trovate[k][1].probabilita:
                trovate[k] = (modulo, g)
    return [_anomalia(k, modulo, g, fonti[k], schede) for k, (modulo, g) in sorted(trovate.items())]


def _anomalia(k: tuple[int, int], modulo, g, fonti: list[str], schede: dict[int, Entity]) -> Finding:
    a, b = k
    persona = schede[a].kind == "person"
    descrivi = abbinamento.descrivi if persona else abbinamento_luoghi.descrivi
    return Finding(
        rule="doppione_stessa_fonte", level=BASE, target=f"entita-{a}, entita-{b}",
        severity="media" if persona and g.esito == "probabile" else "",
        message=f"Forse {COSA[schede[a].kind]} in due schede della stessa fonte: «{schede[a].label}» e "
                f"«{schede[b].label}» ({descrivi(g)}; in {', '.join(f'«{x}»' for x in fonti)})",
        evidence={"entita": [a, b], "etichette": [schede[a].label, schede[b].label], "probabilita": g.probabilita,
                  "esito": g.esito, "peso": g.peso, "campi": g.campi, "fonti": fonti,
                  "modulo": f"{modulo.MODULO} {modulo.VERSIONE}"})


def _persone(f: _Fonte, slug: str, schede, nomi, esterni, params) -> list[tuple]:
    voci = [doppioni.Interna(
        abbinamento.scheda(pk, {slug}, schede[pk].label, {nomi[x].chiave for x in f.accanto(pk) if x in nomi}, nome=nomi[pk]),
        frasi=f.frasi[pk], anni=f.anni.get(pk), indice=schede[pk].attrs.get("identita") not in DAL_TESTO,
        esterni=esterni.get(pk, {})) for pk in sorted(f.frasi) if pk in nomi]
    return [(doppioni, g) for g in doppioni.cerca(voci, float(params.get("soglia_probabile", .9)),
                                                  float(params.get("soglia_possibile", .5)), params.get("m"))]


def _luoghi(f: _Fonte, slug: str, schede, esterni, params) -> list[tuple]:
    voci = []
    for pk in sorted(f.frasi):
        e = schede[pk]
        if e.kind in ("place", "group"):
            voci.append(abbinamento_luoghi.Voce(pk, e.kind, e.label, nomi=set(f.forme[pk]), fonti={slug},
                                                esterni=esterni.get(pk, {}), lat=e.latitude, lon=e.longitude,
                                                compagni=f.accanto(pk)))
    giudizi = abbinamento_luoghi.giudica(voci, SOGLIA_LUOGHI,
                                         distanza_massima=float(params.get("distanza_massima_km", 50)))
    # con un identificativo in comune la coppia è già un'anomalia «identificativo_condiviso_portale»
    return [(abbinamento_luoghi, g) for g in giudizi if not any(c["campo"] == "identificativi" for c in g.campi)]
