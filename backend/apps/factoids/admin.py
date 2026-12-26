from django.contrib import admin

from .models import Conflitto, Event, Factoid, Indizio, Mention, PropostaMenzione, RelationType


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
    raw_id_fields = ["segment", "subject", "obj", "event", "date_da"]


@admin.register(PropostaMenzione)
class PropostaMenzioneAdmin(admin.ModelAdmin):
    list_display = ["testo", "entita", "nuova_label", "autore", "stato", "decisa_da", "creata_il"]
    list_filter = ["stato"]
    raw_id_fields = ["segmento", "entita", "menzione", "menzione_creata", "versione"]


@admin.register(Conflitto)
class ConflittoAdmin(admin.ModelAdmin):
    """Si leggono soltanto: si sciolgono dalla casella delle proposte, che cambia anche i dati (REQ-AGG-05)."""
    list_display = ["creato_il", "tipo", "descrizione", "caso", "versione", "stato", "decisa_da"]
    list_filter = ["stato", "tipo", "caso"]
    search_fields = ["descrizione", "passo_prima"]
    readonly_fields = [f.name for f in Conflitto._meta.fields]

    def has_add_permission(self, request):
        return False


admin.site.register(Event)


@admin.register(Indizio)
class IndizioAdmin(admin.ModelAdmin):
    list_display = ("appartenenza", "tipo", "contrario", "riferimento")
    list_filter = ("tipo", "contrario")
    raw_id_fields = ("appartenenza", "segment", "fattoide", "aggiunto_da")
