from django.contrib import admin

from .models import Event, Factoid, Mention, RelationType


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


admin.site.register(Event)
