from django.contrib import admin

from .models import Arricchimento, DecisionePersonale, Entity, ExternalId, Membership, NameVariant, Proposta, SchedaEliminata


class ExternalIdInline(admin.TabularInline):
    model = ExternalId
    extra = 0


class NameVariantInline(admin.TabularInline):
    model = NameVariant
    extra = 0


@admin.register(Entity)
class EntityAdmin(admin.ModelAdmin):
    list_display = ["label", "kind", "provisional", "merged_into"]
    list_filter = ["kind", "provisional"]
    search_fields = ["label", "variants__form", "external_ids__value"]
    inlines = [ExternalIdInline, NameVariantInline]
    raw_id_fields = ["merged_into"]


admin.site.register(Membership)


@admin.register(DecisionePersonale)
class DecisionePersonaleAdmin(admin.ModelAdmin):
    """Sola lettura: le decisioni personali sono dell'utente; alla base comune arrivano solo come proposte."""
    list_display = ["utente", "tipo", "entita", "bersaglio", "aggiornata_il"]
    list_filter = ["tipo"]
    search_fields = ["utente__username", "entita__label", "bersaglio__label"]
    readonly_fields = [f.name for f in DecisionePersonale._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(Proposta)
class PropostaAdmin(admin.ModelAdmin):
    list_display = ["creata_il", "autore", "tipo", "entita", "bersaglio", "stato", "decisa_da"]
    list_filter = ["stato", "tipo"]
    search_fields = ["autore__username", "entita__label", "bersaglio__label"]
    raw_id_fields = ["entita", "bersaglio"]
    readonly_fields = ["autore", "tipo", "entita", "bersaglio", "nota", "avvisi", "stato", "decisa_da", "decisa_il", "creata_il"]


@admin.register(Arricchimento)
class ArricchimentoAdmin(admin.ModelAdmin):
    """Registro dei moduli di arricchimento avviati dal pannello: si legge, non si modifica (REQ-ARR-25)."""
    list_display = ("modulo", "stato", "avviato_da", "creato_il", "finito_il", "nome_file")
    list_filter = ("modulo", "stato")
    readonly_fields = [f.name for f in Arricchimento._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SchedaEliminata)
class SchedaEliminataAdmin(admin.ModelAdmin):
    """Registro della pulizia notturna: si legge; una scheda torna con ``pulisci_schede --ripristina`` (REQ-AGG-11)."""
    list_display = ("scheda", "label", "kind", "eliminata_il")
    list_filter = ("kind", "eliminata_il")
    search_fields = ("label", "=scheda")
    readonly_fields = [f.name for f in SchedaEliminata._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
