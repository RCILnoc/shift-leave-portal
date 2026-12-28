from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required

from .forms import AdminPasswordResetForm, AdminUserCreateForm, AdminUserEditForm

User = get_user_model()


@admin_required
def admin_users_manage(request):
    if request.method == "POST":
        form = AdminUserCreateForm(request.POST)
        if form.is_valid():
            new_user = User.objects.create_user(
                username=form.cleaned_data["username"],
                password=form.cleaned_data["password1"],
                first_name=form.cleaned_data["first_name"].strip(),
                last_name=form.cleaned_data["last_name"].strip(),
                email=form.cleaned_data["email"].strip(),
                role=form.cleaned_data["role"],
            )
            messages.success(
                request,
                f"Created {new_user.get_role_display()} account: {new_user.username}",
            )
            return redirect("portal:admin_users_manage")
    else:
        form = AdminUserCreateForm()

    users = User.objects.order_by("role", "username")
    context = {
        "form": form,
        "users": users,
        "total_users": users.count(),
        "active_admins": User.objects.filter(role=User.Role.ADMIN, is_active=True).count(),
        "active_employees": User.objects.filter(role=User.Role.EMPLOYEE, is_active=True).count(),
    }
    return render(request, "portal/admin/users_manage.html", context)


@admin_required
def admin_user_edit(request, pk: int):
    target_user = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        form = AdminUserEditForm(
            request.POST, instance=target_user, acting_user=request.user
        )
        if form.is_valid():
            form.save()
            messages.success(request, f"Updated user account: {target_user.username}")
            return redirect("portal:admin_users_manage")
    else:
        form = AdminUserEditForm(instance=target_user, acting_user=request.user)

    return render(
        request,
        "portal/admin/user_edit.html",
        {
            "target_user": target_user,
            "form": form,
        },
    )


@admin_required
def admin_user_password(request, pk: int):
    target_user = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        form = AdminPasswordResetForm(request.POST, target_user=target_user)
        if form.is_valid():
            target_user.set_password(form.cleaned_data["new_password1"])
            target_user.save(update_fields=["password"])
            if target_user.pk == request.user.pk:
                update_session_auth_hash(request, target_user)
            messages.success(
                request, f"Password updated for user: {target_user.username}"
            )
            return redirect("portal:admin_users_manage")
    else:
        form = AdminPasswordResetForm(target_user=target_user)

    return render(
        request,
        "portal/admin/user_password.html",
        {
            "target_user": target_user,
            "form": form,
        },
    )


@admin_required
@require_POST
def admin_user_toggle_active(request, pk: int):
    target_user = get_object_or_404(User, pk=pk)
    if target_user.pk == request.user.pk:
        messages.error(request, "You cannot deactivate your own account.")
        return redirect("portal:admin_users_manage")

    if target_user.role == User.Role.ADMIN and target_user.is_active:
        other_active_admin = (
            User.objects.filter(role=User.Role.ADMIN, is_active=True)
            .exclude(pk=target_user.pk)
            .exists()
        )
        if not other_active_admin:
            messages.error(request, "At least one active Admin account must remain.")
            return redirect("portal:admin_users_manage")

    target_user.is_active = not target_user.is_active
    target_user.save(update_fields=["is_active"])
    state_label = "activated" if target_user.is_active else "deactivated"
    messages.success(request, f"User {target_user.username} {state_label}.")
    return redirect("portal:admin_users_manage")
