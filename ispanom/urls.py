from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path

from .views import SignUpView

urlpatterns = [
    path("", include("boards.urls")),
    path("kayit/", SignUpView.as_view(), name="signup"),
    path("giris/", LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("cikis/", LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
]
