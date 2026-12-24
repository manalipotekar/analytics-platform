from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Region, User

EXTRA = [("Access", {"fields": ("role", "region")})]


@admin.register(User)
class AppUserAdmin(UserAdmin):
    list_display = ["username", "email", "role", "region", "is_active"]
    list_filter = ["role", "region", "is_active"]
    fieldsets = list(UserAdmin.fieldsets) + EXTRA
    add_fieldsets = list(UserAdmin.add_fieldsets) + EXTRA


admin.site.register(Region)
