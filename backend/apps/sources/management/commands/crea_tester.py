"""Crea (o reimposta) l'account di un tester: python manage.py crea_tester <nome> [--email ...].

Genera una password casuale e la stampa una sola volta: va comunicata al tester per un canale privato.
L'account non ha accesso all'amministrazione. Rieseguendo il comando per un nome esistente si genera una
nuova password (per esempio se il tester l'ha persa).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import secrets

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Crea l'account di un tester con una password casuale e la stampa"

    def add_arguments(self, parser):
        parser.add_argument("nome")
        parser.add_argument("--email", default="")

    def handle(self, *args, **o):
        User = get_user_model()
        password = secrets.token_urlsafe(12)
        user, creato = User.objects.get_or_create(username=o["nome"], defaults={"email": o["email"]})
        if o["email"]:
            user.email = o["email"]
        user.set_password(password)
        user.is_active = True
        user.save()
        azione = "creato" if creato else "password reimpostata per"
        self.stdout.write(f"Account {azione} «{user.username}». Password (si vede solo ora): {password}")
