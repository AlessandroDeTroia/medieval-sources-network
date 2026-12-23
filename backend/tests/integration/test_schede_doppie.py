"""Schede doppie: opzioni dei moduli, «unire» con il verso dei criteri, unione automatica, confronto di una fonte
con le schede (REQ-UI-30, REQ-ARR-28, REQ-ARR-27).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.factoids.models import Mention
from apps.prosopography import unioni
from apps.prosopography.models import Arricchimento, Entity, ExternalId, OpzioniModulo, Proposta
from apps.quality.controls import Finding
from apps.quality.models import Anomaly
from apps.sources import opzioni
from apps.sources.models import Document, Segment, Source, SourceVersion

R = ("rule", "abbinamento-persone")
M = {"provenance": "editoriale", "resp": "prova"}


# ------------------------------------------------------------------ opzioni dei moduli
@pytest.mark.django_db
@pytest.mark.req("REQ-UI-30")
def test_elenco_e_scheda_dei_moduli(anonimo):
    elenco = anonimo.get("/api/moduli/").json()
    nomi = {(m["tipo"], m["nome"]) for m in elenco}
    assert {("connector", "mezzogiorno-medievale"), R, ("enricher", "confronto-fonte-schede")} <= nomi
    m = anonimo.get("/api/moduli/rule/abbinamento-persone/").json()
    assert m["documentazione"] == "docs/abbinamento.md" and any("10.1080/01621459.1969.10501049" in r for r in m["riferimenti"])
    verso = next(o for o in m["opzioni"] if o["chiave"] == "verso_unione")
    assert verso["tipo"] == "ordine" and verso["valore"][0] == "lingua" and verso["cambiata"] is False
    assert {"valore": "lingua", "etichetta": "nome nella lingua preferita"} in verso["scelte"]
    assert m["aggiornate_da"] is None
    assert anonimo.get("/api/moduli/nessuno/x/").status_code == 404
    assert anonimo.get("/api/moduli/rule/inesistente/").status_code == 404


@pytest.mark.req("REQ-UI-30")
def test_salvare_controllare_e_ripristinare(client_amministratore, client_studioso, anonimo):
    url = "/api/moduli/rule/abbinamento-persone/"
    assert client_studioso.post(url, {"soglia_probabile": .95}, format="json").status_code == 403
    assert anonimo.delete(url).status_code == 403
    errori = [({"soglia_probabile": "alta"}, "serve un numero"), ({"soglia_probabile": 2}, "tra 0.5 e 0.999"),
              ({"unione_automatica": "sì"}, "serve sì o no"), ({"nomi_nudi": "sempre"}, "scelta non prevista"),
              ({"verso_unione": ["lingua"]}, "servono tutte le voci"), ({"ignota": 1}, "opzioni non previste: ignota"),
              ({"soglia_probabile": True}, "serve un numero")]
    for dati, messaggio in errori:
        r = client_amministratore.post(url, dati, format="json")
        assert r.status_code == 400 and messaggio in r.json()["errore"], dati
    assert client_amministratore.post(url, [1], format="json").status_code == 400
    r = client_amministratore.post(url, {"soglia_probabile": .95, "lingua_preferita": "latino",
                                         "verso_unione": ["menzioni", "lingua", "identificativi", "fonti", "anzianita"]},
                                   format="json").json()
    per = {o["chiave"]: o for o in r["opzioni"]}
    assert per["soglia_probabile"]["valore"] == .95 and per["soglia_probabile"]["cambiata"] is True
    assert per["lingua_preferita"]["valore"] == "latino" and r["aggiornate_da"] == "admin"
    assert opzioni.valori(*R)["verso_unione"][0] == "menzioni"
    # rimettere il predefinito a mano non lascia valori salvati
    client_amministratore.post(url, {"soglia_probabile": .9}, format="json")
    assert "soglia_probabile" not in OpzioniModulo.objects.get(tipo="rule", nome="abbinamento-persone").valori
    r = client_amministratore.delete(url + "?chiave=lingua_preferita").json()
    assert {o["chiave"]: o["valore"] for o in r["opzioni"]}["lingua_preferita"] == "italiano"
    assert opzioni.valori(*R)["verso_unione"][0] == "menzioni"
    r = client_amministratore.delete(url).json()
    assert not any(o["cambiata"] for o in r["opzioni"]) and r["aggiornate_da"] is None
    # un valore salvato che non è più valido vale come il predefinito
    OpzioniModulo.objects.filter(tipo="rule", nome="abbinamento-persone").update(valori={"nomi_nudi": "vecchio"})
    assert opzioni.valori(*R)["nomi_nudi"] == "esclusi"
    assert opzioni.ripristina("connector", "textor") == {}                           # nessuna opzione, nessuna riga


@pytest.mark.req("REQ-UI-30")
def test_il_connettore_riceve_le_opzioni(amministratore):
    opzioni.salva("connector", "mezzogiorno-medievale", {"persone_nomi_pieni": "documento"}, amministratore)
    c = opzioni.connettore("mezzogiorno-medievale")
    assert c.cfg["persons"]["identity"] == "document_key" and c.opzioni["persone_nomi_pieni"] == "documento"
    assert opzioni.connettore("textor").__class__.__name__ == "TextorConnector"


# ------------------------------------------------------------------ lingua e verso dell'unione
@pytest.mark.req("REQ-ARR-28")
def test_lingua_dei_nomi():
    assert unioni.lingua("Carlo I d'Angiò") == "italiano"
    assert unioni.lingua("Giovanni di Trani") == "italiano"
    assert unioni.lingua("Karolus") == "latino"
    assert unioni.lingua("Iohannes de Trano") == "latino"
    assert unioni.lingua("Riccardi filius") == "latino"
    assert unioni.lingua("Xyz") == ""


def _persona(label, **kw):
    return Entity.objects.create(kind="person", label=label, **kw)


@pytest.mark.django_db
@pytest.mark.req("REQ-ARR-28")
def test_verso_dei_criteri():
    carlo, karolus = _persona("Carlo I d'Angiò"), _persona("Karolus")
    p, v, c = unioni.principale(karolus, carlo, ["lingua", "anzianita"], "italiano")
    assert (p, v, c) == (carlo, karolus, "lingua")
    p, v, c = unioni.principale(carlo, karolus, ["lingua"], "latino")
    assert (p, v, c) == (karolus, carlo, "lingua")
    ExternalId.objects.create(entity=karolus, scheme="wikidata", value="Q1")
    assert unioni.principale(carlo, karolus, ["identificativi", "lingua"])[0] == karolus
    a, b = _persona("Petrus de Prova"), _persona("Petrus de Prova")
    assert unioni.principale(b, a, ["lingua", "identificativi", "menzioni", "fonti"]) == (a, b, "")     # nessuno distingue
    assert unioni.principale(b, a, ["anzianita"])[0] == a


# ------------------------------------------------------------------ «unire» in revisione
def _anomalia(a, b, rule="duplicato_candidato"):
    return Anomaly.objects.create(code="x", level="base dati", rule=rule, severity="media", target=f"entita-{a.pk}, entita-{b.pk}",
                                  message="forse la stessa persona", decision="tenere entrambi",
                                  evidence={"entita": [a.pk, b.pk], "etichette": [a.label, b.label], "probabilita": .97})


@pytest.mark.req("REQ-ARR-28")
def test_unire_un_duplicato_in_revisione(client_amministratore):
    karolus = _persona("Karolus", attrs={"forme": ["Karolo"]})
    carlo = _persona("Carlo I d'Angiò")
    altra = _persona("Karoli", merged_into=karolus)                        # variante già ricondotta a Karolus
    an = _anomalia(karolus, carlo)
    r = client_amministratore.post(f"/api/anomalie/{an.pk}/decide/", {"decision": "unire", "reason": "stesso re"}, format="json")
    assert r.status_code == 200 and r.json()["decision"] == "unire"
    for e in (karolus, carlo, altra):
        e.refresh_from_db()
    assert karolus.merged_into == carlo and altra.merged_into == carlo and carlo.merged_into is None
    assert {"Karolus", "Karolo"} <= set(carlo.attrs["forme"])
    assert carlo.attrs["storia"][-1]["tipo"] == "riceve" and carlo.attrs["storia"][-1]["criterio"] == "lingua"
    assert karolus.attrs["storia"][-1] | {"il": ""} == {"tipo": "unisci", "bersaglio": carlo.pk, "da": "admin",
                                                     "motivo": "stesso re", "criterio": "lingua", "il": ""}
    an.refresh_from_db()
    assert an.evidence["unione"] == {"principale": carlo.pk, "variante": karolus.pk, "criterio": "lingua",
                                        "spostate": [altra.pk]}
    # di nuovo: le due schede sono già la stessa
    r = client_amministratore.post(f"/api/anomalie/{an.pk}/decide/", {"decision": "unire", "reason": "x"}, format="json")
    assert r.status_code == 400 and r.json()["errore"] == "le due schede sono già la stessa"


@pytest.mark.req("REQ-ARR-28", "REQ-VAL-G9")
def test_unire_solo_coppie_di_schede(client_amministratore, versione):
    # ogni anomalia che indica due schede si può decidere unendole, qualunque controllo l'abbia trovata
    c, d = _persona("Iohannes de Prova"), _persona("Iohannes de Prua")
    altra = _anomalia(c, d, rule="identificativo_condiviso_portale")
    assert "unire" in [x["decisione"] for x in client_amministratore.get(f"/api/anomalie/{altra.pk}/").json()["scelte"]]
    r = client_amministratore.post(f"/api/anomalie/{altra.pk}/decide/", {"decision": "unire", "reason": "x"}, format="json")
    assert r.status_code == 200
    c.refresh_from_db(); d.refresh_from_db()
    assert c.merged_into_id == d.pk or d.merged_into_id == c.pk
    a, b = _persona("Petrus de Prova"), _persona("Petrus de Prua")
    luogo = Entity.objects.create(kind="place", label="Prova")
    misto = _anomalia(a, luogo)
    r = client_amministratore.post(f"/api/anomalie/{misto.pk}/decide/", {"decision": "unire", "reason": "x"}, format="json")
    assert r.json()["errore"] == "non si uniscono schede di tipo diverso"
    sparita = _anomalia(a, b)
    b.delete()          # resta una scheda sola: «unire» non si offre più
    r = client_amministratore.post(f"/api/anomalie/{sparita.pk}/decide/", {"decision": "unire", "reason": "x"}, format="json")
    assert r.status_code == 400 and "non valida" in r.json()["errore"]
    r = client_amministratore.post("/api/anomalie/decidi-in-blocco/", {"version": versione.pk, "decision": "unire", "reason": "x"},
                                   format="json")
    assert r.status_code == 400 and "una coppia alla volta" in r.json()["errore"]


# ------------------------------------------------------------------ unione automatica
@pytest.mark.req("REQ-ARR-28")
def test_unione_automatica_solo_se_accesa_e_con_nomi_pieni(amministratore):
    a, b = _persona("Riccardo de Rebursa"), _persona("Riccardus de Rebursa")
    nudo1, nudo2 = _persona("Roberto"), _persona("Robertus")

    def f(x, y, p):
        return Finding(rule="duplicato_candidato", level="base dati", target="", message="",
                       evidence={"entita": [x.pk, y.pk], "etichette": [x.label, y.label], "probabilita": p})
    trovati = [f(a, b, .995), f(nudo1, nudo2, .999), f(a, nudo1, .5),
               Finding(rule="altro", level="", target="", message="", evidence={})]
    assert unioni.unioni_automatiche(trovati) == []                       # spenta per impostazione
    opzioni.salva(*R, {"unione_automatica": True}, amministratore)
    fatte = unioni.unioni_automatiche(trovati + [f(a, b, .996)])
    assert len(fatte) == 1 and fatte[0]["criterio"] == "anzianita"        # una sola volta; i nomi nudi mai
    assert fatte[0]["principale"] == a.pk and Entity.objects.get(pk=b.pk).merged_into_id == a.pk
    assert Entity.objects.get(pk=b.pk).attrs["storia"][-1]["da"] == "regola"
    assert Entity.objects.get(pk=nudo2.pk).merged_into_id is None


@pytest.mark.req("REQ-ARR-28")
def test_controllo_dei_duplicati_con_le_opzioni(amministratore, fonte, monkeypatch):
    """Nel controllo dell'intera base le opzioni prevalgono sulla politica; con l'unione automatica le coppie si ricalcolano."""
    from apps.quality.controls import validate_portal
    altra = Source.objects.create(slug="altra", title="Altra", portal="Textor", connector="textor", kind="narrativa")
    for s, etichetta in ((fonte, "Galvano Lancia"), (altra, "Galvanus Lancea")):
        v = SourceVersion.objects.create(source=s, sha256=s.slug.ljust(64, "0"), outcome="accettato", file_path="x")
        d = Document.objects.create(version=v, xml_id="d", title="d")
        seg = Segment.objects.create(document=d, index=0, text=etichetta)
        e = _persona(etichetta)
        ExternalId.objects.create(entity=e, scheme="source", value=f"{s.slug}#x")
        Mention.objects.create(segment=seg, entity=e, surface=etichetta, start=0, end=len(etichetta), **M)
    validate_portal()
    coppia = Anomaly.objects.get(rule="duplicato_candidato", active=True)
    originale = opzioni.valori                                            # coppia di prova poco probabile: soglia di prova
    monkeypatch.setattr(opzioni, "valori", lambda t, n: {**originale(t, n), "unione_automatica": True,
                                                         "soglia_unione_automatica": coppia.evidence["probabilita"] - .01}
                        if (t, n) == R else originale(t, n))
    validate_portal()
    assert Entity.objects.filter(label__startswith="Galvan", merged_into__isnull=False).count() == 1
    assert not Anomaly.objects.filter(rule="duplicato_candidato", active=True).exists()


# ------------------------------------------------------------------ confronto di una fonte con le schede
@pytest.mark.req("REQ-ARR-27", "REQ-ARR-28")
def test_confronto_propone_unioni_identificazioni_ed_errori(client_amministratore, amministratore, fonte):
    from apps.prosopography.confronto import confronta
    altra = Source.objects.create(slug="registri", title="Registri", portal="MM", connector="mezzogiorno-medievale", kind="documentaria")
    Entity.objects.create(kind="place", label="Napoli", attrs={"forme": ["Neapoli"]})

    def scrivi(s, docs):
        v = SourceVersion.objects.create(source=s, sha256=s.slug.ljust(64, "1"), outcome="accettato", file_path="x")
        out = {}
        for i, nomi in enumerate(docs):
            d = Document.objects.create(version=v, xml_id=f"d{i}", title=f"d{i}")
            seg = Segment.objects.create(document=d, index=i, text=" ".join(nomi))
            for n in nomi:
                e = out.get((i, n)) or _persona(n)
                out[(i, n)] = e
                Mention.objects.create(segment=seg, entity=e, surface=n, start=0, end=len(n), **M)
        return v, out
    _, nostre = scrivi(altra, [["Riccardi de Rebursa", "Roberto", "Neapoli", "Cisterciensis", "magister"],
                               ["Riccardo de Rebursa", "Robertus", "Theutonicus"]])
    _, loro = scrivi(fonte, [["Riccardus de Rebursa", "Galvano Lancia"]])
    ExternalId.objects.create(entity=loro[(0, "Riccardus de Rebursa")], scheme="wikidata", value="Q42")
    lavoro = Arricchimento.objects.create(modulo="confronto-fonte-schede", parametri={"fonte": altra.pk}, avviato_da=amministratore)
    assert confronta(lavoro)["proposte_di_unione"] == 0         # pochi dati: le coppie sono solo «possibili»
    Proposta.objects.all().delete()
    opzioni.salva("enricher", "confronto-fonte-schede", {"anche_possibili": True}, amministratore)
    esito = confronta(lavoro)
    assert esito["persone_della_fonte"] == 8 and esito["proposte_di_unione"] >= 2
    assert esito["di_cui_identificazioni"] >= 1 and esito["errori_di_individuazione"] == 4
    unisci = Proposta.objects.filter(tipo="unisci")
    assert not unisci.filter(entita__label__startswith="Robert").exists()           # i nomi nudi non si propongono
    riccardo_wd = loro[(0, "Riccardus de Rebursa")]
    assert unisci.filter(bersaglio=riccardo_wd, nota__startswith="Identificazione").exists()
    assert unisci.filter(entita=nostre[(1, "Riccardo de Rebursa")]).exists() or unisci.filter(bersaglio=nostre[(1, "Riccardo de Rebursa")]).exists()
    escludi = {p.entita.label: p.nota for p in Proposta.objects.filter(tipo="escludi")}
    assert set(escludi) == {"Neapoli", "Cisterciensis", "magister", "Theutonicus"}
    assert "luogo del portale" in escludi["Neapoli"] and "etnico" in escludi["Theutonicus"]
    assert "minuscola" in escludi["magister"] and "istituzioni" in escludi["Cisterciensis"]
    # la seconda volta non si ripete nulla
    di_nuovo = confronta(lavoro)
    assert di_nuovo["proposte_di_unione"] == 0 and di_nuovo["errori_di_individuazione"] == 0
    assert di_nuovo["gia_proposte_o_decise"] >= 2


@pytest.mark.req("REQ-ARR-27")
def test_confronto_dal_pannello_e_condizioni(client_amministratore, amministratore, fonte):
    from apps.prosopography.confronto import confronta
    moduli = client_amministratore.get("/api/arricchimenti/moduli/").json()
    m = next(x for x in moduli if x["nome"] == "confronto-fonte-schede")
    assert m["parametri"] == [{"nome": "fonte", "tipo": "fonte", "etichetta": "Fonte", "predefinito": None}]
    for dati, messaggio in (({}, "scegli una fonte"), ({"fonte": 999999}, "non esiste")):
        r = client_amministratore.post("/api/arricchimenti/", {"modulo": "confronto-fonte-schede", **dati})
        assert r.status_code == 400 and messaggio in r.json()["errore"]
    r = client_amministratore.post("/api/arricchimenti/", {"modulo": "confronto-fonte-schede", "fonte": fonte.pk})
    assert r.status_code == 202
    lavoro = Arricchimento.objects.get(pk=r.json()["id"])
    assert lavoro.stato == "errore" and "non ha versioni importate" in lavoro.errore
    senza = Arricchimento.objects.create(modulo="confronto-fonte-schede", parametri={"fonte": fonte.pk})
    with pytest.raises(ValueError, match="serve l'amministratore"):
        confronta(senza)
    opzioni.salva("enricher", "confronto-fonte-schede", {"errori_individuazione": False, "stessa_fonte": False}, amministratore)
    v = SourceVersion.objects.create(source=fonte, sha256="2" * 64, outcome="accettato", file_path="x")
    d = Document.objects.create(version=v, xml_id="d", title="d")
    seg = Segment.objects.create(document=d, index=0, text="x")
    for n in ("Cisterciensis", "Petrus de Prova"):
        Mention.objects.create(segment=seg, entity=_persona(n), surface=n, start=0, end=1, **M)
    esito = confronta(Arricchimento.objects.create(modulo="confronto-fonte-schede", parametri={"fonte": fonte.pk},
                                                   avviato_da=amministratore))
    assert esito["errori_di_individuazione"] == 0 and esito["proposte_di_unione"] == 0
