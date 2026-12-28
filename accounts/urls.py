from django.urls import path

from .views import PortalLoginView, PortalLogoutView, role_redirect_view

app_name = "accounts"

urlpatterns = [
    path("", role_redirect_view, name="home"),
    path("login/", PortalLoginView.as_view(), name="login"),
    path("logout/", PortalLogoutView.as_view(), name="logout"),
]
