"""Fixture comuni ai test di integrazione: fonte, versione importata, utenti e client dell'API."""
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.sources.models import Corpus, Source
from apps.sources.services import import_version


@pytest.fixture(autouse=True)
def archivio_temporaneo(settings, tmp_path):
    settings.SOURCE_STORE = tmp_path / "archivio"
    settings.CELERY_TASK_ALWAYS_EAGER = True
    from config.celery import app
    app.conf.task_always_eager = True


@pytest.fixture
def corpus_mezzogiorno(db):
    return Corpus.objects.create(slug="mezzogiorno", name="Mezzogiorno")


@pytest.fixture
def fonte(corpus_mezzogiorno):
    s = Source.objects.create(slug="cronaca-prova", title="Cronaca di prova", portal="Textor",
                              connector="textor", kind=Source.Kind.NARRATIVA)
    s.corpora.add(corpus_mezzogiorno)
    return s


@pytest.fixture
def versione(fonte, fixture_path):
    return import_version(fonte, fixture_path)


@pytest.fixture
def studioso(db):
    return get_user_model().objects.create_user("studioso", password="x")


@pytest.fixture
def amministratore(db):
    return get_user_model().objects.create_superuser("admin", "admin@example.org", "x")


@pytest.fixture
def anonimo():
    return APIClient()


@pytest.fixture
def client_amministratore(amministratore):
    c = APIClient()
    c.force_authenticate(amministratore)
    return c


@pytest.fixture
def client_studioso(studioso):
    c = APIClient()
    c.force_authenticate(studioso)
    return c
