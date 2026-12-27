"""Indirizzi del portale."""
from django.contrib import admin
from django.urls import include, path

from config.accesso import accedi, esci, sessione
from config.api import (explore, explore_documentation, explore_export, explore_office, explore_pair, explore_persons, explore_relations,
                        explore_save, explore_scope, health,
                        livelli_view, modulo, moduli, multilivello_view, project, router)
from config.api_qualita import qualita, scheda_corpus, scheda_esplorazione, scheda_rete
from config.api_textor import (textor_anteprima, textor_candidate, textor_chiave, textor_invia, textor_invii, textor_invio,
                               textor_riferimenti, textor_stato, textor_verifica)
from config.seo import robots_txt, sitemap_indice, sitemap_pagine, sitemap_schede, testa

admin.site.site_header = "Medieval Sources Network – amministrazione"
admin.site.site_title = "Medieval Sources Network"
admin.site.index_title = ("Implementato da Alessandro De Troia e da Fulvio Delle Donne, "
                          "progetto CESURA")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/progetto/", project, name="progetto"),
    # motori di ricerca (REQ-NF-13): testata per nginx, robots.txt e mappe del sito
    path("api/seo/testa/", testa, name="seo-testa"),
    path("robots.txt", robots_txt, name="robots"),
    path("sitemap.xml", sitemap_indice, name="sitemap"),
    path("sitemap-pagine.xml", sitemap_pagine, name="sitemap-pagine"),
    path("sitemap-schede-<int:pagina>.xml", sitemap_schede, name="sitemap-schede"),
    path("api/salute/", health, name="salute"),
    path("api/sessione/", sessione, name="sessione"),
    path("api/sessione/accedi/", accedi, name="accedi"),
    path("api/sessione/esci/", esci, name="esci"),
    path("api/esplora/", explore, name="esplora"),
    path("api/esplora/ambito/", explore_scope, name="esplora-ambito"),
    path("api/esplora/persone/", explore_persons, name="esplora-persone"),
    path("api/esplora/documentazione/", explore_documentation, name="esplora-documentazione"),
    path("api/esplora/ufficio/", explore_office, name="esplora-ufficio"),
    path("api/esplora/scheda/", scheda_esplorazione, name="esplora-scheda"),
    # indicatori d'insieme e schede di qualità (REQ-QUA-08, REQ-QUA-09)
    path("api/qualita/", qualita, name="qualita"),
    path("api/qualita/scheda/", scheda_corpus, name="qualita-scheda"),
    path("api/reti/<int:pk>/scheda/", scheda_rete, name="rete-scheda"),
    path("api/esplora/legame/", explore_pair, name="esplora-legame"),
    path("api/esplora/esporta/", explore_export, name="esplora-esporta"),
    path("api/esplora/salva/", explore_save, name="esplora-salva"),
    path("api/esplora/relazioni/", explore_relations, name="esplora-relazioni"),
    path("api/moduli/", moduli, name="moduli"),
    path("api/multilivello/", multilivello_view, name="multilivello"),
    path("api/livelli/", livelli_view, name="livelli"),
    path("api/moduli/<str:tipo>/<str:nome>/", modulo, name="modulo"),
    path("api/textor/chiave/", textor_chiave, name="textor-chiave"),
    path("api/textor/chiave/verifica/", textor_verifica, name="textor-verifica"),
    path("api/textor/candidate/", textor_candidate, name="textor-candidate"),
    path("api/textor/anteprima/", textor_anteprima, name="textor-anteprima"),
    path("api/textor/invia/", textor_invia, name="textor-invia"),
    path("api/textor/invii/", textor_invii, name="textor-invii"),
    path("api/textor/invii/<int:pk>/", textor_invio, name="textor-invio"),
    path("api/textor/stato/", textor_stato, name="textor-stato"),
    path("api/textor/riferimenti/", textor_riferimenti, name="textor-riferimenti"),
    # API pubblica delle schede con chiave, e gestione delle chiavi (REQ-NF-15)
    path("api/", include("apps.publicapi.urls")),
    # suggerimenti di chi consulta il portale (REQ-UI-67)
    path("api/", include("apps.feedback.urls")),
    path("api/", include(router.urls)),
    path("api-auth/", include("rest_framework.urls")),
]
