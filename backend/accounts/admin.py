from django.contrib import admin
from unfold.admin import ModelAdmin

from accounts.models import Address, User
from common.admin_mixins import CSVAdminMixin


@admin.register(User)
class UserAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("email", "full_name", "phone", "is_staff", "is_active", "is_superuser")
    list_filter = ("is_staff", "is_active", "is_superuser")
    search_fields = ("email", "full_name", "phone")
    readonly_fields = ("last_login",)


@admin.register(Address)
class AddressAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("user", "label", "recipient_name", "phone", "line1")
    search_fields = ("user__email", "recipient_name", "phone", "line1")
