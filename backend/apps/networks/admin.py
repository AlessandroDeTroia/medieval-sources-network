from django.contrib import admin

from .models import NetworkCheck, NetworkRun, NetworkSpec


@admin.register(NetworkSpec)
class NetworkSpecAdmin(admin.ModelAdmin):
    list_display = ["name", "method", "unit", "include_inferred", "profile"]


@admin.register(NetworkRun)
class NetworkRunAdmin(admin.ModelAdmin):
    list_display = ["spec", "created_at", "sha256"]
    readonly_fields = ["params", "stats", "measures", "sha256"]


@admin.register(NetworkCheck)
class NetworkCheckAdmin(admin.ModelAdmin):
    list_display = ["run", "kind", "created_at"]
    list_filter = ["kind"]
    readonly_fields = ["run", "kind", "params", "result", "created_at"]
