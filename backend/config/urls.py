"""Indirizzi del portale."""
from django.contrib import admin
from django.urls import include, path

from config.api import project, router

admin.site.site_header = "Medieval Sources Network – amministrazione"
admin.site.site_title = "Medieval Sources Network"
admin.site.index_title = "Un progetto di Alessandro De Troia"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/progetto/", project, name="progetto"),
    path("api/", include(router.urls)),
    path("api-auth/", include("rest_framework.urls")),
]
