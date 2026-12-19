from django.contrib import admin

from .models import Event, Factoid, Mention, PropostaMenzione, RelationType


@admin.register(Mention)
class MentionAdmin(admin.ModelAdmin):
    list_display = ["surface", "entity", "provenance", "resp", "cert", "status"]
    list_filter = ["provenance", "cert", "status"]
    raw_id_fields = ["segment", "entity"]


@admin.register(RelationType)
class RelationTypeAdmin(admin.ModelAdmin):
    list_display = ["label", "code", "core_category", "parent", "symmetric", "area"]


@admin.register(Factoid)
class FactoidAdmin(admin.ModelAdmin):
    list_display = ["kind", "subject", "relation_type", "obj", "provenance", "cert", "status"]
    list_filter = ["kind", "provenance", "status"]
    raw_id_fields = ["segment", "subject", "obj", "event"]


@admin.register(PropostaMenzione)
class PropostaMenzioneAdmin(admin.ModelAdmin):
    list_display = ["testo", "entita", "nuova_label", "autore", "stato", "decisa_da", "creata_il"]
    list_filter = ["stato"]
    raw_id_fields = ["segmento", "entita", "menzione", "menzione_creata", "versione"]


admin.site.register(Event)
