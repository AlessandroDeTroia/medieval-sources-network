from django import forms
from django.contrib import admin

from .models import Corpus, Document, Edizione, LavoroNonRitrovato, Source, SourceVersion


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
    list_display = ["name", "area", "copertura_da", "copertura_a"]
    prepopulated_fields = {"slug": ["name"]}
    fieldsets = [(None, {"fields": ["slug", "name", "area", "description"]}),
                 ("Periodo coperto (ultimo anello delle date ereditate, docs/date-ereditate.md)",
                  {"fields": ["copertura_da", "copertura_a", "datazione_nota"]})]


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ["title", "portal", "connector", "kind", "licence", "copertura_da", "copertura_a"]
    list_filter = ["portal", "kind", "corpora"]
    search_fields = ["title", "slug"]
    fieldsets = [(None, {"fields": ["slug", "title", "portal", "portal_url", "connector", "kind", "editor", "licence",
                                    "corpora"]}),
                 ("Datazione dell'opera (docs/date-ereditate.md)", {
                     "description": "Il periodo coperto (fatti narrati o atti registrati) passa ai documenti senza data "
                                    "propria; la redazione si mostra e non si eredita. Non scrivere qui l'anno della "
                                    "pubblicazione moderna dell'edizione. Indicare sempre chi lo dice. Le date "
                                    "cambiate qui diventano «scritte a mano» e il portale non le tocca più; per tornare "
                                    "a quelle inferite dai connettori (REQ-ARR-30) scegliere l'origine «nessuna».",
                     "fields": ["copertura_da", "copertura_a", "copertura_origine", "redazione_da", "redazione_a",
                                "redazione_cert", "redazione_origine", "datazione_nota"]}),
                 ("Versione in uso", {
                     "description": "Vale l'ultima versione importata. Per usarne una precedente servono il motivo "
                                    "e il pannello «Versioni in uso» dell'amministrazione: qui si legge soltanto.",
                     "fields": ["versione_in_uso", "versione_motivo", "versione_scelta_da", "versione_scelta_il"]})]
    readonly_fields = ["versione_in_uso", "versione_motivo", "versione_scelta_da", "versione_scelta_il"]

    def save_model(self, request, obj, form, change):
        """Date cambiate a mano: origine «scritta a mano», salvo che l'origine sia stata scelta esplicitamente."""
        for campo in ("copertura", "redazione"):
            if ({f"{campo}_da", f"{campo}_a", f"{campo}_cert"} & set(form.changed_data)) and f"{campo}_origine" not in form.changed_data:
                setattr(obj, f"{campo}_origine", Source.OrigineData.MANUALE)
        super().save_model(request, obj, form, change)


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
        from apps.notifications.attivita import avviata_da
        from .tasks import importa_edizione_dal_portale
        for ed in queryset:
            avviata_da(importa_edizione_dal_portale.delay(ed.pk).id, request.user)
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
    readonly_fields = ["sha256", "file_path", "retrieved_at", "meta", "diagnosis", "indicators", "evaluation",
                       "schema", "confronto"]
    fields = ["source", "label", "doi", "outcome", "outcome_reason", "sha256", "file_path", "retrieved_at",
              "meta", "diagnosis", "indicators", "evaluation", "schema", "confronto"]

    def save_model(self, request, obj, form, change):
        """L'esito può cambiare la versione in uso: le decisioni già prese la seguono."""
        from .conservazione import segue_la_versione_in_uso
        with segue_la_versione_in_uso([obj.source_id]):
            super().save_model(request, obj, form, change)


@admin.register(LavoroNonRitrovato)
class LavoroNonRitrovatoAdmin(admin.ModelAdmin):
    """Decisioni che una rilettura o una versione nuova non hanno ritrovato nel testo: si leggono, per rifarle a mano,
    e si eliminano una volta sistemate."""
    list_display = ["creato_il", "tipo", "descrizione", "motivo", "versione"]
    list_filter = ["tipo", "versione"]
    search_fields = ["descrizione", "passo"]
    readonly_fields = [f.name for f in LavoroNonRitrovato._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["title", "doc_type", "version"]
    search_fields = ["title", "xml_id"]
