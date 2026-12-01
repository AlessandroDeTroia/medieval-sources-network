from django import forms
from django.contrib import admin

from .models import Corpus, Document, Source, SourceVersion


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
