"""Registro dei plugin: connettori, moduli di arricchimento, regole, misure.

Ogni plugin dichiara nome, versione e riferimenti bibliografici dei metodi.
Aggiungere una fonte significa registrare un nuovo connettore, senza toccare
il resto del sistema.

Le **opzioni** (REQ-UI-30) sono le poche scelte che un amministratore può tarare dal pannello «Moduli», ciascuna
con un valore predefinito motivato: il valore salvato vale finché non lo si riporta al predefinito. ``rfm`` dichiara
le opzioni ma non le conserva: le legge e le salva il portale (``apps.sources.opzioni``).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from rfm.errori import DatiNonValidi
from rfm.gerarchia import ARCHIVI
from rfm.stili_anno import STILI

CONFIG_DIR = Path(__file__).parent / "config"


@dataclass(frozen=True)
class Opzione:
    """Una scelta tarabile di un modulo. ``tipo``: si/no, intero, numero, scelta (una tra ``scelte``) oppure ordine
    (tutte le ``scelte`` in un ordine di preferenza)."""
    chiave: str
    tipo: str
    etichetta: str
    predefinito: object
    aiuto: str = ""
    scelte: dict = field(default_factory=dict)      # valore → etichetta
    minimo: float | None = None
    massimo: float | None = None

    def come_dict(self) -> dict:
        return {"chiave": self.chiave, "tipo": self.tipo, "etichetta": self.etichetta, "predefinito": self.predefinito,
                "aiuto": self.aiuto, "scelte": [{"valore": k, "etichetta": v} for k, v in self.scelte.items()],
                "minimo": self.minimo, "massimo": self.massimo}

    def pulisci(self, v):
        """Il valore controllato e convertito; ``ValueError`` con un messaggio per il pannello."""
        if self.tipo == "si/no":
            if isinstance(v, bool):
                return v
            raise DatiNonValidi(f"{self.etichetta}: serve sì o no")
        if self.tipo in ("intero", "numero"):
            try:
                n = int(v) if self.tipo == "intero" else float(v)
            except (TypeError, ValueError):
                raise DatiNonValidi(f"{self.etichetta}: serve un numero") from None
            if isinstance(v, bool) or (self.tipo == "intero" and float(v) != n):
                raise DatiNonValidi(f"{self.etichetta}: serve un numero intero")
            if (self.minimo is not None and n < self.minimo) or (self.massimo is not None and n > self.massimo):
                raise DatiNonValidi(f"{self.etichetta}: tra {self.minimo:g} e {self.massimo:g}")
            return n
        if self.tipo == "scelta":
            if v not in self.scelte:
                raise DatiNonValidi(f"{self.etichetta}: scelta non prevista ({v})")
            return v
        if self.tipo == "ordine":
            if not isinstance(v, list) or sorted(v) != sorted(self.scelte):
                raise DatiNonValidi(f"{self.etichetta}: servono tutte le voci, ciascuna una volta")
            return list(v)
        raise DatiNonValidi(f"{self.etichetta}: tipo di opzione sconosciuto")


@dataclass
class PluginInfo:
    kind: str                      # connector | enricher | rule | measure
    name: str
    version: str
    factory: Callable
    description: str = ""
    references: list[str] = field(default_factory=list)
    opzioni: list[Opzione] = field(default_factory=list)
    documentazione: str = ""       # pagina della documentazione, es. docs/abbinamento.md

    def predefinite(self) -> dict:
        return {o.chiave: o.predefinito for o in self.opzioni}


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
    kind="connector", name="textor", version="0.3.0", factory=_textor,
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
    kind="connector", name="mezzogiorno-medievale", version="0.5.0", factory=_mezzogiorno,
    description="Edizioni TEI P5 di Mezzogiorno medievale: un file per documento, provenienza prov-* (@ana, @resp, "
                "@cert), persone per @key, luoghi da luoghi.xml (Wikidata, GeoNames, coordinate), data come intervallo "
                "e clausola, tipologia, tradizione",
    references=["TEI Consortium, P5 Guidelines, cap. 13 e 21", "Bradley e Short 2005", "Winchester 1970",
                "Grossner, Janowicz e Keßler 2016", "Simon et al. 2016", "Brunner 1880", "Bresslau 1912-1931",
                "Pratesi 1979", "Cappelli 1930", "Stotz 1996-2004", "Ratcliffe 2000", "Library of Congress, EDTF 2019"],
    documentazione="docs/connettore-mezzogiorno.md",
    opzioni=[
        Opzione("persone_nomi_pieni", "scelta", "Persone con cognome, origine o titolo", "edizione",
                "«Riccardi de Rebursa» o «Karolus rex» in più documenti della stessa edizione: con «una scheda per "
                "edizione» stesso nome di battesimo e stessa aggiunta (o, senza aggiunta, stesso titolo) sono la "
                "stessa persona; con «una scheda per documento» restano separate. Vale dalla prossima importazione "
                "o rielaborazione.",
                {"edizione": "una scheda per edizione", "documento": "una scheda per documento"}),
        Opzione("persone_nomi_nudi", "scelta", "Persone con il solo nome di battesimo", "documento",
                "«Roberto», «Philippo»: un nome senza cognome, epiteti o ruoli non basta a dire che è la stessa "
                "persona. Con «una scheda per documento» lo stesso nome nello stesso documento è la stessa persona "
                "(record linkage nominale entro il documento: Winchester 1970); con «una scheda per menzione» ogni "
                "occorrenza è a sé. Non si uniscono mai tra documenti o fonti.",
                {"documento": "una scheda per documento", "menzione": "una scheda per menzione"}),
        Opzione("identifica_nomi_singoli", "si/no", "Identificare un nome di una sola parola con persone.xml", True,
                "Solo con una regola di contesto dichiarata (per esempio «Karolus» accanto a «rex» è Carlo I): il "
                "ruolo vicino fa le veci dell'aggiunta. Spento, un nome di una parola non si identifica mai."),
        Opzione("finestra_contesto", "intero", "Ampiezza del contesto delle regole (caratteri)", 60,
                "Quanti caratteri prima e dopo il nome guardano le regole di contesto.", minimo=10, massimo=400),
        Opzione("luoghi_controllo_forme", "scelta", "Persone marcate con un nome di luogo: con che cosa si confrontano",
                "all", "Con «nome italiano e forme attestate» si trovano più errori (es. «Forchalquerii» marcato come "
                "persona), con qualche falso allarme sulle forme latine flesse; con «solo il nome italiano» meno "
                "segnalazioni.", {"all": "nome italiano e forme attestate", "label": "solo il nome italiano"}),
    ],
))


def _openmgh():
    from rfm.connectors.openmgh import OpenMGHConnector
    return OpenMGHConnector(CONFIG_DIR / "openmgh.json")


register(PluginInfo(
    kind="connector", name="openmgh", version="0.1.0", factory=_openmgh,
    description="Volumi openMGH dei Monumenta Germaniae Historica in TEI P5: opere per sezioni e diplomi con data e luogo "
                "dell'editore, redazioni in colonne parallele separate, pagina e riga della stampa per ogni frase; i file "
                "non marcano nomi, quindi nessuna menzione",
    references=["TEI Consortium, P5 Guidelines, cap. 3 e 15", "Library of Congress, EDTF 2019"],
    documentazione="docs/connettore-openmgh.md",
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
    description="Relazioni tipizzate dalle formule del testo (parentela, fedeltà, gruppi, uffici e signorie, origine, possesso e "
                "presenza nei luoghi) e atto come evento con luogo di emissione e partecipanti per ruolo; inferenze con regola, certezza e passo",
    references=["Bradley e Short 2005", "Pasin e Bradley 2015", "Chastang, Torres Aguilar e Tannier 2021",
                "Opitz et al. 2026", "Moraes Costa, Kröger e Popp 2026", "Fernández-Aceves 2017"],
))


def _wikidata():
    from apps.prosopography.wikidata import aggiorna   # import tardivo: rfm non dipende da Django
    return aggiorna


register(PluginInfo(
    kind="enricher", name="wikidata-biografie", version="0.2.0", factory=_wikidata,
    description="Date di nascita e morte, floruit, cariche, eventi, parentele e identificativi VIAF e GND delle "
                "persone identificate, con elemento, revisione, rango, riferimenti, precisione e calendario; ciò che "
                "manca alla base, tranne le date, come proposta per gli amministratori; i dati decisi restano quando si rilegge",
    references=["Vrandečić e Krötzsch 2014", "Piscopo et al. 2017", "Shenoy et al. 2022", "Dupin de Beyssat 2025",
                "Fantoli et al. 2026"],
))


def _norman_sicily():
    from apps.prosopography.normansicily import aggiorna   # import tardivo: rfm non dipende da Django
    return aggiorna


register(PluginInfo(
    kind="enricher", name="norman-sicily", version="0.1.0", factory=_norman_sicily,
    description="Date di nascita e morte, titoli e parentele dal Norman Sicily Project (Hayes e Hayes, CC BY 4.0) per "
                "le persone con lo stesso identificativo Wikidata; parentele nuove come proposte per gli "
                "amministratori; i dati decisi restano quando si rilegge",
    references=["Norman Sicily Project (Hayes e Hayes), insieme di dati del 5 novembre 2026"],
    documentazione="docs/norman-sicily.md",
))


def _abbinamento():
    from apps.quality.portal import duplicates   # import tardivo: rfm non dipende da Django
    return duplicates


register(PluginInfo(
    kind="rule", name="abbinamento-persone", version="0.3.0", factory=_abbinamento,
    description="Duplicati candidati tra fonti: persone confrontate su nome di battesimo (secondo la rarità), "
                "cognome o origine, titolo e persone citate accanto, con la probabilità stimata e il peso di "
                "ogni campo nell'evidenza; luoghi omonimi solo se vicini. Cerca anche le schede doppie dentro la stessa "
                "fonte (rfm.doppioni)",
    references=["Fellegi e Sunter 1969, doi:10.1080/01621459.1969.10501049", "Jaro 1989, doi:10.1080/01621459.1989.10478785",
                "Winkler 1990", "Bhattacharya e Getoor 2007", "Keats-Rohan 1999", "Bloothooft 1998",
                "Mandemakers 2026"],
    documentazione="docs/abbinamento.md",
    opzioni=[
        Opzione("soglia_probabile", "numero", "Soglia di «probabile»", 0.9,
                "Probabilità sopra la quale una coppia è «probabilmente la stessa persona» (gravità media in revisione).",
                minimo=0.5, massimo=0.999),
        Opzione("soglia_possibile", "numero", "Soglia di «possibile»", 0.5,
                "Probabilità sopra la quale una coppia si segnala come possibile duplicato.", minimo=0.05, massimo=0.99),
        Opzione("nomi_nudi", "scelta", "Nomi senza cognome, epiteti o ruoli", "esclusi",
                "«Carlo» e «Carlo I d'Angiò», o due «Roberto»: un nome di battesimo da solo non dice chi è. Con "
                "«mai proposti» la coppia non diventa un duplicato candidato; con «al più possibili» si segnala ma "
                "non oltre «possibile».", {"esclusi": "mai proposti", "possibili": "al più possibili"}),
        Opzione("stessa_fonte", "scelta", "Schede doppie dentro la stessa fonte", "probabili",
                "La stessa persona, luogo o gruppo in due schede della stessa edizione: diventano anomalie della "
                "revisione, da unire o tenere distinte. Le «possibili» sono di più e più spesso sbagliate.",
                {"probabili": "solo le probabili", "tutte": "anche le possibili", "no": "non cercarle"}),
        Opzione("piu_persone", "scelta", "Più persone in una scheda sola", "tutti",
                "Una scheda attestata per più anni di una vita, o con attestazioni divise in gruppi lontani negli anni e "
                "senza un luogo o una persona in comune: diventa un'anomalia della revisione, da dividere o lasciare com'è.",
                {"tutti": "arco di anni e gruppi separati", "arco": "solo l'arco di anni", "no": "non cercarle"}),
        Opzione("verso_unione", "ordine", "Quale scheda resta principale quando si uniscono", 
                ["lingua", "identificativi", "menzioni", "fonti", "anzianita"],
                "I criteri, nell'ordine: il primo che distingue le due schede decide. Vale quando un amministratore "
                "sceglie «unire» in revisione e per l'unione automatica.",
                {"lingua": "nome nella lingua preferita", "identificativi": "con identificativi esterni (Wikidata, VIAF…)",
                 "menzioni": "con più menzioni", "fonti": "in più fonti", "anzianita": "creata prima"}),
        Opzione("lingua_preferita", "scelta", "Lingua preferita per il nome della scheda principale", "italiano",
                "La forma italiana («Carlo I d'Angiò») è quella che lo storico cerca; la latina («Karolus») resta tra "
                "le forme della scheda.", {"italiano": "italiano", "latino": "latino"}),
        Opzione("unione_automatica", "si/no", "Unire da sole le coppie molto probabili", False,
                "Spenta, decide sempre un amministratore. Accesa, le coppie sopra la soglia qui sotto, con nome "
                "pieno su entrambe le schede, si uniscono al controllo successivo con il verso dei criteri; ogni "
                "unione resta nella storia della scheda e si annulla dalla scheda."),
        Opzione("soglia_unione_automatica", "numero", "Soglia dell'unione automatica", 0.99, "", minimo=0.9, massimo=0.9999),
    ],
))


def _gerarchia():
    from rfm.gerarchia import prevalenti
    return prevalenti


register(PluginInfo(
    kind="rule", name="gerarchia-archivi", version="0.1.0", factory=_gerarchia,
    description="Quale data di nascita, morte o attività vale quando più archivi esterni ne danno: quella del primo "
                "archivio nell'ordine scelto, gli altri dove il primo tace. Le schede mostrano sempre i dati di tutti",
    references=["Dupin de Beyssat 2025", "Piscopo et al. 2017", "Norman Sicily Project (Hayes e Hayes)"],
    documentazione="docs/gerarchia-archivi.md",
    opzioni=[
        Opzione("ordine", "ordine", "Ordine degli archivi per le date", list(ARCHIVI),
                "Il primo che dà la data vale in «solo persone in vita», nei controlli e tra schede omonime. Il Norman "
                "Sicily Project è un progetto di ricerca sui Normanni, Wikidata è generale e collaborativo.", ARCHIVI),
    ],
))


def _confronto():
    from apps.prosopography.confronto import confronta   # import tardivo: rfm non dipende da Django
    return confronta


register(PluginInfo(
    kind="enricher", name="confronto-fonte-schede", version="0.2.0", factory=_confronto,
    description="Confronta le persone, i luoghi e i gruppi di una fonte con tutte le schede del portale: propone "
                "unioni e identificazioni (stessa persona, stesso luogo o stesso gruppo in un'altra scheda, della "
                "stessa fonte o di altre) e segnala i probabili errori di individuazione (nomi di luogo, etnici, "
                "istituzioni o parole comuni marcati come persone); tutto diventa una proposta da decidere",
    references=["Fellegi e Sunter 1969, doi:10.1080/01621459.1969.10501049", "Bhattacharya e Getoor 2007",
                "Keats-Rohan 1999", "Winchester 1970", "Winkler 1990", "Christen 2012"],
    documentazione="docs/abbinamento.md",
    opzioni=[
        Opzione("soglia_proposta", "numero", "Probabilità minima per proporre un'unione", 0.6,
                "Le coppie sotto questa probabilità non diventano proposte.", minimo=0.3, massimo=0.999),
        Opzione("anche_possibili", "si/no", "Proporre anche le coppie solo «possibili»", False,
                "Spento, si propongono solo le coppie «probabili», con un altro campo che concorda oltre al nome. "
                "Acceso, anche quelle che si reggono sulle persone citate accanto: più proposte, più da scartare."),
        Opzione("stessa_fonte", "si/no", "Confrontare anche le schede della stessa fonte", True,
                "Utile per le schede rimaste separate documento per documento."),
        Opzione("errori_individuazione", "si/no", "Segnalare i probabili errori di individuazione", True,
                "Persone il cui nome è un luogo del portale, un etnico o una parola comune (es. «Cisterciensis», "
                "«Napoli»): diventano proposte di esclusione dalle reti. Le parole comuni e gli etnici sono nella tavola "
                "«non_persone» di config/nomi.json, che si può ampliare."),
        Opzione("luoghi_e_gruppi", "si/no", "Confrontare anche luoghi e gruppi", True,
                "Nomi e forme ricondotti alla stessa grafia e senza desinenza («Lucerie», «Lucera»), identificativi "
                "esterni, distanza tra le coordinate, schede citate accanto e membri comuni dei gruppi."),
        Opzione("distanza_massima_km", "numero", "Distanza oltre la quale due luoghi omonimi sono diversi (km)", 50,
                "Due luoghi con coordinate più lontane di così non si propongono, salvo un identificativo comune.",
                minimo=1, massimo=500),
    ],
))


def _non_marcati():
    from apps.sources.non_marcate import cerca   # import tardivo: rfm non dipende da Django
    return cerca


register(PluginInfo(
    kind="enricher", name="non-marcati", version="0.3.0", factory=_non_marcati,
    description="Cerca in una fonte i nomi di persone, luoghi e gruppi già noti al portale ma non marcati, e ne fa "
                "menzioni inferite da convalidare; impara dalle edizioni già marcate a riconoscere anche nomi mai visti, "
                "e li propone; cerca le date scritte nel testo e non marcate (anno, mese, giorno, "
                "indizione) e le propone come date dei passi",
    references=["Nadeau e Sekine 2007, doi:10.1075/li.30.1.03nad", "Collins 2002, doi:10.3115/1118693.1118694",
                "Cappelli 1930", "Pratesi 1979",
                "TEI P5 §13.4 (att.datable)", "stili dell'anno: docs/stili-anno.md"],
    documentazione="docs/non-marcati.md",
    opzioni=[
        Opzione("nomi", "si/no", "Cercare i nomi non marcati", True,
                "Solo forme già lette nelle fonti, di una sola scheda, di almeno quattro lettere; per le persone solo "
                "nomi pieni. Diventano menzioni inferite, fuori dalle reti finché non si convalidano."),
        Opzione("nomi_nuovi", "si/no", "Cercare anche nomi mai visti", True,
                "Impara dalle edizioni già marcate come si presenta un nome e propone quelli che nessuna fonte ha ancora "
                "marcato, una proposta per nome, da decidere in Amministrazione → Proposte. Aggiunge da uno a pochi "
                "minuti."),
        Opzione("precisione_minima", "numero", "Quota minima di nomi mai visti giusti", 0.7,
                "Prima di proporre, il modulo si mette alla prova sulle edizioni marcate e tiene solo i punteggi con cui "
                "almeno questa quota era giusta. Più alta: meno proposte, più sicure. Un tipo che non ci arriva non si "
                "propone.", minimo=0.5, massimo=0.99),
        Opzione("date", "si/no", "Cercare le date non marcate", True,
                "Anno dopo una formula («anno Domini», «anno ab incarnatione», «nel»), in cifre, numeri romani o "
                "parole latine, con giorno, mese e indizione della stessa clausola; date in italiano dei regesti."),
        Opzione("anno_minimo", "intero", "Anno più antico accettato", 500, "", minimo=1, massimo=2000),
        Opzione("anno_massimo", "intero", "Anno più recente accettato", 1600, "", minimo=1, massimo=2100),
        Opzione("stile_indizione", "scelta", "Stile dell'indizione per il controllo", "bizantina",
                "L'indizione citata si confronta con quella della data trovata: se concorda la certezza sale, se "
                "discorda scende.", scelte={"bizantina": "bizantina (1° settembre)", "bedana": "bedana (24 settembre)",
                                            "romana": "romana (1° gennaio)"}),
        Opzione("stile_anno", "scelta", "Stile dell'anno", "auto",
                "«Dal luogo e dalla cancelleria» converte solo dove uno studio attesta lo stile; se resta incerto la "
                "data è un intervallo. Scegliere uno stile solo per una fonte che lo usa ovunque: vale per ogni "
                "lancio finché non si cambia. Date in italiano e anni in cifre arabe non si convertono mai.",
                scelte={"auto": "dal luogo e dalla cancelleria", "come-scritto": "nessuna conversione",
                        **{k: v for k, v in STILI.items() if k != "moderno"}}),
    ],
))


def _disambiguazione():
    from apps.sources.disambiguazione import disambigua   # import tardivo: rfm non dipende da Django
    return disambigua


register(PluginInfo(
    kind="enricher", name="disambiguazione", version="0.1.0", factory=_disambiguazione,
    description="Quando un nome porta a più schede omonime, sceglie per ogni menzione quella che il contesto indica "
                "(data, schede citate accanto, titolo, distanza dagli altri luoghi, stesso documento), con probabilità, "
                "grado di certezza e prove; tutto diventa una proposta da decidere",
    references=["Shen, Wang e Han 2015, doi:10.1109/TKDE.2014.2327028",
                "Gale, Church e Yarowsky 1992, https://aclanthology.org/H92-1045/",
                "Bhattacharya e Getoor 2007, doi:10.1145/1217299.1217304"],
    documentazione="docs/disambiguazione.md",
    opzioni=[
        Opzione("soglia_proposta", "numero", "Probabilità minima per proporre una scheda", 0.75,
                "Sotto questa probabilità la menzione resta com'è e si conta tra le incerte.", minimo=0.5, massimo=0.999),
        Opzione("non_marcati", "si/no", "Cercare anche i nomi ambigui non marcati", True,
                "Sono quelli che «Nomi e date non marcati» scarta perché appartengono a più schede."),
    ],
))


def _tipo_citazioni():
    from apps.sources.tipo_citazioni import controlla   # import tardivo: rfm non dipende da Django
    return controlla


register(PluginInfo(
    kind="enricher", name="tipo-citazioni", version="0.1.0", factory=_tipo_citazioni,
    description="Per ogni citazione dice se il nome indica un gruppo, un luogo o una persona, dalla forma latina, dalle "
                "parole vicine e da ciò che l'elemento Wikidata della scheda è; dove il tipo della scheda è un altro, "
                "propone la scheda giusta per quella citazione",
    references=["TEI P5 §13.2 (orgName, placeName)", "Vrandečić e Krötzsch 2014", "Shenoy et al. 2022"],
    documentazione="docs/tipo-citazioni.md",
    opzioni=[
        Opzione("certezza_minima", "scelta", "Certezza minima per proporre", "medium",
                "Sotto questa certezza la citazione si conta tra le incerte e resta com'è.",
                scelte={"high": "alta", "medium": "media", "low": "bassa"}),
        Opzione("titoli", "si/no", "Proporre anche i popoli nei titoli", False,
                "«Rex Francorum» nomina un popolo, ma indica il regno: di norma non si tocca."),
        Opzione("wikidata", "si/no", "Leggere gli elementi Wikidata delle schede", True,
                "Dice che cosa è ogni scheda e come si chiamano gli abitanti. Senza, il modulo guarda solo il testo e "
                "chiama i gruppi nuovi con il nome latino."),
    ],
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


def _geo_geonames():
    from apps.prosopography.geonames import localizza   # import tardivo: rfm non dipende da Django
    return localizza


register(PluginInfo(
    kind="enricher", name="geo-geonames", version="0.1.0", factory=_geo_geonames,
    description="Interrogazione diretta di GeoNames: coordinate dei luoghi con identificativo GeoNames; per gli altri, "
                "ricerca del nome esatto vicino ai luoghi citati negli stessi passi, come proposta da decidere",
    references=["Leidner 2006", "Grossner, Janowicz e Keßler 2016"],
    documentazione="docs/geonames.md",
    opzioni=[
        Opzione("raggio_km", "intero", "Distanza massima dai luoghi citati accanto (km)", 150,
                "Il nome si cerca solo entro questa distanza dal centro dei luoghi citati negli stessi passi.",
                minimo=10, massimo=1000),
        Opzione("massimo_richieste", "intero", "Richieste massime per avvio", 900,
                "GeoNames ne concede 1.000 l'ora e 10.000 al giorno per nome utente.", minimo=1, massimo=10000),
    ],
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
