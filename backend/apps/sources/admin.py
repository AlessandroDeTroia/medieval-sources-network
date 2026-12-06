from django import forms
from django.contrib import admin

from .models import Corpus, Document, Edizione, Source, SourceVersion


class SourceVersionForm(forms.ModelForm):
    class Meta:
        model = SourceVersion
        fields = "__all__"

    def clean(self):
        data = super().clean()
        # riammissione o rifiuto richiedono sempre una motivazione
        if "outcome" in self.changed_data and not (data.get("outcome_reason") or "").strip():
            self.add_error("outcome_reason", "Per cambiare l'esito serve una motivazione")
        return data


@admin.register(Corpus)
class CorpusAdmin(admin.ModelAdmin):
    list_display = ["name", "area"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ["title", "portal", "connector", "kind", "licence"]
    list_filter = ["portal", "kind", "corpora"]
    search_fields = ["title", "slug"]


@admin.register(Edizione)
class EdizioneAdmin(admin.ModelAdmin):
    """Catalogo dei portali: scegliere che cosa importare e che cosa seguire ogni notte."""
    list_display = ["titolo", "codice", "portale", "gruppo", "periodo", "consistenza", "fonte", "segui",
                    "presente", "controllata_il", "esito"]
    list_filter = ["portale", "gruppo", "segui", "presente", ("fonte", admin.EmptyFieldListFilter)]
    search_fields = ["titolo", "codice", "curatori"]
    autocomplete_fields = ["fonte"]
    readonly_fields = ["portale", "codice", "url", "gruppo", "curatori", "periodo", "consistenza", "doi",
                       "dimensione", "note", "presente", "visto_il", "controllata_il", "esito"]
    actions = ["importa", "segui_ogni_notte", "smetti_di_seguire"]

    @admin.action(description="Importa ora dal portale (in coda)")
    def importa(self, request, queryset):
        from .tasks import importa_edizione_dal_portale
        for ed in queryset:
            importa_edizione_dal_portale.delay(ed.pk)
        self.message_user(request, f"{queryset.count()} edizioni in coda: l'esito compare nella colonna «Esito».")

    @admin.action(description="Segui: controlla ogni notte se c'è una versione nuova")
    def segui_ogni_notte(self, request, queryset):
        self.message_user(request, f"{queryset.update(segui=True)} edizioni seguite.")

    @admin.action(description="Smetti di seguire")
    def smetti_di_seguire(self, request, queryset):
        self.message_user(request, f"{queryset.update(segui=False)} edizioni non più seguite.")


@admin.register(SourceVersion)
class SourceVersionAdmin(admin.ModelAdmin):
    form = SourceVersionForm
    list_display = ["source", "label", "retrieved_at", "outcome"]
    list_filter = ["outcome", "source"]
    readonly_fields = ["sha256", "file_path", "retrieved_at", "meta", "diagnosis", "indicators", "evaluation"]
    fields = ["source", "label", "doi", "outcome", "outcome_reason", "sha256", "file_path", "retrieved_at",
              "meta", "diagnosis", "indicators", "evaluation"]


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["title", "doc_type", "version"]
    search_fields = ["title", "xml_id"]
