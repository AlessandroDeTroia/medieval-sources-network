"""Avvio sicuro in produzione.

Con DJANGO_DEBUG=False il server web (gunicorn) e i processi Celery non partono se la chiave segreta è quella
di esempio o è debole: firma sessioni, token CSRF e reimpostazioni delle password, e chi la conosce può
falsificarli. I criteri sono quelli del controllo security.W009 di Django (almeno 50 caratteri, almeno
5 caratteri diversi, nessun prefisso «django-insecure-»), più i valori di esempio del progetto.
`manage.py check --deploy` riporta gli stessi problemi come errori (msn.E001).

I comandi di gestione (migrate, collectstatic, test) non sono bloccati: servono anche durante la
costruzione delle immagini e il collaudo, dove non c'è un segreto da proteggere.

Medieval Sources Network – opera di Alessandro De Troia (alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516).
AGPL-3.0-or-later.
"""
from django.core import checks
from django.core.exceptions import ImproperlyConfigured

# valori di esempio distribuiti con il progetto (settings.py e .env.example)
CHIAVI_DI_ESEMPIO = frozenset({
    "solo-per-sviluppo-locale-da-cambiare",
    "cambiami-con-una-stringa-lunga-e-casuale",
})
LUNGHEZZA_MINIMA = 50
CARATTERI_DIVERSI = 5


def problemi_chiave(secret_key: str) -> list[str]:
    """Perché la chiave segreta non va usata in produzione (lista vuota: va bene)."""
    if not secret_key:
        return ["DJANGO_SECRET_KEY è vuota"]
    if secret_key in CHIAVI_DI_ESEMPIO:
        return ["DJANGO_SECRET_KEY è ancora il valore di esempio"]
    problemi = []
    if len(secret_key) < LUNGHEZZA_MINIMA:
        problemi.append(f"DJANGO_SECRET_KEY ha {len(secret_key)} caratteri (ne servono almeno {LUNGHEZZA_MINIMA})")
    if len(set(secret_key)) < CARATTERI_DIVERSI:
        problemi.append(f"DJANGO_SECRET_KEY usa meno di {CARATTERI_DIVERSI} caratteri diversi")
    if secret_key.startswith("django-insecure-"):
        problemi.append("DJANGO_SECRET_KEY è una chiave generata per lo sviluppo (django-insecure-)")
    return problemi


AIUTO = ("Generarne una con: python -c \"import secrets; print(secrets.token_urlsafe(64))\" "
         "e scriverla in .env (vedi docs/installazione.md).")


def verifica_avvio(settings=None) -> None:
    """Chiamata all'avvio di gunicorn (config.wsgi) e dei processi Celery: in produzione rifiuta una chiave debole."""
    if settings is None:
        from django.conf import settings
    if settings.DEBUG:
        return
    problemi = problemi_chiave(settings.SECRET_KEY)
    if problemi:
        raise ImproperlyConfigured("Avvio in produzione rifiutato: " + "; ".join(problemi) + ". " + AIUTO)


@checks.register(checks.Tags.security, deploy=True)
def controllo_chiave(app_configs=None, **kwargs):
    from django.conf import settings
    return [checks.Error(p, hint=AIUTO, id="msn.E001") for p in problemi_chiave(settings.SECRET_KEY)]
