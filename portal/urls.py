from django.urls import path

from . import (
    views_admin,
    views_calendar,
    views_employee,
    views_exports,
    views_holidays,
    views_users,
)

app_name = "portal"

urlpatterns = [
    # Shared calendar & holiday views (Admin & Employee)
    path("calendar/", views_calendar.calendar_view, name="calendar_view"),
    path("calendar/day-details/", views_calendar.calendar_day_details, name="calendar_day_details"),
    path("holidays/", views_holidays.holidays_list, name="holidays_list"),
    path(
        "holidays/files/<int:file_id>/download/",
        views_holidays.holiday_file_download,
        name="holiday_file_download",
    ),
    # Employee portal
    path("employee/", views_employee.employee_home, name="employee_home"),
    path("employee/attendance/", views_employee.employee_attendance, name="employee_attendance"),
    path("employee/cr/", views_employee.employee_cr, name="employee_cr"),
    path("employee/cr/redeem/", views_employee.employee_cr_redeem, name="employee_cr_redeem"),
    path("employee/leave/", views_employee.employee_leave, name="employee_leave"),
    path(
        "employee/night-allowance/",
        views_employee.employee_night_allowance,
        name="employee_night_allowance",
    ),
    # Admin portal (no regular attendance approval)
    path("admin-portal/", views_admin.admin_home, name="admin_home"),
    path("admin-portal/cr/", views_admin.admin_cr_manage, name="admin_cr_manage"),
    path("admin-portal/cr/<int:pk>/decide/", views_admin.admin_cr_decide, name="admin_cr_decide"),
    path(
        "admin-portal/cr-redemptions/",
        views_admin.admin_cr_redemption_manage,
        name="admin_cr_redemption_manage",
    ),
    path(
        "admin-portal/cr-redemptions/<int:pk>/decide/",
        views_admin.admin_cr_redemption_decide,
        name="admin_cr_redemption_decide",
    ),
    path("admin-portal/leaves/", views_admin.admin_leave_manage, name="admin_leave_manage"),
    path(
        "admin-portal/leaves/<int:pk>/decide/",
        views_admin.admin_leave_decide,
        name="admin_leave_decide",
    ),
    path(
        "admin-portal/night-allowance/",
        views_admin.admin_night_allowance_manage,
        name="admin_night_allowance_manage",
    ),
    path(
        "admin-portal/night-allowance/<int:pk>/decide/",
        views_admin.admin_night_allowance_decide,
        name="admin_night_allowance_decide",
    ),
    path("admin-portal/holidays/", views_admin.admin_holidays_manage, name="admin_holidays_manage"),
    path(
        "admin-portal/holidays/<int:pk>/delete/",
        views_admin.admin_holiday_delete,
        name="admin_holiday_delete",
    ),
    path("admin-portal/exports/", views_exports.admin_exports, name="admin_exports"),
    path(
        "admin-portal/exports/download/<str:section>/<str:fmt>/",
        views_exports.admin_export_download,
        name="admin_export_download",
    ),
    path("admin-portal/users/", views_users.admin_users_manage, name="admin_users_manage"),
    path("admin-portal/users/<int:pk>/edit/", views_users.admin_user_edit, name="admin_user_edit"),
    path(
        "admin-portal/users/<int:pk>/password/",
        views_users.admin_user_password,
        name="admin_user_password",
    ),
    path(
        "admin-portal/users/<int:pk>/toggle-active/",
        views_users.admin_user_toggle_active,
        name="admin_user_toggle_active",
    ),
]
