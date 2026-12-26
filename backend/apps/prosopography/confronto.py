"""Confronto di una fonte con le schede del portale (REQ-ARR-27).

Per ogni persona citata nella versione in uso di una fonte il modulo cerca, tra tutte le schede del portale, la
stessa persona: nelle altre fonti e, se l'opzione è accesa, negli altri documenti della stessa fonte (le schede
rimaste separate documento per documento). Il confronto è quello del controllo dei duplicati, su nome di battesimo,
aggiunta, titolo e persone citate accanto (Fellegi e Sunter 1969; abbinamento relazionale: Bhattacharya e Getoor
2007), con le stesse regole: un nome nudo («Roberto») non basta mai a dire che è la stessa persona.

Ne vengono **proposte** per gli amministratori (Amministrazione → Proposte), mai cambiamenti diretti:
- **unione** di due schede, con il verso dei criteri del modulo «abbinamento-persone» (per esempio verso la forma
  italiana); si chiama **identificazione** quando l'altra scheda ha identificativi esterni (Wikidata, VIAF…);
- **esclusione dalle reti** delle probabili persone che non sono persone: un nome che è un luogo del portale, un
  etnico («Italicus», «Theutonicus») o una parola comune di istituzioni e uffici («Cisterciensis», «universitas»),
  o che comincia con la minuscola (errori di individuazione della marcatura).

**Luoghi e gruppi** si confrontano allo stesso modo con ``rfm.abbinamento_luoghi``: nomi e forme lette nelle fonti
ricondotti alla stessa grafia e senza desinenza, identificativi esterni, distanza tra le coordinate, schede citate
accanto e, per i gruppi, membri comuni. Ne vengono proposte di unione (o di identificazione) come per le persone.

Il modulo tiene conto di ciò che è già stato deciso: le coppie e le schede già proposte, accettate o rifiutate non
tornano, e nemmeno i duplicati candidati che un amministratore ha già deciso di tenere distinti nella revisione.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict

from apps.factoids.models import Mention
from apps.prosopography.models import Arricchimento, Entity, ExternalId, Membership, Proposta
from apps.prosopography.unioni import ESTERNI, principale
from apps.sources.models import Source
from rfm import abbinamento, abbinamento_luoghi
from rfm.avanzamento import ciclo, fasi
from rfm.errori import DatiNonValidi
from rfm.regesta import geonames_id


def _canoniche(ids) -> dict[int, int]:
    """Scheda → scheda principale (segue le riconduzioni)."""
    padre = dict(Entity.objects.filter(merged_into__isnull=False).values_list("pk", "merged_into"))
    out = {}
    for i in ids:
        j, vista = i, set()
        while j in padre and j not in vista:
            vista.add(j)
            j = padre[j]
        out[i] = j
    return out


def _non_persona(e: Entity, luoghi: set[str], parole: set[str], generici: set[str]) -> str:
    """Il motivo per cui la «persona» probabilmente non lo è, o «»."""
    testo = (e.label or "").strip()
    if not testo:
        return ""
    if testo[0].islower():
        return "comincia con la minuscola: probabilmente non è un nome proprio"
    parole_label = [abbinamento.ortografia(p) for p in testo.replace("’", "'").split()]
    # si guarda il nome intero o la sua prima parola: «Guidoni de Templo» è una persona, «Templi» no
    prima = parole_label[0] if parole_label else ""
    nome_noto = abbinamento.ortografia(testo.split()[0]) in abbinamento.carica()["_nomi_esatti"]
    if not nome_noto and (abbinamento.ortografia(testo) in luoghi or (len(parole_label) == 1 and prima in luoghi)):
        return f"«{testo}» è un luogo del portale"
    if len(parole_label) == 1 and abbinamento.radice(prima) in generici:
        return f"«{testo}» è un etnico, non un nome di persona"
    if abbinamento.radice(prima) in parole or prima in parole:
        return f"«{testo}» è una parola di istituzioni, uffici o luoghi, non un nome di persona"
    return ""


def confronta(lavoro: Arricchimento) -> dict:
    from apps.sources.opzioni import valori
    from apps.sources.versioni import in_uso
    op, regola = valori("enricher", "confronto-fonte-schede"), valori("rule", "abbinamento-persone")
    autore = lavoro.avviato_da
    if autore is None:
        raise DatiNonValidi("serve l'amministratore che avvia il confronto: le proposte portano il suo nome")
    fonte = Source.objects.get(pk=lavoro.parametri["fonte"])
    versione = in_uso(fonte)
    if versione is None:
        raise DatiNonValidi(f"«{fonte.title}» non ha versioni importate")
    cfg = abbinamento.carica()

    with fasi("lettura delle menzioni", "confronto delle schede", "proposte di unione", "errori di individuazione",
              "luoghi e gruppi", pesi=(2, 20, 2, 1, 6)) as fase:
        # persone della fonte, con i documenti in cui compaiono
        righe = list(Mention.objects.filter(segment__document__version=versione, entity__kind="person")
                     .values_list("entity_id", "segment__document_id").distinct())
        canon = _canoniche({e for e, _ in righe})
        doc_di: dict[int, set[str]] = defaultdict(set)
        for e, d in righe:
            doc_di[canon[e]].add(f"documento:{d}")
        della_fonte = set(doc_di)

        # tutte le altre persone del portale, con le loro fonti
        altre: dict[int, set[str]] = defaultdict(set)
        for e, slug in (Mention.objects.filter(entity__kind="person", segment__document__version__source__attiva=True)
                        .exclude(segment__document__version=versione)
                        .values_list("entity_id", "segment__document__version__source__slug").distinct()):
            altre[e].add(slug)
        canon.update(_canoniche(set(altre) - set(canon)))
        fonti_di: dict[int, set[str]] = defaultdict(set)
        for e, slugs in altre.items():
            fonti_di[canon[e]] |= slugs
        for e in della_fonte:
            fonti_di[e] |= doc_di[e] if op["stessa_fonte"] else {fonte.slug}

        schede_db = {e.pk: e for e in Entity.objects.filter(pk__in=fonti_di, merged_into__isnull=True)}
        vicini: dict[int, set[int]] = defaultdict(set)
        per_frase: dict[int, set[int]] = defaultdict(set)
        for e, s in Mention.objects.filter(entity_id__in=list(canon)).values_list("entity_id", "segment_id"):
            per_frase[s].add(canon.get(e, e))
        for membri in per_frase.values():
            for e in membri:
                vicini[e] |= membri - {e}
        fase("confronto delle schede")
        with fasi("lettura dei nomi", "schede da confrontare", "giudizio", pesi=(2, 3, 3)) as sotto:
            chiavi = {i: abbinamento.analizza(e.label, cfg).chiave
                      for i, e in ciclo(list(schede_db.items()), fase="lettura dei nomi")}
            sotto("schede da confrontare")
            schede = [abbinamento.scheda(i, fonti_di[i] or {"?"}, e.label, {chiavi[v] for v in vicini[i] if v in chiavi}, cfg)
                      for i, e in ciclo(list(schede_db.items()), fase="schede da confrontare")]
            sotto("giudizio")
            giudizi, _ = abbinamento.giudizi(schede, float(regola["soglia_probabile"]), float(op["soglia_proposta"]),
                                             nomi_nudi=regola["nomi_nudi"], con=della_fonte)

        fase("proposte di unione")
        gia = _gia_decise()
        esterni = set(ExternalId.objects.filter(entity_id__in=schede_db, scheme__in=ESTERNI, ignored=False)
                      .values_list("entity_id", flat=True))
        esito = {"fonte": fonte.title, "versione": versione.pk, "persone_della_fonte": len(della_fonte),
                 "schede_confrontate": len(schede), "proposte_di_unione": 0, "di_cui_identificazioni": 0,
                 "errori_di_individuazione": 0, "gia_proposte_o_decise": 0}
        for g in ciclo(giudizi, fase="proposte di unione"):
            a, b = schede_db[g.a.id], schede_db[g.b.id]
            if a.pk not in della_fonte and b.pk not in della_fonte:
                continue                                     # coppia tra due altre fonti: non è compito di questo confronto
            if g.esito != "probabile" and not op["anche_possibili"]:
                continue
            if any(c["campo"] == "aggiunta" and c["livello"] == "discorda" for c in g.campi):
                continue                                     # cognomi o origini diversi: persone diverse, anche con compagni comuni
            if (a.pk, b.pk) in gia:
                esito["gia_proposte_o_decise"] += 1
                continue
            p, v, criterio = principale(a, b, list(regola["verso_unione"]), regola["lingua_preferita"])
            identifica = p.pk in esterni and v.pk not in esterni
            Proposta.objects.create(
                autore=autore, entita=v, tipo="unisci", bersaglio=p,
                nota=(f"{'Identificazione' if identifica else 'Stessa persona'} proposta dal confronto con «{fonte.title}»: "
                      f"{abbinamento.descrivi(g)}" + (f"; resta principale per il criterio «{criterio}»" if criterio else "")),
                avvisi=[{"modulo": "confronto-fonte-schede", "probabilita": g.probabilita, "campi": g.campi}])
            gia |= {(a.pk, b.pk), (b.pk, a.pk)}
            esito["proposte_di_unione"] += 1
            esito["di_cui_identificazioni"] += identifica

        fase("errori di individuazione")
        if op["errori_individuazione"]:
            luoghi = set()
            for label, attrs in Entity.objects.filter(kind="place", merged_into__isnull=True).values_list("label", "attrs"):
                luoghi |= {abbinamento.ortografia(x) for x in [label, *((attrs or {}).get("forme") or [])] if x and len(x) >= 4}
            parole = {abbinamento.radice(x) for x in cfg.get("non_persone", [])} | {abbinamento.ortografia(x) for x in cfg.get("non_persone", [])}
            generici = cfg["_generici"]
            escluse = set(Proposta.objects.filter(tipo="escludi").values_list("entita_id", flat=True))
            for i in ciclo(sorted(della_fonte), fase="errori di individuazione"):
                e = schede_db.get(i)
                if e is None or e.attrs.get("escluso_dalle_reti") or i in escluse:
                    continue
                motivo = _non_persona(e, luoghi, parole, generici)
                if motivo:
                    Proposta.objects.create(autore=autore, entita=e, tipo="escludi",
                                            nota=f"Probabile errore di individuazione in «{fonte.title}»: {motivo}",
                                            avvisi=[{"modulo": "confronto-fonte-schede", "motivo": motivo}])
                    esito["errori_di_individuazione"] += 1

        fase("luoghi e gruppi")
        if op.get("luoghi_e_gruppi", True):
            esito.update(_luoghi_e_gruppi(fonte, versione, autore, op, regola, gia))
        return esito


def _gia_decise() -> set[tuple[int, int]]:
    """Coppie già proposte (in attesa, accettate o rifiutate), tenute distinte da un amministratore nella revisione o
    nate da una scheda che ha diviso."""
    from apps.prosopography.divisioni import coppie_divise
    from apps.quality.models import Anomaly
    gia = {(p.entita_id, p.bersaglio_id) for p in Proposta.objects.filter(tipo="unisci")}
    distinte = (Anomaly.objects.filter(rule__in=["duplicato_candidato", "doppione_stessa_fonte"],
                                        decision_status=Anomaly.DecisionStatus.REVIEWED)
                .exclude(decision=Anomaly.Decision.MERGE).values_list("evidence", flat=True))
    for ev in distinte:
        ids = (ev or {}).get("entita") or []
        if len(ids) == 2:
            gia.add((ids[0], ids[1]))
    gia |= {tuple(c) for c in coppie_divise()}
    return gia | {(b, a) for a, b in gia}


def _luoghi_e_gruppi(fonte: Source, versione, autore, op: dict, regola: dict, gia: set) -> dict:
    """Proposte di unione per i luoghi e i gruppi della fonte, confrontati con tutte le schede del portale."""
    cfg = abbinamento.carica()
    tipi = ("place", "group")
    della_fonte = set(_canoniche(set(Mention.objects.filter(segment__document__version=versione, entity__kind__in=tipi)
                                     .values_list("entity_id", flat=True).distinct())).values())
    schede = {e.pk: e for e in Entity.objects.filter(kind__in=tipi, merged_into__isnull=True)}
    canon = _canoniche(set(Entity.objects.filter(kind__in=tipi, merged_into__isnull=False).values_list("pk", flat=True)))
    canon.update({i: i for i in schede})
    voci = {i: abbinamento_luoghi.Voce(i, e.kind, e.label, nomi=set((e.attrs or {}).get("forme") or []),
                                       lat=e.latitude, lon=e.longitude) for i, e in schede.items()}
    with fasi("forme e fonti", "compagni e membri", "giudizio", "proposte", pesi=(3, 3, 3, 1)) as fase:
        for e, forma, slug in (Mention.objects.filter(entity__kind__in=tipi, segment__document__version__source__attiva=True)
                               .values_list("entity_id", "surface", "segment__document__version__source__slug").distinct()):
            v = voci.get(canon.get(e))
            if v:
                v.nomi.add(forma)
                v.fonti.add(slug)
        for e, archivio, valore in (ExternalId.objects.filter(entity_id__in=canon, scheme__in=ESTERNI, ignored=False)
                                    .values_list("entity_id", "scheme", "value")):
            v = voci.get(canon.get(e))
            if v:
                # GeoNames: la fonte scrive un URI, Wikidata un numero
                v.esterni.setdefault(archivio, set()).add(geonames_id(valore) or valore if archivio == "geonames" else valore)
        fase("compagni e membri")
        per_frase: dict[int, set[int]] = defaultdict(set)
        segmenti = Mention.objects.filter(entity_id__in=canon).values("segment_id")
        tutte = _canoniche(set(Mention.objects.filter(segment_id__in=segmenti).values_list("entity_id", flat=True)))
        for e, seg in Mention.objects.filter(segment_id__in=segmenti).values_list("entity_id", "segment_id"):
            per_frase[seg].add(tutte.get(e, e))
        for membri in per_frase.values():
            for i in membri:
                if i in voci:
                    voci[i].compagni |= membri - {i}
        for persona, gruppo in Membership.objects.filter(stato=Membership.Stato.ATTIVA).values_list("person_id", "group_id"):
            v = voci.get(canon.get(gruppo))
            if v:
                v.membri.add(persona)
        fase("giudizio")
        giudizi = abbinamento_luoghi.giudica(
            list(voci.values()), float(op["soglia_proposta"]), con=della_fonte,
            distanza_massima=float(op.get("distanza_massima_km", abbinamento_luoghi.DISTANZA_MASSIMA)), cfg=cfg)
        fase("proposte")
        esterni = {i for i, v in voci.items() if v.esterni}
        esito = {"luoghi_e_gruppi_della_fonte": len(della_fonte), "proposte_luoghi": 0, "proposte_gruppi": 0,
                 "luoghi_e_gruppi_gia_proposti_o_decisi": 0}
        for g in ciclo(giudizi, fase="proposte"):
            if g.esito != "probabile" and not op["anche_possibili"]:
                continue
            a, b = schede[g.a.id], schede[g.b.id]
            if (a.pk, b.pk) in gia:
                esito["luoghi_e_gruppi_gia_proposti_o_decisi"] += 1
                continue
            p, v, criterio = principale(a, b, list(regola["verso_unione"]), regola["lingua_preferita"])
            identifica = p.pk in esterni and v.pk not in esterni
            cosa = ("Identificazione proposta" if identifica else
                    "Stesso luogo proposto" if a.kind == "place" else "Stesso gruppo proposto")
            Proposta.objects.create(
                autore=autore, entita=v, tipo="unisci", bersaglio=p,
                nota=(f"{cosa} dal confronto con «{fonte.title}»: "
                      f"{abbinamento_luoghi.descrivi(g)}" + (f"; resta principale per il criterio «{criterio}»" if criterio else "")),
                avvisi=[{"modulo": "confronto-fonte-schede", "abbinamento": f"{abbinamento_luoghi.MODULO} {abbinamento_luoghi.VERSIONE}",
                         "probabilita": g.probabilita, "campi": g.campi}])
            gia |= {(a.pk, b.pk), (b.pk, a.pk)}
            esito["proposte_luoghi" if a.kind == "place" else "proposte_gruppi"] += 1
        return esito
