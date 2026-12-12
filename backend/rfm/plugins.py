"""Registro dei plugin: connettori, moduli di arricchimento, regole, misure.

Ogni plugin dichiara nome, versione e riferimenti bibliografici dei metodi.
Aggiungere una fonte significa registrare un nuovo connettore, senza toccare
il resto del sistema.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

CONFIG_DIR = Path(__file__).parent / "config"


@dataclass
class PluginInfo:
    kind: str                      # connector | enricher | rule | measure
    name: str
    version: str
    factory: Callable
    description: str = ""
    references: list[str] = field(default_factory=list)


_REGISTRY: dict[tuple[str, str], PluginInfo] = {}


def register(info: PluginInfo) -> PluginInfo:
    _REGISTRY[(info.kind, info.name)] = info
    return info


def get(kind: str, name: str) -> PluginInfo:
    try:
        return _REGISTRY[(kind, name)]
    except KeyError:
        known = ", ".join(n for k, n in _REGISTRY if k == kind) or "nessuno"
        raise KeyError(f"Plugin {kind} '{name}' non registrato (disponibili: {known})") from None


def available(kind: str | None = None) -> list[PluginInfo]:
    return [p for (k, _), p in sorted(_REGISTRY.items()) if kind is None or k == kind]


# ---------------------------------------------------------------- built-in
def _textor():
    from rfm.connectors.textor import TextorConnector
    return TextorConnector(CONFIG_DIR / "textor.json")


register(PluginInfo(
    kind="connector", name="textor", version="0.2.0", factory=_textor,
    description="Edizioni TEI di Textor (CESURA): indice in standOff, menzioni con @ref e @sameAs",
    references=["Bradley e Short 2005", "Pasin e Bradley 2015"],
))


def _mezzogiorno():
    """Il gazetteer luoghi.xml e persone.xml si cercano nella cartella indicata da MSN_MEZZOGIORNO_AUTORITA
    (nelle impostazioni Django: MEZZOGIORNO_AUTHORITY_DIR) o accanto all'archivio della fonte."""
    import os
    from rfm.connectors.mezzogiorno import ENV_AUTHORITY, MezzogiornoConnector
    authority = os.environ.get(ENV_AUTHORITY)
    if not authority:
        try:                                        # import tardivo: rfm non dipende da Django
            from django.conf import settings
            authority = getattr(settings, "MEZZOGIORNO_AUTHORITY_DIR", None)
        except Exception:  # pragma: no cover - Django assente o non configurato
            authority = None
    return MezzogiornoConnector(CONFIG_DIR / "mezzogiorno-medievale.json", authority)


register(PluginInfo(
    kind="connector", name="mezzogiorno-medievale", version="0.2.0", factory=_mezzogiorno,
    description="Edizioni TEI P5 di Mezzogiorno medievale: un file per documento, provenienza prov-* (@ana, @resp, "
                "@cert), persone per @key, luoghi da luoghi.xml (Wikidata, GeoNames, coordinate), data come intervallo "
                "e clausola, tipologia, tradizione",
    references=["TEI Consortium, P5 Guidelines, cap. 13 e 21", "Bradley e Short 2005", "Winchester 1970",
                "Grossner, Janowicz e Keßler 2016", "Simon et al. 2016", "Brunner 1880", "Bresslau 1912-1931",
                "Pratesi 1979", "Cappelli 1930", "Stotz 1996-2004", "Ratcliffe 2000", "Library of Congress, EDTF 2019"],
))


def _coreference():
    from apps.sources.enrichment import apply_coreference_rule   # import tardivo: rfm non dipende da Django
    return apply_coreference_rule


register(PluginInfo(
    kind="enricher", name="coreferenza-regole", version="0.1.0", factory=_coreference,
    description="Menzioni inferite da regole dichiarative (es. «princeps» → Manfredi), separate da quelle della fonte",
    references=["Lee et al. 2013"],
))


def _relazioni():
    from apps.factoids.relazioni import applica   # import tardivo: rfm non dipende da Django
    return applica


register(PluginInfo(
    kind="enricher", name="relazioni-formule", version="0.1.0", factory=_relazioni,
    description="Relazioni tipizzate dalle formule del testo (parentela, uffici e signorie, origine) e atto come "
                "evento con luogo di emissione e destinatario; inferenze con regola, certezza e passo",
    references=["Bradley e Short 2005", "Pasin e Bradley 2015", "Chastang, Torres Aguilar e Tannier 2021",
                "Opitz et al. 2026", "Moraes Costa, Kröger e Popp 2026"],
))


def _wikidata():
    from apps.prosopography.wikidata import aggiorna   # import tardivo: rfm non dipende da Django
    return aggiorna


register(PluginInfo(
    kind="enricher", name="wikidata-biografie", version="0.1.0", factory=_wikidata,
    description="Date di nascita e morte, floruit, cariche, eventi e parentele delle persone identificate, con "
                "elemento, revisione, rango, riferimenti, precisione e calendario; parentele nuove come proposte "
                "per gli amministratori; i dati decisi restano quando si rilegge",
    references=["Vrandečić e Krötzsch 2014", "Piscopo et al. 2017", "Shenoy et al. 2022", "Dupin de Beyssat 2025",
                "Fantoli et al. 2026"],
))


def _abbinamento():
    from apps.quality.portal import duplicates   # import tardivo: rfm non dipende da Django
    return duplicates


register(PluginInfo(
    kind="rule", name="abbinamento-persone", version="0.1.0", factory=_abbinamento,
    description="Duplicati candidati tra fonti: persone confrontate su nome di battesimo (secondo la rarità), "
                "cognome o origine, titolo e persone citate accanto, con la probabilità stimata e il peso di "
                "ogni campo nell'evidenza; luoghi omonimi solo se vicini",
    references=["Fellegi e Sunter 1969", "Jaro 1989", "Winkler 1990", "Bhattacharya e Getoor 2007",
                "Keats-Rohan 1999", "Bloothooft 1998", "Mandemakers 2026"],
))


def _concordanze():
    from apps.sources.concordanze import proponi   # import tardivo: rfm non dipende da Django
    return proponi


register(PluginInfo(
    kind="enricher", name="concordanze-documenti", version="0.1.0", factory=_concordanze,
    description="Proposte di concordanza tra documenti di edizioni diverse (data, luogo di emissione, persone "
                "rare in comune, testo contenuto) da decidere da un amministratore; tavole di concordanza "
                "pubblicate importate con la loro fonte",
    references=["Broder 1997", "Fellegi e Sunter 1969"],
))


def _geo():
    from apps.prosopography.geo import enrich   # import tardivo: rfm non dipende da Django
    return enrich


register(PluginInfo(
    kind="enricher", name="geo-wikidata", version="0.1.0", factory=_geo,
    description="Coordinate dei luoghi con QID e senza coordinate dalla proprietà P625 di Wikidata; "
                "non sovrascrive le coordinate della fonte, dichiara modulo, data e certezza",
    references=["Vrandečić e Krötzsch 2014", "Grossner, Janowicz e Keßler 2016"],
))


def _regesta():
    from apps.prosopography.regesta import importa   # import tardivo: rfm non dipende da Django
    return importa


register(PluginInfo(
    kind="enricher", name="regesta-imperii", version="0.1.0", factory=_regesta,
    description="Presenze datate dei sovrani (luogo di emissione dei regesti dei Regesta Imperii, già "
                "localizzati nei dati di Müller-Crepon et al. 2025) nelle loro schede, con tappe, regesti "
                "incompatibili segnalati e collegamento ai luoghi per GeoNames, nome e distanza o vicinanza",
    references=["Westrich e Weber 2018", "Opitz, Born, Nastase e Pultar 2019",
                "Müller-Crepon, Neupert-Wentz, Kokkonen e Møller 2025"],
))


def _geonames():
    from apps.prosopography.regesta import collega_geonames   # import tardivo: rfm non dipende da Django
    return collega_geonames


register(PluginInfo(
    kind="enricher", name="geonames-wikidata", version="0.1.0", factory=_geonames,
    description="Identificativi GeoNames (P1566) da Wikidata per i luoghi con QID, accanto a quelli della fonte; "
                "una nuova lettura toglie solo quelli aggiunti dal modulo",
    references=["Vrandečić e Krötzsch 2014"],
))


def _robustness():
    from rfm import robustness
    return robustness


register(PluginInfo(
    kind="measure", name="robustezza-e-modello-nullo", version="0.1.0", factory=_robustness,
    description="Stabilità delle classifiche al variare delle scelte di costruzione e confronto con reti casuali "
                "che conservano menzioni per persona e persone per unità",
    references=["Kendall 1938", "Borgatti, Carley e Krackhardt 2006", "Strona et al. 2014",
                "Neal, Domagalski e Sagan 2021", "Guimerà, Sales-Pardo e Amaral 2004"],
))
