from django.contrib import admin
from django.utils import timezone

from . import effetti
from .models import Anomaly, MappingRule, Threshold, ThresholdChange, ThresholdProfile, ValidationRun


@admin.register(Anomaly)
class AnomalyAdmin(admin.ModelAdmin):
    list_display = ["code", "version", "severity", "rule", "decision", "decision_status", "active"]
    list_filter = ["active", "severity", "decision_status", "level", "rule", "version__source"]
    search_fields = ["message", "target"]
    readonly_fields = ["version", "code", "key", "level", "rule", "severity", "target", "message", "evidence",
                       "decided_by", "decided_at", "active", "first_run", "last_run", "resolved_at"]
    actions = ["conferma_decisione"]

    @admin.action(description="Conferma la decisione predefinita (revisione in blocco)")
    def conferma_decisione(self, request, queryset):
        n = effetti.conferma(queryset, "Decisione predefinita confermata in blocco", request.user)
        self.message_user(request, f"{n} decisioni confermate")

    def save_model(self, request, obj, form, change):
        if change and "decision" in form.changed_data:
            if obj.decision in effetti.scelte(obj):              # con il suo effetto sui dati, come dalla revisione
                effetti.decidi(obj, obj.decision, obj.reason, request.user)
                return
            obj.decision_status = Anomaly.DecisionStatus.REVIEWED
            obj.decided_by = request.user
            obj.decided_at = timezone.now()
        super().save_model(request, obj, form, change)


class ThresholdInline(admin.TabularInline):
    model = Threshold
    extra = 0


@admin.register(ThresholdProfile)
class ThresholdProfileAdmin(admin.ModelAdmin):
    list_display = ["name", "version", "is_default"]
    inlines = [ThresholdInline]


@admin.register(Threshold)
class ThresholdAdmin(admin.ModelAdmin):
    list_display = ["indicator", "profile", "corpus", "attention", "critical", "informative", "publication_only"]
    list_filter = ["profile", "corpus"]

    def save_model(self, request, obj, form, change):
        # storico delle soglie: valore precedente, autore e motivo
        if change:
            previous = Threshold.objects.get(pk=obj.pk)
            super().save_model(request, obj, form, change)
            ThresholdChange.objects.create(
                threshold=obj, changed_by=request.user, reason=obj.reason or "senza motivazione",
                previous={"attention": previous.attention, "critical": previous.critical,
                          "informative": previous.informative, "publication_only": previous.publication_only})
            obj.profile.version += 1
            obj.profile.save(update_fields=["version"])
        else:
            super().save_model(request, obj, form, change)


admin.site.register(ThresholdChange)
admin.site.register(MappingRule)


@admin.register(ValidationRun)
class ValidationRunAdmin(admin.ModelAdmin):
    list_display = ["started_at", "scope", "version", "trigger", "requested_by", "finished_at"]
    list_filter = ["scope", "trigger"]
    readonly_fields = ["scope", "version", "trigger", "requested_by", "policy_sha256", "started_at", "finished_at",
                       "stats", "error"]
