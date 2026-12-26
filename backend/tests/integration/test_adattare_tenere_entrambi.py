"""«Adattare» e «tenere entrambi» cambiano i dati anche quando si cambia decisione (REQ-VAL-D1).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.prosopography.models import Entity, ExternalId
from apps.prosopography.unioni import unioni_automatiche
from apps.quality.controls import validate_portal
from apps.quality.models import Anomaly
from apps.sources.services import rielabora_versione

pytestmark = [pytest.mark.django_db, pytest.mark.req("REQ-VAL-D1", "REQ-VAL-G9")]


def _decidi(client, a, decisione, stato=200):
    r = client.post(f"/api/anomalie/{a.pk}/decide/", {"decision": decisione, "reason": "verificato"}, format="json")
    assert r.status_code == stato, r.json()
    a.refresh_from_db()
    return r.json()


def _scelte(client, a):
    return [x["decisione"] for x in client.get(f"/api/anomalie/{a.pk}/").json()["scelte"]]


def _persona(label, **kw):
    return Entity.objects.create(kind="person", label=label, **kw)


def _coppia(a, b, rule="duplicato_candidato"):
    return Anomaly.objects.create(code="x", level="base dati", rule=rule, severity="media",
                                  target=f"entita-{a.pk}, entita-{b.pk}", message="forse la stessa", decision="tenere entrambi",
                                  evidence={"entita": [a.pk, b.pk], "etichette": [a.label, b.label], "probabilita": .99})


def _rilegge(*schede):
    for e in schede:
        e.refresh_from_db()


def test_voce_di_rinvio_separata_e_ricondotta(versione, client_amministratore):
    a = versione.anomalies.get(rule="voce_di_rinvio")
    voce = ExternalId.objects.get(scheme="source", value=a.target).entity
    principale = voce.merged_into
    assert principale is not None and a.decision == "adattare"
    assert _scelte(client_amministratore, a) == ["accettare", "adattare", "tenere entrambi", "rinviare", "rifiutare"]

    assert _decidi(client_amministratore, a, "adattare")["effetto"]["cambiati"] == 0      # l'importazione l'ha già fatto
    assert _decidi(client_amministratore, a, "tenere entrambi")["effetto"]["cambiati"] == 1
    _rilegge(voce)
    assert voce.merged_into is None and voce.attrs["storia"][-1]["tipo"] == "separa"
    assert _decidi(client_amministratore, a, "tenere entrambi")["effetto"]["cambiati"] == 0

    rielabora_versione(versione, completa=True)                                    # la rilettura non rifà l'unione
    _rilegge(voce, a)
    assert voce.merged_into is None and a.decision == "tenere entrambi"

    _decidi(client_amministratore, a, "adattare")
    _rilegge(voce)
    assert voce.merged_into == principale
    rielabora_versione(versione, completa=True)
    _rilegge(voce)
    assert voce.merged_into == principale


def test_da_escludi_ad_adattare_la_scheda_rientra(versione, client_amministratore):
    a = versione.anomalies.get(rule="voce_di_rinvio")
    voce = ExternalId.objects.get(scheme="source", value=a.target).entity
    _decidi(client_amministratore, a, "rifiutare")
    _rilegge(voce)
    assert voce.attrs["escluso_dalle_reti"] is True
    _decidi(client_amministratore, a, "adattare")
    _rilegge(voce)
    assert "escluso_dalle_reti" not in voce.attrs and voce.merged_into is not None and a.tiene_fuori is False


def test_una_rilettura_non_annulla_cio_che_si_decide_dopo(versione, client_amministratore):
    a = versione.anomalies.get(rule="voce_di_rinvio")
    voce = ExternalId.objects.get(scheme="source", value=a.target).entity
    _decidi(client_amministratore, a, "tenere entrambi")
    altra = _persona("Un'altra persona")
    voce.refresh_from_db()
    voce.attrs["storia"].append({"tipo": "unisci", "bersaglio": altra.pk})
    voce.merged_into = altra
    voce.save()
    rielabora_versione(versione, completa=True)
    _rilegge(voce)
    assert voce.merged_into == altra


def test_varianti_di_un_luogo_anche_piu_di_due(versione, client_amministratore):
    luoghi = [Entity.objects.create(kind="place", label=x) for x in ("Lucera", "Luceria, oggi Lucera", "Nucera, oggi Lucera")]
    for i, e in enumerate(luoghi):
        ExternalId.objects.create(entity=e, scheme="source", value=f"prova#l{i}")
    a = Anomaly.objects.create(version=versione, code="V", level="edizione", rule="identificativo_condiviso_luoghi_variante",
                               severity="bassa", target="prova#l1, prova#l0, prova#l2", message="x", decision="adattare",
                               evidence={"voci": [luoghi[1].label, luoghi[0].label, luoghi[2].label]})
    assert _scelte(client_amministratore, a) == ["accettare", "adattare", "tenere entrambi"]
    assert _decidi(client_amministratore, a, "adattare")["effetto"]["cambiati"] == 2
    _rilegge(*luoghi)
    assert [e.merged_into for e in luoghi] == [None, luoghi[0], luoghi[0]]
    assert _decidi(client_amministratore, a, "tenere entrambi")["effetto"]["cambiati"] == 2
    _rilegge(*luoghi)
    assert [e.merged_into for e in luoghi] == [None, None, None]
    assert not luoghi[0].attrs["forme"]                              # le forme arrivate con le varianti se ne vanno


def test_unire_poi_tenere_entrambi_rimette_tutto_com_era(client_amministratore):
    karolus = _persona("Karolus", attrs={"forme": ["Karolo"]})
    carlo = _persona("Carlo I d'Angiò", attrs={"forme": ["Carlo d'Angiò"]})
    variante = _persona("Karoli", merged_into=karolus)
    sua = _persona("Carlo re", merged_into=carlo)
    a = _coppia(karolus, carlo)
    assert _scelte(client_amministratore, a) == ["accettare", "tenere entrambi", "unire"]
    _decidi(client_amministratore, a, "unire")
    _rilegge(karolus, carlo, variante)
    assert karolus.merged_into == carlo == variante.merged_into
    _decidi(client_amministratore, a, "accettare")                    # «va bene» lascia le schede come sono
    _rilegge(karolus)
    assert karolus.merged_into == carlo
    _decidi(client_amministratore, a, "tenere entrambi")
    _rilegge(karolus, carlo, variante, sua)
    assert karolus.merged_into is None and carlo.merged_into is None
    assert variante.merged_into == karolus and sua.merged_into == carlo
    assert carlo.attrs["forme"] == ["Carlo d'Angiò"] and "unione" not in a.evidence


def test_unione_tra_forme_canoniche_si_annulla_sul_legame_giusto(client_amministratore):
    p, q = _persona("Carlo I d'Angiò"), _persona("Karolus")
    x, y = _persona("Carlo re", merged_into=p), _persona("Karoli", merged_into=q)
    a = _coppia(x, y)
    _decidi(client_amministratore, a, "unire")
    _decidi(client_amministratore, a, "tenere entrambi")
    _rilegge(p, q, x, y)
    assert (p.merged_into, q.merged_into, x.merged_into, y.merged_into) == (None, None, p, q)


def test_due_varianti_di_una_terza_scheda_non_si_indovina(client_amministratore):
    z = _persona("Terza")
    x, y = _persona("Una", merged_into=z), _persona("Due", merged_into=z)
    a = _coppia(x, y)
    assert "terza" in _decidi(client_amministratore, a, "tenere entrambi", 400)["errore"]
    _rilegge(x, y)
    assert x.merged_into == z == y.merged_into and a.decision_status == Anomaly.DecisionStatus.AUTO
    r = client_amministratore.post("/api/anomalie/selezione/", {"ids": [a.pk], "decision": "tenere entrambi", "reason": "x"},
                                   format="json").json()
    assert (r["fatte"], r["saltate"]) == (0, 1)                       # in blocco si salta, senza fermare le altre


def test_catena_e_cerchio(client_amministratore):
    c = _persona("In fondo")
    b = _persona("In mezzo", merged_into=c)
    inizio = _persona("Inizio", merged_into=b)
    p1, p2 = _persona("Uno"), _persona("Altro")
    p1.merged_into, p2.merged_into = p2, p1
    p1.save(), p2.save()
    validate_portal()
    catena = Anomaly.objects.get(rule="riconduzione_a_catena")
    _decidi(client_amministratore, catena, "adattare")
    _rilegge(inizio)
    assert inizio.merged_into == c
    _decidi(client_amministratore, catena, "tenere entrambi")
    _rilegge(inizio, b)
    assert inizio.merged_into is None and b.merged_into == c
    _decidi(client_amministratore, Anomaly.objects.get(rule="riconduzione_ciclica"), "tenere entrambi")
    _rilegge(p1, p2)
    assert p1.merged_into is None and p2.merged_into is None


def test_adattare_rovescia_un_unione_nel_verso_opposto(versione, client_amministratore):
    a = versione.anomalies.get(rule="voce_di_rinvio")
    voce = ExternalId.objects.get(scheme="source", value=a.target).entity
    principale = voce.merged_into
    Entity.objects.filter(pk=voce.pk).update(merged_into=None)
    Entity.objects.filter(pk=principale.pk).update(merged_into=voce)
    _decidi(client_amministratore, a, "adattare")
    _rilegge(voce, principale)
    assert voce.merged_into == principale and principale.merged_into is None


@pytest.mark.parametrize("regola", ["duplicato_candidato", "identificativo_condiviso_portale"])
def test_tenute_distinte_l_unione_automatica_non_le_tocca(client_amministratore, monkeypatch, regola):
    a, b = _persona("Riccardo de Rebursa"), _persona("Riccardus de Rebursa")
    an = _coppia(a, b, rule=regola)
    monkeypatch.setattr("apps.sources.opzioni.valori", lambda *_: {
        "unione_automatica": True, "soglia_unione_automatica": .9, "verso_unione": ["anzianita"]})
    _decidi(client_amministratore, an, "tenere entrambi")
    trovata = Anomaly(rule="duplicato_candidato", evidence=an.evidence)
    assert unioni_automatiche([trovata]) == []
    Anomaly.objects.filter(pk=an.pk).update(decision_status=Anomaly.DecisionStatus.AUTO)
    assert len(unioni_automatiche([trovata])) == 1


def test_in_blocco_con_anteprima(versione, client_amministratore):
    a = versione.anomalies.get(rule="voce_di_rinvio")
    voce = ExternalId.objects.get(scheme="source", value=a.target).entity
    altra = versione.anomalies.get(rule="figura_non_storica")
    corpo = {"ids": [a.pk, altra.pk], "decision": "tenere entrambi"}
    prova = client_amministratore.post("/api/anomalie/selezione/", {**corpo, "prova": True}, format="json").json()
    assert prova["per_tipo"][0]["n"] == 1 and "si separano" in prova["per_tipo"][0]["effetto"] and prova["saltate"] == 1
    _rilegge(voce)
    assert voce.merged_into is not None
    fatto = client_amministratore.post("/api/anomalie/selezione/", {**corpo, "reason": "distinte"}, format="json").json()
    _rilegge(voce)
    assert fatto["fatte"] == 1 and voce.merged_into is None
