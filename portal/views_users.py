from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required

from .filters import paginate_queryset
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

    all_users_qs = User.objects.order_by("role", "username")
    users = all_users_qs

    q = (request.GET.get("q") or "").strip()
    selected_role = (request.GET.get("role") or "").strip()
    selected_active = (request.GET.get("active") or "").strip()

    if q:
        users = users.filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(email__icontains=q)
        )
    if selected_role in User.Role.values:
        users = users.filter(role=selected_role)
    else:
        selected_role = ""
    if selected_active == "active":
        users = users.filter(is_active=True)
    elif selected_active == "inactive":
        users = users.filter(is_active=False)
    else:
        selected_active = ""

    users_page, page_query = paginate_queryset(request, users, param_name="page", per_page=50)
    context = {
        "form": form,
        "users": users,
        "users_page": users_page,
        "page_query": page_query,
        "total_users": all_users_qs.count(),
        "active_admins": User.objects.filter(role=User.Role.ADMIN, is_active=True).count(),
        "active_employees": User.objects.filter(role=User.Role.EMPLOYEE, is_active=True).count(),
        "role_choices": User.Role.choices,
        "q": q,
        "selected_role": selected_role,
        "selected_active": selected_active,
        "has_filters": any([q, selected_role, selected_active]),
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
