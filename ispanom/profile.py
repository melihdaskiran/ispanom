from io import BytesIO

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UsernameField
from django.contrib.auth.views import PasswordChangeView
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods
from PIL import Image, ImageOps, UnidentifiedImageError

from boards.models import AccountPhoto
from boards.workspace import can_view_account_photo

User = get_user_model()
PHOTO_BYTES = 5 * 1024 * 1024
PHOTO_DIMENSIONS = (192, 192)


class DetailsForm(forms.ModelForm):
    username = UsernameField(
        label="Kullanıcı adı", max_length=150,
        validators=User._meta.get_field("username").validators,
        widget=forms.TextInput(attrs={"autocomplete": "username"}),
    )

    class Meta:
        model = User
        fields = ["username", "email"]
        labels = {"email": "E-posta"}
        widgets = {"email": forms.EmailInput(attrs={"autocomplete": "email"})}

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username__iexact=username).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Bu kullanıcı adı zaten kullanılıyor.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"]
        if email and User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Bu e-posta başka bir hesaba kayıtlı.")
        return email


class PhotoForm(forms.Form):
    photo = forms.FileField(
        label="Yeni fotoğraf",
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )

    def clean_photo(self):
        upload = self.cleaned_data["photo"]
        if upload.size > PHOTO_BYTES:
            raise ValidationError("Fotoğraf en fazla 5 MB olabilir.")
        try:
            with Image.open(upload, formats=("JPEG", "PNG", "WEBP")) as image:
                if max(image.size) > 4096 or image.width * image.height > 12_000_000:
                    raise ValidationError("Fotoğraf en fazla 4.096 piksel ve 12 megapiksel olabilir.")
                if getattr(image, "is_animated", False):
                    raise ValidationError("Hareketsiz bir profil fotoğrafı seç.")
                cropped = ImageOps.fit(
                    ImageOps.exif_transpose(image).convert("RGBA"), PHOTO_DIMENSIONS
                )
                cropped.info.clear()
                result = BytesIO()
                cropped.save(result, format="PNG")
                return result.getvalue()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
            raise ValidationError("Geçerli bir JPEG, PNG veya WebP fotoğrafı seç.")


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def account_profile(request):
    details = DetailsForm(instance=request.user)
    photo = PhotoForm()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "details":
            with transaction.atomic():
                account = User.objects.select_for_update().get(pk=request.user.pk)
                details = DetailsForm(request.POST, instance=account)
                if details.is_valid():
                    details.save(commit=False).save(update_fields=["username", "email"])
                    messages.success(request, "Hesap bilgilerin güncellendi.")
                    return redirect("profile")
        elif action == "photo":
            photo = PhotoForm(request.POST, request.FILES)
            if photo.is_valid():
                AccountPhoto.objects.update_or_create(
                    user=request.user, defaults={"content": photo.cleaned_data["photo"]}
                )
                messages.success(request, "Profil fotoğrafın güncellendi.")
                return redirect("profile")
        elif action == "remove-photo":
            AccountPhoto.objects.filter(user=request.user).delete()
            messages.success(request, "Profil fotoğrafın kaldırıldı.")
            return redirect("profile")
        else:
            return HttpResponseBadRequest()
    return render(request, "registration/profile.html", {"details": details, "photo": photo})


@never_cache
@login_required
@require_GET
def account_photo(request, user_id):
    photo = get_object_or_404(AccountPhoto.objects.select_related("user"), user_id=user_id)
    if not can_view_account_photo(request.user, photo.user):
        raise Http404
    response = HttpResponse(photo.content, content_type="image/png")
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    response["X-Content-Type-Options"] = "nosniff"
    return response


class AccountPasswordChange(PasswordChangeView):
    template_name = "registration/change_password.html"
    success_url = reverse_lazy("profile")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Parolan güncellendi.")
        return response
