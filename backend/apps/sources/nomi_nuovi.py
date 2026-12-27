"""Nomi mai visti in una fonte (REQ-ARR-10): la parte del modulo «non-marcati» che non parte da un elenco.

``rfm.nomi_nuovi`` impara dalle edizioni marcate del portale come si presenta un nome, misura quanto sbaglia, e cerca
nella fonte i nomi che nessuna scheda porta. Ne vengono **proposte** sulle citazioni (REQ-MOD-13), non menzioni: una
menzione vuole una scheda, e una scheda per ogni nome trovato da un programma riempirebbe il portale di schede che
nessuno ha guardato. Accettata la proposta nascono insieme la scheda e la sua menzione; prima non cambia nulla, né nelle
schede né nelle reti.

- **Una proposta per nome**, nel passo dove il punteggio è più alto, con il numero dei passi in cui il nome compare. Dopo
  l'accettazione la scheda ha quella forma, e un nuovo avvio del modulo la ritrova negli altri passi come nome noto.
- Un nome che, tolta la desinenza, è quello di **una sola scheda** si propone per quella, non per una nuova; se le schede
  sono più d'una lo guarda il modulo delle menzioni tra schede omonime.
- Le persone solo con un nome pieno, come per i nomi noti (REQ-ARR-28).
- Un nome rifiutato non torna in quella fonte con lo stesso tipo; le proposte in attesa del modulo si rifanno.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Callable

from django.db import transaction
from django.db.models import Sum
from django.db.models.functions import Length

from apps.factoids.models import Mention, PropostaMenzione, ReviewStatus
from apps.sources.decisioni import DecisioniSulPasso
from apps.sources.models import Segment
from rfm import abbinamento, disambiguazione, non_marcate
from rfm import nomi_nuovi as nn
from rfm.avanzamento import ciclo, fasi

NOME = "nomi-nuovi"
MASSIMO_CARATTERI = 5_000_000            # testo da cui imparare: oltre, ogni edizione dà un campione dei suoi passi
CERTEZZE = ((0.9, "high"), (0.7, "medium"), (0.0, "low"))
TIPI = {"person": "persona", "place": "luogo", "group": "gruppo"}


def _parte_per_edizione(lunghezze: dict[int, int], massimo: int) -> dict[int, float]:
    """Quale quota di ogni edizione leggere per stare nel massimo: le piccole intere, le grandi in parti uguali."""
    resta, out = massimo, {}
    for n, (v, lung) in enumerate(sorted(lunghezze.items(), key=lambda x: (x[1], x[0]))):
        parte = min(lung, resta // (len(lunghezze) - n))
        out[v] = parte / lung if lung else 1.0
        resta -= parte
    return out


def edizioni_marcate(tranne: int, massimo: int = MASSIMO_CARATTERI) -> list[nn.Edizione]:
    """Le altre edizioni in uso abbastanza marcate da insegnare, con le marcature della fonte e degli studiosi, non
    quelle aggiunte dai moduli del portale e non ancora riviste."""
    from apps.prosopography.schede import id_versioni_in_uso
    from apps.sources.conservazione import MODULI_SUI_NOMI
    versioni = [v for v in id_versioni_in_uso() if v != tranne]
    lunghezze = dict(Segment.objects.filter(document__version_id__in=versioni).order_by()
                     .values_list("document__version_id").annotate(n=Sum(Length("text"))))
    quote = _parte_per_edizione({v: n or 0 for v, n in lunghezze.items()}, massimo)
    out = []
    for v in ciclo(sorted(quote), fase="edizioni marcate"):
        marcature = defaultdict(list)
        qs = Mention.objects.filter(segment__document__version_id=v, entity__kind__in=nn.TIPI).exclude(
            status__in=(ReviewStatus.REJECTED, ReviewStatus.DEFERRED))
        for modulo in MODULI_SUI_NOMI:
            qs = qs.exclude(resp__startswith=modulo, status=ReviewStatus.UNREVIEWED)
        for s, a, b, tipo in qs.values_list("segment_id", "start", "end", "entity__kind"):
            marcature[s].append((a, b, tipo))
        if not marcature:
            continue
        passi, dovuti = [], 0.0
        for pk, testo in Segment.objects.filter(document__version_id=v).order_by("pk").values_list("pk", "text").iterator():
            dovuti += quote[v]
            if dovuti >= 1 - 1e-9:                          # passi a distanza regolare, da tutta l'edizione
                dovuti -= 1
                passi.append((testo, marcature.get(pk, [])))
        if tipi := nn.insegna(passi):
            out.append(nn.Edizione(str(v), passi, tipi))
    return out


def ammesso(cfg: dict) -> Callable[[str, nn.Nome], bool]:
    """Le stesse cautele dei nomi noti: niente parole comuni, forme troppo corte o lunghe, nomi di battesimo da soli."""
    comuni = {abbinamento.ortografia(x) for x in (*cfg.get("non_persone", []), *cfg.get("particelle", []))}

    def va(testo: str, x: nn.Nome) -> bool:
        return (bool(x.chiave) and len(x.chiave) <= nn.MASSIMO_PAROLE and x.chiave[0] not in comuni
                and len("".join(x.chiave)) >= non_marcate.MINIMO_LETTERE
                and disambiguazione.chiave(x.tipo, x.forma, cfg) is not None)
    return va


def _pulita(forma: str) -> str:
    """La forma senza i segni di a capo dell'edizione («Guillelmi de | Broylo»)."""
    return re.sub(r"[\s|]+", " ", forma).strip()


def _nota(certezza: str, quota: float, passi: int, entita: str | None) -> str:
    quale = (f"nome in una forma mai vista, che senza la desinenza è quella di «{entita}»" if entita
             else "nome che nessuna fonte del portale ha ancora marcato")
    altri = f" Compare in {passi} passi: accettata questa, un nuovo avvio del modulo cerca gli altri." if passi > 1 else ""
    return (f"Proposta dal modulo «non-marcati»: {quale}. Certezza {disambiguazione.CERTEZZE[certezza]}: nella prova sulle "
            f"edizioni marcate, con un punteggio simile, ne erano giusti {round(100 * quota)} su 100.{altri}")


@transaction.atomic
def proponi(versione, segmenti: list[tuple[int, str]], autore, richiesta: float) -> dict:
    """Proposte per i nomi mai visti nei passi della versione; restituisce i conti e l'esito della prova."""
    from apps.sources.non_marcate import _canoniche, forme_note
    if autore is None:
        return {"nomi_nuovi_proposti": 0, "motivo": "serve l'amministratore che avvia il modulo: le proposte portano il suo nome"}
    proprie = PropostaMenzione.objects.filter(versione=versione, avvisi__contains=[{"codice": NOME}])
    rifatte = proprie.filter(stato=PropostaMenzione.Stato.IN_ATTESA).delete()[0]
    with fasi("edizioni marcate", "prova sui nomi mai visti", "apprendimento", "ricerca dei nomi mai visti",
              pesi=(2, 9, 8, 2)) as fase:
        fase("edizioni marcate")
        edizioni = edizioni_marcate(versione.pk)
        if not edizioni:
            return {"nomi_nuovi_proposti": 0, "nomi_nuovi_rifatti": rifatte, "motivo": "nessun'altra edizione in uso è "
                    "marcata abbastanza da imparare come si presenta un nome"}
        cfg = abbinamento.carica()
        va = ammesso(cfg)
        maiuscole = nn.Maiuscole(t for e in edizioni for t, _ in e.passi)
        for _, testo in segmenti:
            maiuscole.aggiungi(testo)
        fase("prova sui nomi mai visti")
        misure = nn.prova(edizioni, maiuscole, richiesta, va, fase="prova sui nomi mai visti")
        esito = {"nomi_nuovi_proposti": 0, "di_cui_per_schede_esistenti": 0, "per_tipo": {}, "di_piu_schede_omonime": 0,
                 "nomi_nuovi_rifatti": rifatte, "edizioni_da_cui_impara": len(edizioni),
                 "prova": {TIPI[t]: m.come_dict() for t, m in misure.items()}}
        fase("apprendimento")
        if all(m.soglia is None for m in misure.values()):
            return esito
        riconoscitore = nn.Riconoscitore(maiuscole, cfg).impara(edizioni, fase="apprendimento")
        fase("ricerca dei nomi mai visti")
        trovati = _cerca(versione, segmenti, riconoscitore, misure, va)
    canon = _canoniche()
    note = forme_note()
    indice = disambiguazione.Indice(((pk, tipo, f) for pk, (tipo, f) in note.items()), cfg)
    viste = {nn.forma_nota(f) for _, forme in forme_note(escluse=True).values() for f in forme}   # anche delle escluse
    rifiutati, rifiutate = set(), set()                     # (tipo, nome) per le schede nuove, (scheda, forma) per le altre
    for testo, tipo, e in PropostaMenzione.objects.filter(
            versione=versione, stato=PropostaMenzione.Stato.RIFIUTATA).values_list("testo", "nuova_kind", "entita_id"):
        if e is None:
            rifiutati.add((tipo, disambiguazione.chiave(tipo, testo, cfg)))
        else:
            rifiutate.add((canon.get(e, e), nn.forma_nota(testo)))
    for e, forma in Mention.objects.filter(segment__document__version=versione, status=ReviewStatus.REJECTED).values_list(
            "entity_id", "surface"):
        rifiutate.add((canon.get(e, e), nn.forma_nota(forma)))

    gruppi: dict[tuple, list] = defaultdict(list)            # un nome, con le sue forme declinate
    for seg, x in _un_tipo_per_forma([t for t in trovati if t[1].chiave not in viste]):
        k = indice.chiave(x.tipo, x.forma)
        schede = indice.schede.get(k, ())
        if len(schede) > 1:
            esito["di_piu_schede_omonime"] += 1
        elif schede:
            e = next(iter(schede))
            if (e, x.chiave) not in rifiutate:
                gruppi[e, x.chiave].append((seg, x))
        elif (x.tipo, k) not in rifiutati:
            gruppi[None, k].append((seg, x))
    scelte = []
    for (e, _), voci in gruppi.items():
        seg, x = max(voci, key=lambda v: (v[1].punteggio, -v[0], -v[1].start))
        scelte.append((seg, x, e, len({s for s, _ in voci})))
    esito.update(_salva(versione, autore, sorted(scelte, key=lambda s: (s[0], s[1].start)), misure))
    return esito


def _cerca(versione, segmenti, riconoscitore, misure, va) -> list[tuple[int, nn.Nome]]:
    """I nomi trovati con un punteggio sufficiente, dove non c'è già una menzione o una proposta da decidere."""
    occupati = defaultdict(list)
    for seg, a, b in Mention.objects.filter(segment__document__version=versione).exclude(
            status=ReviewStatus.REJECTED).values_list("segment_id", "start", "end"):
        occupati[seg].append((a, b))
    for seg, a, b in PropostaMenzione.objects.filter(versione=versione, stato=PropostaMenzione.Stato.IN_ATTESA,
                                                     segmento__isnull=False).values_list("segmento_id", "start", "end"):
        occupati[seg].append((a, b))
    out = []
    for seg, testo in ciclo(segmenti, fase="ricerca dei nomi mai visti"):
        for x in riconoscitore.trova(testo):
            soglia = misure[x.tipo].soglia
            if soglia is not None and x.punteggio >= soglia and va(testo, x) and not any(
                    x.start < b and a < x.end for a, b in occupati.get(seg, ())):
                out.append((seg, x))
    return out


def _un_tipo_per_forma(trovati: list[tuple[int, nn.Nome]]) -> list[tuple[int, nn.Nome]]:
    """La stessa forma letta ora come persona ora come luogo: vale il tipo con più punteggio in tutto."""
    voti: dict[tuple, Counter] = defaultdict(Counter)
    for _, x in trovati:
        voti[x.chiave][x.tipo] += x.punteggio
    return [(s, x) for s, x in trovati if x.tipo == max(sorted(voti[x.chiave]), key=voti[x.chiave].__getitem__)]


def _salva(versione, autore, scelte: list[tuple], misure: dict[str, nn.Misura]) -> dict:
    from apps.prosopography.models import Entity
    posti = {pk: (doc, i) for pk, doc, i in Segment.objects.filter(document__version=versione).values_list(
        "pk", "document__xml_id", "index")}
    nomi = dict(Entity.objects.filter(pk__in={e for _, _, e, _ in scelte if e}).values_list("pk", "label"))
    nuove, tipi = [], []
    for seg, x, e, passi in scelte:
        quota = misure[x.tipo].quota(x.punteggio)
        certezza = next(c for minimo, c in CERTEZZE if quota >= minimo)
        doc, i = posti[seg]
        nuove.append(PropostaMenzione(
            autore=autore, versione=versione, segmento_id=seg, documento_xml_id=doc, indice_segmento=i, start=x.start,
            end=x.end, testo=x.forma[:500], entita_id=e, nuova_label="" if e else _pulita(x.forma)[:300],
            nuova_kind="" if e else x.tipo, nota=_nota(certezza, quota, passi, nomi.get(e)),
            avvisi=[{"codice": NOME, "livello": "info", "messaggio": "", "modulo": f"non-marcati {nn.VERSIONE}",
                     "certezza": certezza, "quota": round(quota, 2), "passi": passi}]))
        tipi.append(TIPI[x.tipo])
    salvate = DecisioniSulPasso(versione.pk).salva(nuove)
    per_tipo = Counter(t for p, t in zip(nuove, tipi) if p.pk)          # le altre erano già decise in quel passo
    return {"nomi_nuovi_proposti": len(salvate), "di_cui_per_schede_esistenti": sum(p.entita_id is not None for p in salvate),
            "per_tipo": dict(per_tipo)}
