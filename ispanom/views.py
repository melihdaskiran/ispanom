from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView

from boards.workspace import claim_guest_boards


class SignInView(LoginView):
    @transaction.atomic
    def form_valid(self, form):
        if self.request.POST.get("import_boards"):
            claim_guest_boards(self.request, form.get_user())
        return super().form_valid(form)


class SignUpView(CreateView):
    form_class = UserCreationForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("login")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("board_index")
        return super().dispatch(request, *args, **kwargs)

    @transaction.atomic
    def form_valid(self, form):
        response = super().form_valid(form)
        claim_guest_boards(self.request, self.object)
        messages.success(self.request, "Hesabın hazır. Şimdi giriş yapabilirsin.")
        return response
