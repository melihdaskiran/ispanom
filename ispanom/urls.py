from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path

from .profile import AccountPasswordChange, account_photo, account_profile
from .views import SignInView, SignUpView

urlpatterns = [
    path("", include("boards.urls")),
    path("kayit/", SignUpView.as_view(), name="signup"),
    path("giris/", SignInView.as_view(redirect_authenticated_user=True), name="login"),
    path("cikis/", LogoutView.as_view(), name="logout"),
    path("profil/", account_profile, name="profile"),
    path("profil/parola/", AccountPasswordChange.as_view(), name="password_change"),
    path("profil/fotograf/<int:user_id>/", account_photo, name="account_photo"),
    path("admin/", admin.site.urls),
]
