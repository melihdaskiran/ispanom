from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path

from .views import SignInView, SignUpView

urlpatterns = [
    path("", include("boards.urls")),
    path("kayit/", SignUpView.as_view(), name="signup"),
    path("giris/", SignInView.as_view(redirect_authenticated_user=True), name="login"),
    path("cikis/", LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
]
