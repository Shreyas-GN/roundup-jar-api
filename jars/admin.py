from django.contrib import admin

from jars.models import Jar, Transaction


@admin.register(Jar)
class JarAdmin(admin.ModelAdmin):
    list_display = ["name", "user", "balance", "created_at"]
    list_filter = ["user"]
    search_fields = ["name", "user__username"]
    readonly_fields = ["balance", "created_at"]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ["merchant", "amount", "roundup_amount", "jar", "created_at"]
    list_filter = ["jar"]
    search_fields = ["merchant", "jar__name"]
    readonly_fields = ["rounded_up_to", "roundup_amount", "created_at"]
