from django.contrib import admin

from .models import Entity, ExternalId, Membership, NameVariant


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
