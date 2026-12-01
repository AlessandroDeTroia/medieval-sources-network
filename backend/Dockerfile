# Medieval Sources Network – backend (Django, Celery)
# Opera di Alessandro De Troia (alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
FROM python:3.12-slim

LABEL org.opencontainers.image.title="Medieval Sources Network – backend" \
      org.opencontainers.image.authors="Alessandro De Troia <alessandrodetroia@gmail.com>" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.source="https://github.com/AlessandroDeTroia/medieval-sources-network"

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN DJANGO_SECRET_KEY=build python manage.py collectstatic --noinput \
    && useradd --create-home --uid 1000 msn && mkdir -p /data/fonti && chown -R msn /data /app
USER msn

EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "120"]
