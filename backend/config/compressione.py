"""Compressione delle risposte di Django, tranne i frammenti che nginx inserisce nelle pagine.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from django.middleware.gzip import GZipMiddleware

# La testata di ogni pagina (REQ-NF-13) arriva a nginx con SSI e finisce tale e quale dentro index.html:
# compressa, il browser mostrerebbe i byte del gzip in cima alla pagina e la testata non varrebbe.
NON_COMPRIMERE = frozenset({"/api/seo/testa/"})


class Compressione(GZipMiddleware):
    def process_response(self, request, response):
        if request.path in NON_COMPRIMERE:
            return response
        return super().process_response(request, response)
