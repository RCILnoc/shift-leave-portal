from django.urls import path

from . import views_admin, views_employee, views_exports, views_holidays

app_name = "portal"

urlpatterns = [
    # Shared holiday calendar (Admin & Employee)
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
]
