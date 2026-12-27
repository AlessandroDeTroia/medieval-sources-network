"""Moduli di arricchimento che un amministratore avvia dal pannello (REQ-ARR-25).

Ogni modulo ha un nome (quello del plugin), una descrizione per il pannello, i parametri che accetta, un
eventuale avviso da leggere prima di avviarlo e la funzione che lo esegue. L'esecuzione passa sempre da un
``Arricchimento``: chi, quando, con quali parametri e file, e com'è andata.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from apps.prosopography.decisioni import togli_superate
from apps.prosopography.models import Arricchimento
from rfm import plugins
from rfm.errori import DatiNonValidi

CARTELLA = "_archivi-esterni"            # dentro l'archivio delle fonti: stesso volume, stessa copia di sicurezza
ESTENSIONI = {".rds", ".csv"}


class ParametriNonValidi(DatiNonValidi):
    pass


@dataclass(frozen=True)
class Parametro:
    nome: str
    tipo: str                    # "anno", "si/no" oppure "fonte" (una fonte del portale, obbligatoria)
    etichetta: str
    predefinito: object = None


@dataclass(frozen=True)
class Modulo:
    nome: str
    titolo: str
    descrizione: str
    esegui: Callable[[Arricchimento], dict]
    parametri: tuple[Parametro, ...] = ()
    file: str = ""               # che file serve, se ne serve uno
    avviso: str = ""
    documentazione: str = ""
    riferimenti: list[str] = field(default_factory=list)
    gruppo: str = ""             # su che cosa lavora: i moduli si raccolgono per gruppo (REQ-UI-45)
    breve: str = ""              # che cosa fa, in una riga
    produce: str = ""            # che cosa ne esce: proposte da decidere, dati esterni…

    def come_dict(self) -> dict:
        info = plugins.get("enricher", self.nome)
        return {"nome": self.nome, "titolo": self.titolo, "gruppo": self.gruppo,
                "breve": self.breve, "produce": self.produce, "descrizione": self.descrizione, "file": self.file,
                "avviso": self.avviso, "documentazione": self.documentazione, "versione": info.version,
                "riferimenti": info.references,
                "parametri": [{"nome": p.nome, "tipo": p.tipo, "etichetta": p.etichetta, "predefinito": p.predefinito}
                              for p in self.parametri]}


def _regesta(lavoro: Arricchimento) -> dict:
    from apps.prosopography import regesta
    from rfm import regesta as ri
    p = lavoro.parametri
    esito = {}
    if p.get("geonames"):
        esito["geonames"] = regesta.collega_geonames()
    letti: dict = {}
    righe = list(ri.leggi_righe(ri.righe_da_file(percorso(lavoro)), letti))
    esito["righe"] = letti
    esito["presenze"] = regesta.importa(righe, da=p.get("da"), a=p.get("a"))
    return esito


def _geonames(lavoro: Arricchimento) -> dict:
    p = lavoro.parametri
    return plugins.get("enricher", "geo-geonames").factory()(cerca_nomi=p["cerca_nomi"], rileggi=p["rileggi"])


def _plugin(nome: str) -> Callable[[Arricchimento], dict]:
    return lambda lavoro: plugins.get("enricher", nome).factory()()


def _relazioni(lavoro: Arricchimento) -> dict:
    from apps.sources.concordanze import _ultime_versioni
    from apps.sources.models import SourceVersion
    applica = plugins.get("enricher", "relazioni-formule").factory()
    from rfm.avanzamento import ciclo
    versioni = list(_ultime_versioni())
    return {f"versione {pk}": {k: v for k, v in applica(SourceVersion.objects.get(pk=pk)).items() if k != "modulo"}
            for pk in ciclo(versioni, fase="edizioni")}


def _confronto(lavoro: Arricchimento) -> dict:
    from apps.prosopography.confronto import confronta
    return confronta(lavoro)


def _non_marcati(lavoro: Arricchimento) -> dict:
    from apps.sources.non_marcate import cerca
    return cerca(lavoro)


def _disambiguazione(lavoro: Arricchimento) -> dict:
    from apps.sources.disambiguazione import disambigua
    return disambigua(lavoro)


def _tipo_citazioni(lavoro: Arricchimento) -> dict:
    from apps.sources.tipo_citazioni import controlla
    return controlla(lavoro)


# I gruppi compaiono nell'ordine in cui conviene avviarli, e così i moduli dentro ciascuno
UNA_FONTE, TUTTE, PERSONE, LUOGHI = ("Una fonte alla volta", "Tutte le fonti insieme", "Persone, da archivi esterni",
                                     "Luoghi, da archivi esterni")

MODULI: dict[str, Modulo] = {m.nome: m for m in [
    Modulo("confronto-fonte-schede", "Confronto di una fonte con le schede",
           "Cerca ogni persona, luogo e gruppo della fonte tra tutte le schede del portale (altre fonti e altri "
           "documenti della stessa fonte) e propone unioni e identificazioni, con il verso dei criteri scelti; segnala "
           "i probabili errori di individuazione (luoghi, etnici o parole comuni marcati come persone). Tiene conto "
           "di ciò che è già stato proposto o deciso. Tutto diventa una proposta da decidere in Amministrazione → "
           "Proposte; un nome senza cognome, epiteti o ruoli non basta mai.",
           _confronto, parametri=(Parametro("fonte", "fonte", "Fonte"),), documentazione="docs/abbinamento.md",
           gruppo=UNA_FONTE, breve="Trova le schede doppie e propone di unirle.",
           produce="proposte"),
    Modulo("non-marcati", "Nomi e date non marcati",
           "Cerca nella fonte i nomi di persone, luoghi e gruppi già noti al portale ma non marcati, e ne fa menzioni "
           "inferite da convalidare (fuori dalle reti finché non si convalidano); impara dalle edizioni già marcate a "
           "riconoscere anche nomi mai visti e li propone, uno per nome; cerca le date scritte e non marcate "
           "e le propone come date dei passi. Le proposte si decidono in Amministrazione → Proposte. Si può rieseguire: ciò che "
           "è già stato rivisto resta.",
           _non_marcati, parametri=(Parametro("fonte", "fonte", "Fonte"),), documentazione="docs/non-marcati.md",
           gruppo=UNA_FONTE, breve="Trova nel testo nomi, noti o mai visti, e date che l'edizione non ha marcato.",
           produce="menzioni inferite e proposte"),
    Modulo("disambiguazione", "Menzioni tra schede omonime",
           "Quando lo stesso nome porta a più schede («Troia» in Puglia o in Asia Minore), sceglie per ogni menzione "
           "della fonte la scheda che il contesto indica: data, schede citate accanto, titolo, distanza dagli altri "
           "luoghi. Ogni scelta ha una certezza e le sue prove, e diventa una proposta da decidere in "
           "Amministrazione → Proposte. Un nome di battesimo da solo non si disambigua mai. Conviene avviarlo dopo il "
           "confronto della fonte con le schede, quando le schede doppie sono già unite.",
           _disambiguazione, parametri=(Parametro("fonte", "fonte", "Fonte"),), documentazione="docs/disambiguazione.md",
           gruppo=UNA_FONTE, breve="Tra schede con lo stesso nome, propone quella giusta per ogni menzione.",
           produce="proposte"),
    Modulo("tipo-citazioni", "Gruppi, luoghi e persone nelle citazioni",
           "Guarda ogni citazione della fonte e dice se indica un popolo, un luogo o una persona: «Gallicorum» sono i "
           "Francesi, «Francie» è la Francia, anche quando l'edizione li marca tutti e due come il luogo. Usa la forma "
           "latina, le parole vicine e l'identificativo Wikidata della scheda, che dice che cosa è e come si chiamano "
           "gli abitanti. Ogni correzione è una proposta su una citazione sola, da decidere in Amministrazione → "
           "Proposte; se la scheda del gruppo non c'è, nasce con la prima accettata. I titoli («rex Francorum») "
           "restano come sono.",
           _tipo_citazioni, parametri=(Parametro("fonte", "fonte", "Fonte"),), documentazione="docs/tipo-citazioni.md",
           gruppo=UNA_FONTE, breve="Trova i popoli marcati come luoghi, e il contrario, citazione per citazione.",
           produce="proposte"),
    Modulo("relazioni-formule", "Relazioni dalle formule",
           "Parentele, uffici e signorie, origine, possesso e presenza nei luoghi, titoli delle persone, atti con luogo "
           "di emissione, autore, destinatario, esecutore e testimoni e, nelle cronache, chi fa che cosa a chi, letti dalle formule del testo nell'ultima versione di ogni fonte. Conserva ciò che è già stato rivisto.",
           _relazioni, documentazione="docs/relazioni-dalle-fonti.md",
           gruppo=TUTTE, breve="Legge parentele, uffici, origini, possessi, presenze e titoli dalle formule del testo.",
           produce="relazioni e titoli inferiti"),
    Modulo("wikidata-biografie", "Dati biografici da Wikidata",
           "Date, cariche, eventi, parentele e identificativi VIAF e GND delle persone con un identificativo Wikidata, "
           "come dati esterni; parentele, cariche, eventi e identificativi che mancano alla base diventano proposte per "
           "gli amministratori.",
           _plugin("wikidata-biografie"), documentazione="docs/wikidata.md",
           gruppo=PERSONE, breve="Aggiunge date e propone cariche, eventi, parentele e identificativi da Wikidata.",
           produce="dati esterni e proposte"),
    Modulo("norman-sicily", "Date, titoli e parentele dal Norman Sicily Project",
           "Date di nascita e morte, titoli e parentele delle persone che hanno lo stesso identificativo Wikidata nel "
           "Norman Sicily Project, come dati esterni accanto a quelli di Wikidata; le parentele nuove diventano "
           "proposte per gli amministratori. L'esito dice quante schede sono coperte.",
           _plugin("norman-sicily"), documentazione="docs/norman-sicily.md",
           avviso="Dati del Norman Sicily Project (Dawn Marie Hayes, Joseph Hayes e collaboratori), CC BY 4.0: vanno "
                  "citati. Il progetto dice che la genealogia è indicativa e non completa, e non dà la fonte di ogni "
                  "singola data o parentela.",
           gruppo=PERSONE, breve="Aggiunge date, titoli e parentele dal Norman Sicily Project.",
           produce="dati esterni e proposte"),
    Modulo("geo-wikidata", "Coordinate dei luoghi da Wikidata",
           "Coordinate (P625) per i luoghi con un identificativo Wikidata e senza coordinate; non tocca quelle "
           "della fonte.", _plugin("geo-wikidata"), documentazione="docs/installazione.md",
           gruppo=LUOGHI, breve="Aggiunge le coordinate ai luoghi collegati a Wikidata.",
           produce="coordinate"),
    Modulo("geonames-wikidata", "Identificativi GeoNames da Wikidata",
           "Identificativi GeoNames (P1566) per i luoghi con un identificativo Wikidata, accanto a quelli della "
           "fonte; servono a collegare i luoghi di archivi esterni come i Regesta Imperii.",
           _plugin("geonames-wikidata"),
           documentazione="docs/regesta-imperii.md",
           gruppo=LUOGHI, breve="Collega i luoghi a GeoNames passando da Wikidata.",
           produce="identificativi"),
    Modulo("geo-geonames", "Luoghi da GeoNames",
           "Coordinate per i luoghi che hanno un identificativo GeoNames e non le hanno ancora. Per i luoghi senza "
           "identificativo cerca il nome su GeoNames vicino ai luoghi citati negli stessi passi, e ne fa proposte da "
           "decidere in Amministrazione → Proposte; se due luoghi omonimi sono plausibili non sceglie. Non tocca le "
           "coordinate della fonte né quelle di Wikidata. Conviene avviarlo dopo i due moduli di Wikidata sui luoghi.",
           _geonames,
           parametri=(Parametro("cerca_nomi", "si/no", "Cerca per nome i luoghi senza identificativo", True),
                      Parametro("rileggi", "si/no", "Rileggi anche i luoghi già letti o già cercati", False)),
           avviso="Serve un nome utente gratuito di GeoNames, scritto in MSN_GEONAMES_UTENTE nel file .env del server. "
                  "GeoNames concede 1.000 richieste l'ora e 10.000 al giorno: il modulo si ferma prima e, riavviato, "
                  "riprende dai luoghi che mancano. Dati di GeoNames, CC BY 4.0: vanno citati. È un gazetteer moderno "
                  "e collaborativo: dice dov'è oggi un luogo con quel nome.",
           documentazione="docs/geonames.md",
           gruppo=LUOGHI, breve="Aggiunge le coordinate che mancano e cerca i luoghi per nome.",
           produce="coordinate e proposte"),
    Modulo("concordanze-documenti", "Proposte di concordanza tra documenti",
           "Coppie di documenti di edizioni diverse che riportano lo stesso atto o lo stesso passo, da decidere "
           "da un amministratore; le coppie già decise non tornano.",
           _plugin("concordanze-documenti"), documentazione="docs/abbinamento.md",
           gruppo=TUTTE, breve="Trova lo stesso documento in edizioni diverse.",
           produce="proposte"),
    Modulo("regesta-imperii", "Presenze dei sovrani dai Regesta Imperii",
           "Luogo e giorni di emissione dei regesti, uniti in tappe, nelle schede dei sovrani che hanno un "
           "identificativo Wikidata; dati esterni informativi, che un amministratore può rifiutare.",
           _regesta,
           parametri=(Parametro("da", "anno", "Dal", 1190), Parametro("a", "anno", "Al", 1270),
                      Parametro("geonames", "si/no", "Prima leggi i GeoNames dei luoghi da Wikidata", True)),
           file="regesta_raw.rds dei dati di replica (doi:10.7910/DVN/PZ2VKQ), oppure un CSV con le stesse colonne",
           avviso="I regesti vengono dai dati di replica di Müller-Crepon e coautori 2025 (Harvard Dataverse, "
                  "doi:10.7910/DVN/PZ2VKQ), che non dichiarano una licenza: il Dataverse invita a contattare gli "
                  "autori prima di usarli. I Regesta Imperii sono sotto CC BY 4.0, ma la localizzazione dei luoghi è "
                  "lavoro degli autori. Prima di rendere pubbliche le presenze (portale aperto, versione "
                  "dimostrativa, esportazioni) serve il loro permesso. Ci sono solo i sovrani studiati dagli autori "
                  "(per il XIII secolo Ottone IV, Federico II, Rodolfo I) e non le persone nominate nei regesti.",
           documentazione="docs/regesta-imperii.md",
           gruppo=PERSONE, breve="Aggiunge dove si trovavano i sovrani, giorno per giorno.",
           produce="dati esterni"),
]}


def percorso(lavoro: Arricchimento) -> Path:
    return Path(settings.SOURCE_STORE) / lavoro.file


def valida(nome: str, dati: dict, file=None) -> tuple[Modulo, dict]:
    """Modulo e parametri puliti; ``ParametriNonValidi`` con un messaggio per il pannello."""
    modulo = MODULI.get(nome)
    if not modulo:
        raise ParametriNonValidi(f"modulo sconosciuto: {nome}")
    puliti = {}
    for p in modulo.parametri:
        v = dati.get(p.nome, p.predefinito)
        if p.tipo == "anno":
            if v in (None, ""):
                puliti[p.nome] = None
                continue
            try:
                v = int(v)
            except (TypeError, ValueError):
                raise ParametriNonValidi(f"{p.etichetta}: serve un anno") from None
            if not 1 <= v <= 2100:
                raise ParametriNonValidi(f"{p.etichetta}: anno fuori misura ({v})")
        elif p.tipo == "si/no":
            v = v in (True, "true", "1", "si", "on", 1)
        elif p.tipo == "fonte":
            from apps.sources.models import Source
            try:
                v = int(v)
            except (TypeError, ValueError):
                raise ParametriNonValidi(f"{p.etichetta}: scegli una fonte") from None
            if not Source.objects.filter(pk=v).exists():
                raise ParametriNonValidi(f"{p.etichetta}: la fonte {v} non esiste")
        puliti[p.nome] = v
    if puliti.get("da") is not None and puliti.get("a") is not None and puliti["da"] > puliti["a"]:
        raise ParametriNonValidi("il primo anno viene dopo l'ultimo")
    if modulo.file:
        if file is None:
            raise ParametriNonValidi(f"serve il file: {modulo.file}")
        if Path(file.name).suffix.lower() not in ESTENSIONI:
            raise ParametriNonValidi("il file deve essere .rds o .csv")
    return modulo, puliti


def conserva(modulo: Modulo, file) -> tuple[str, str]:
    """Salva il file caricato nell'archivio delle fonti, con il nome dato dall'impronta SHA-256."""
    dati = b"".join(file.chunks()) if hasattr(file, "chunks") else file.read()
    impronta = hashlib.sha256(dati).hexdigest()
    relativo = Path(CARTELLA) / modulo.nome / f"{impronta}{Path(file.name).suffix.lower()}"
    destinazione = Path(settings.SOURCE_STORE) / relativo
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    if not destinazione.exists():
        destinazione.write_bytes(dati)
    return str(relativo), Path(file.name).name[:300]


def esegui(lavoro: Arricchimento, task_id: str = "") -> Arricchimento:
    """Esegue il modulo in una sola transazione, seguendone l'avanzamento (REQ-ARR-29).

    Se un amministratore chiede di interromperlo, o se va in errore, la transazione si annulla: nelle schede non
    resta nulla di ciò che il modulo aveva scritto, e il registro dice com'è andata."""
    from django.db import transaction

    from apps.notifications import avanzamento as av
    from rfm import avanzamento

    task_id = task_id or lavoro.task_id
    if av.interruzione_chiesta(task_id):               # fermato mentre era in coda
        return _chiudi(lavoro, Arricchimento.Stato.INTERROTTO, task_id)
    lavoro.stato, lavoro.iniziato_il, lavoro.task_id = Arricchimento.Stato.IN_CORSO, timezone.now(), task_id
    lavoro.save(update_fields=["stato", "iniziato_il", "task_id"])
    try:
        with avanzamento.segui(av.registro(task_id)), transaction.atomic():
            lavoro.esito = MODULI[lavoro.modulo].esegui(lavoro)
            togli_superate()                            # ciò che era in attesa e che questo modulo ha reso inutile
            avanzamento.controlla()                     # l'ultima occasione di fermarlo prima di confermare
        lavoro.stato = Arricchimento.Stato.FINITO
    except avanzamento.Interrotto:
        return _chiudi(lavoro, Arricchimento.Stato.INTERROTTO, task_id)
    except Exception as e:                       # l'errore resta nel registro, leggibile dal pannello
        lavoro.esito = {}
        lavoro.stato, lavoro.errore = Arricchimento.Stato.ERRORE, f"{type(e).__name__}: {e}"[:2000]
    lavoro.finito_il = timezone.now()
    lavoro.save(update_fields=["esito", "stato", "errore", "finito_il"])
    return lavoro


def _chiudi(lavoro: Arricchimento, stato: str, task_id: str) -> Arricchimento:
    lavoro.stato, lavoro.finito_il, lavoro.esito = stato, timezone.now(), {}
    lavoro.errore = "Interrotto da un amministratore: tutte le modifiche del modulo sono state annullate."
    lavoro.save(update_fields=["stato", "finito_il", "esito", "errore"])
    return lavoro


def interrompi(lavoro: Arricchimento) -> Arricchimento:
    """Chiede di fermare un arricchimento (REQ-ARR-29). In coda: non partirà. In corso: si ferma alla prossima
    segnalazione di avanzamento e annulla quanto aveva scritto. Finito: nulla da fare."""
    from apps.notifications import avanzamento as av
    from apps.notifications.models import Attivita

    if lavoro.stato not in (Arricchimento.Stato.IN_CODA, Arricchimento.Stato.IN_CORSO):
        return lavoro
    task_id = lavoro.task_id or (Attivita.objects.filter(oggetto=f"arricchimento:{lavoro.pk}")
                                 .values_list("task_id", flat=True).first() or "")
    if task_id:
        av.chiedi_interruzione(task_id)
    if lavoro.stato == Arricchimento.Stato.IN_CODA:
        if task_id:
            try:                                            # non è necessario: il lavoro controlla la richiesta
                from celery import current_app
                current_app.control.revoke(task_id)
            except Exception:
                pass
            Attivita.objects.filter(task_id=task_id, stato=Attivita.Stato.IN_CODA).update(
                stato=Attivita.Stato.INTERROTTA, finita_il=timezone.now(), esito="Interrotto prima di partire")
        return _chiudi(lavoro, Arricchimento.Stato.INTERROTTO, task_id)
    return lavoro
