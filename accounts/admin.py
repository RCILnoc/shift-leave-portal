from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role_badge",
        "active_badge",
        "is_staff",
    )
    list_filter = ("role", "is_active", "is_staff", "is_superuser")
    search_fields = ("username", "first_name", "last_name", "email")
    ordering = ("role", "username")
    list_per_page = 30
    fieldsets = UserAdmin.fieldsets + (
        ("Portal Role", {"fields": ("role",)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Portal Role", {"fields": ("role",)}),
    )

    @admin.display(description="Role", ordering="role")
    def role_badge(self, obj: User) -> str:
        css = "admin" if obj.role == User.Role.ADMIN else "employee"
        return format_html(
            '<span class="adm-badge adm-badge-{}">{}</span>',
            css,
            obj.get_role_display(),
        )

    @admin.display(description="Account", ordering="is_active")
    def active_badge(self, obj: User) -> str:
        css = "active" if obj.is_active else "inactive"
        label = "Active" if obj.is_active else "Inactive"
        return format_html('<span class="adm-badge adm-badge-{}">{}</span>', css, label)
