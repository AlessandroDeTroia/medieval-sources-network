from django.contrib import admin

from apps.notifications.models import Notifica, PreferenzeNotifiche


@admin.register(Notifica)
class NotificaAdmin(admin.ModelAdmin):
    list_display = ["creata_il", "destinatario", "tipo", "esito", "titolo", "letta_il"]
    list_filter = ["tipo", "esito"]
    search_fields = ["titolo", "testo", "destinatario__username"]
    readonly_fields = [f.name for f in Notifica._meta.fields]


admin.site.register(PreferenzeNotifiche)
