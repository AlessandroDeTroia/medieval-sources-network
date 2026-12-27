"""Impostazioni Django di Medieval Sources Network.

Copyright (C) 2026 Alessandro De Troia (ORCID 0009-0004-0661-6516).
Licenza: GNU AGPL v3.0 o successiva.

Tutti i valori sensibili arrivano da variabili d'ambiente (vedi .env.example).
"""
from pathlib import Path

import environ
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
)

SECRET_KEY = env("DJANGO_SECRET_KEY", default="solo-per-sviluppo-locale-da-cambiare")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=["http://localhost:8080", "http://localhost:5173"])

# HTTPS (MSN_HTTPS=True quando il portale è pubblicato dietro un proxy che termina TLS, vedi docs/installazione.md):
# reindirizzamento a https, cookie di sessione e CSRF solo su https, HSTS. Il proxy deve passare
# X-Forwarded-Proto; l'nginx dell'interfaccia lo inoltra a Django. La verifica di salute resta raggiungibile
# in http dall'interno della rete di Docker.
HTTPS = env.bool("MSN_HTTPS", default=False)
if HTTPS:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^api/salute/$"]
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = env.int("MSN_HSTS_SECONDI", default=31536000)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool("MSN_HSTS_SOTTODOMINI", default=False)
    SECURE_HSTS_PRELOAD = env.bool("MSN_HSTS_PRELOAD", default=False)
SECURE_REFERRER_POLICY = "same-origin"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "apps.sources",
    "apps.prosopography",
    "apps.factoids",
    "apps.quality",
    "apps.networks",
    "apps.notifications",
    "apps.publicapi",
    "apps.feedback",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Risposte compresse quando il browser le accetta: la rete di Esplora passa da circa 500 a circa 110 KB.
    # Da Django 4.2 la compressione aggiunge byte casuali contro l'attacco BREACH (documentazione di Django,
    # «GZip middleware»): per questo si comprime qui e non nell'nginx dell'interfaccia. Non si comprime la
    # testata che nginx inserisce nelle pagine (config/compressione.py).
    "config.compressione.Compressione",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "config.accesso.AccessoRiservatoMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {"default": env.db("DATABASE_URL", default="postgres://msn:msn@localhost:5432/msn")}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "it"
LANGUAGES = [("it", "Italiano"), ("en", "English")]
TIME_ZONE = "Europe/Rome"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Archivio delle fonti: versioni originali scaricate, mai modificate
SOURCE_STORE = Path(env("MSN_SOURCE_STORE", default=str(BASE_DIR.parent / "data" / "sources")))
# Configurazioni dichiarative dei plugin e soglie predefinite
RFM_CONFIG_DIR = BASE_DIR / "rfm" / "config"
# Authority file di Mezzogiorno medievale (luoghi.xml, persone.xml), scaricati con scripts/campione_mezzogiorno.py
MEZZOGIORNO_AUTHORITY_DIR = Path(env("MSN_MEZZOGIORNO_AUTORITA",
                                     default=str(BASE_DIR.parent / "data" / "mezzogiorno" / "download")))

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    # tentativi di accesso per indirizzo (config.accesso)
    "DEFAULT_THROTTLE_RATES": {"accesso": env("MSN_TENTATIVI_ACCESSO", default="10/min"),
                               # letture delle sezioni pubbliche per indirizzo, senza accesso (config.accesso)
                               "pubblica": env("MSN_LETTURE_PUBBLICHE", default="300/min"),
                               # suggerimenti inviati per indirizzo (apps.feedback)
                               "suggerimenti": env("MSN_LIMITE_SUGGERIMENTI", default="10/hour")},
    # proxy davanti a Django: 1 = solo l'nginx dell'interfaccia; 2 = nginx più un proxy HTTPS (Caddy…).
    # Serve a riconoscere l'indirizzo vero di chi tenta l'accesso da X-Forwarded-For.
    "NUM_PROXIES": env.int("MSN_PROXY_INTERMEDI", default=1),
}

# Cache condivisa tra i processi di gunicorn (in Docker: Valkey), usata anche per contare i tentativi di accesso
# Chiavi dei servizi esterni (Textor) salvate cifrate nel database (REQ-CON-12, docs/connettore-textor.md): la chiave
# di cifratura sta FUORI dal database, qui. Una o più chiavi Fernet separate da virgole: la prima cifra, tutte
# decifrano (per cambiarla senza perdere ciò che è salvato). Vuota: si ricava dalla DJANGO_SECRET_KEY.
MSN_CHIAVE_CIFRATURA = env("MSN_CHIAVE_CIFRATURA", default="")
MSN_TEXTOR_API = env("MSN_TEXTOR_API", default="https://www.cesura.info/textor/api/v1").rstrip("/")
# DTS pubblico di Textor: per controllare, prima di inviare, il testo da sostituire nel TEI dell'unità (REQ-CON-11)
MSN_TEXTOR_DTS = env("MSN_TEXTOR_DTS", default="https://www.cesura.info/textor/dts.php")

_cache = env("MSN_CACHE_URL", default="")
CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": _cache}
          if _cache else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Installazione di prova: tutto il portale richiede l'accesso (config.accesso, docs/installazione.md)
ACCESSO_RISERVATO = env.bool("MSN_ACCESSO_RISERVATO", default=False)
# Con l'accesso riservato, sezioni aperte a tutti in sola lettura: esplora, schede, fonti (REQ-NF-14, REQ-NF-23)
SEZIONI_PUBBLICHE = env.list("MSN_SEZIONI_PUBBLICHE", default=[])
# indirizzo pubblico del portale per gli indirizzi canonici e le mappe del sito (REQ-NF-13), es.
# https://network.cesura.info: con più nomi di dominio tutti rimandano a questo; vuoto = il nome della richiesta
MSN_URL_PUBBLICO = env("MSN_URL_PUBBLICO", default="")
# da quante menzioni una scheda non identificata e non rivista si propone ai motori di ricerca (REQ-NF-23, docs/seo.md)
INDICE_MENZIONI = env.int("MSN_INDICE_MENZIONI", default=2)
# codici di verifica della proprietà del sito (Google Search Console, Bing Webmaster Tools), scritti nella pagina
# iniziale: il solo codice o l'intera riga <meta> che danno i servizi; più codici separati da virgole (docs/seo.md)
VERIFICA_GOOGLE = env.list("MSN_VERIFICA_GOOGLE", default=[])
VERIFICA_BING = env.list("MSN_VERIFICA_BING", default=[])

# API pubblica delle schede (REQ-NF-15): richieste ammesse a ogni chiave, se non ne ha di sue (docs/api-pubblica.md)
API_LIMITE_MINUTO = env.int("MSN_API_LIMITE_MINUTO", default=60)
API_LIMITE_GIORNO = env.int("MSN_API_LIMITE_GIORNO", default=5000)

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default=CELERY_BROKER_URL)
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=False)
CELERY_TIMEZONE = TIME_ZONE
# Controlli pianificati: ogni notte su versioni e intera base di dati (ora configurabile)
CONTROLS_HOUR = env.int("MSN_CONTROLLI_ORA", default=3)
# Aggiornamento delle fonti dai portali (catalogo ed edizioni seguite): ogni notte, prima dei controlli
SOURCES_UPDATE_HOUR = env.int("MSN_ORA_AGGIORNAMENTO_FONTI", default=2)
# Pulizia delle schede senza menzioni (REQ-AGG-11): ogni notte, dopo aggiornamento e controlli; False la spegne
CLEANUP_ENABLED = env.bool("MSN_PULIZIA_SCHEDE", default=True)
CLEANUP_HOUR = env.int("MSN_PULIZIA_SCHEDE_ORA", default=5)
CELERY_BEAT_SCHEDULE = {
    "aggiornamento-fonti": {
        "task": "apps.sources.tasks.aggiornamento_notturno_fonti",
        "schedule": crontab(hour=SOURCES_UPDATE_HOUR, minute=41),
    },
    # stato delle proposte inviate a Textor (REQ-CON-13): solo se ci sono voci aperte e una chiave
    "stato-proposte-textor": {
        "task": "apps.sources.tasks.stato_proposte_textor",
        "schedule": crontab(hour=(SOURCES_UPDATE_HOUR + 23) % 24, minute=29),
    },
    "controlli-notturni": {
        "task": "apps.quality.tasks.run_checks",
        "schedule": crontab(hour=CONTROLS_HOUR, minute=17),
        "kwargs": {"trigger": "pianificata"},
    },
    "pulizia-schede": {
        "task": "apps.prosopography.tasks.pulizia_notturna_schede",
        "schedule": crontab(hour=CLEANUP_HOUR, minute=7),
    },
}

# Attribuzione mostrata dall'API e dal frontend
MSN_PROJECT = {
    "name": "Medieval Sources Network",
    "author": "Alessandro De Troia",
    "email": "alessandrodetroia@gmail.com",
    "orcid": "https://orcid.org/0009-0004-0661-6516",
    "license": "AGPL-3.0-or-later",
    # crediti (REQ-NF-12): implementato da Alessandro De Troia e da Fulvio Delle Donne
    # nel contesto del progetto CESURA
    "collaborazione": {"nome": "prof. Fulvio Delle Donne", "url": "https://www.fulviodelledonne.it"},
    "progetto": {"nome": "CESURA", "url": "https://www.cesura.info"},
    "crediti": ("Sito implementato da Alessandro De Troia (alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516) "
                "e da Fulvio Delle Donne (https://www.fulviodelledonne.it) nel contesto "
                "del progetto CESURA (https://www.cesura.info)"),
}
