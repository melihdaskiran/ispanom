from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView

from .views import SignUpView

urlpatterns = [
    path("", login_required(TemplateView.as_view(template_name="home.html")), name="home"),
    path("kayit/", SignUpView.as_view(), name="signup"),
    path("giris/", LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("cikis/", LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
]
