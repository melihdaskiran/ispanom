from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Prefetch
from django.utils import timezone

from .models import Board, Card, Column, Membership, Role, Workspace
from .recurrence import is_completed, next_due
from .workspace import participants, spaces_for


class BoardForm(forms.ModelForm):
    class Meta:
        model = Board
        fields = ["title", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class NewBoardForm(BoardForm):
    space = forms.ModelChoiceField(
        label="Çalışma alanı", queryset=Workspace.objects.none(), required=False, empty_label="Kişisel pano"
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        if user.is_authenticated:
            self.fields["space"].queryset = spaces_for(user, [Role.ADMIN])
        else:
            del self.fields["space"]


class ColumnForm(forms.ModelForm):
    class Meta:
        model = Column
        fields = ["title"]


class CardForm(forms.ModelForm):
    version = forms.IntegerField(required=False, widget=forms.HiddenInput)

    def clean(self):
        data = super().clean()
        start, end = data.get("start_date"), data.get("due_date")
        if start and end and start > end:
            self.add_error("due_date", "Son tarih başlangıç tarihinden önce olamaz.")
        recurrence = data.get("recurrence")
        column = data.get("column")
        if "due_date" in self.changed_data or "recurrence" in self.changed_data:
            self.instance.recurrence_day = None
        if recurrence and column:
            states = [is_completed(col.title) for col in column.board.columns.all()]
            if not end and not self.has_error("due_date"):
                self.add_error("due_date", "Tekrarlayan kart için bir son tarih seç.")
            elif end and not next_due(end, recurrence, timezone.localdate(), self.instance.recurrence_day):
                self.add_error("due_date", "Bir sonraki tekrar için daha erken bir son tarih seç.")
            if not any(states):
                self.add_error("recurrence", "Tekrar için panoya “Tamamlandı” sütunu ekle.")
            elif all(states):
                self.add_error("recurrence", "Yeni kart için “Tamamlandı” dışında bir sütun ekle.")
            elif (
                self.instance.pk and not self.instance.recurrence
                and is_completed(self.instance.column.title) and is_completed(column.title)
            ):
                self.add_error("recurrence", "Tekrar başlatmak için kartı önce açık bir sütuna taşı.")
        return data

    def clean_version(self):
        current = self.instance.version
        if self.instance.column_id and self.instance.column.board.space_id:
            if self.cleaned_data.get("version") != current:
                raise forms.ValidationError("Kart değişti. Güncel kartı açıp düzenlemelerini tekrar uygula.")
        return current

    class Meta:
        model = Card
        fields = [
            "title", "description", "column", "label", "assignee", "assigned_to", "priority",
            "start_date", "due_date", "recurrence", "cover", "checklist",
        ]
        help_texts = {"recurrence": "“Tamamlandı” sütununa taşınınca bir sonraki kart açılır."}
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "placeholder": "Detay ekle…"}),
            "assignee": forms.TextInput(attrs={"list": "assignees", "placeholder": "Ad soyad"}),
            "start_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "due_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "cover": forms.RadioSelect,
            "checklist": forms.Textarea(attrs={"rows": 3, "placeholder": "Her satıra bir adım yaz."}),
        }

    def __init__(self, *args, board, **kwargs):
        super().__init__(*args, **kwargs)
        if board.space_id:
            del self.fields["assignee"]
            self.fields["assigned_to"].queryset = participants(board).order_by("username")
            self.fields["assigned_to"].empty_label = "Atanmamış"
            self.initial["version"] = self.instance.version
        else:
            del self.fields["assigned_to"]
        self.fields["column"].queryset = board.columns.all()
        self.fields["column"].empty_label = None
        self.fields["label"].choices = [("", "Etiketsiz"), *Card.LABELS]
        self.fields["recurrence"].choices = [("", "Tekrar yok"), *Card.RECURRENCES]
        self.fields["cover"].choices = [("", "Yok"), *Card.COVERS]


class InviteForm(forms.Form):
    username = forms.CharField(label="Kullanıcı adı", max_length=150)
    role = forms.ChoiceField(label="Rol", choices=Role.choices, initial=Role.EDITOR)

    def clean_username(self):
        username = self.cleaned_data["username"]
        if not username:
            return None
        user = get_user_model().objects.filter(username=username, is_active=True).first()
        if not user:
            raise forms.ValidationError("Bu kullanıcı adıyla kayıtlı bir hesap bulunamadı.")
        return user


class StartTeamForm(InviteForm):
    name = forms.CharField(label="Ekip adı", max_length=80, required=False)
    space = forms.ModelChoiceField(queryset=Workspace.objects.none(), required=False,
                                   label="Çalışma alanı", empty_label="Alan seç")
    confirm = forms.BooleanField(error_messages={"required": "Panoyu paylaşmak için onay ver."})

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner
        self.fields["space"].queryset = owner.owned_spaces.order_by("name", "pk").prefetch_related(
            Prefetch("members", queryset=Membership.objects.select_related("user").order_by("user__username"))
        )
        self.fields["username"].required = False
        self.fields["role"].required = False

    def clean(self):
        data = super().clean()
        if "space" in self.data:
            if not data.get("space") or data.get("username") or data.get("name"):
                self.add_error("space", "Panoyu taşımak için kendi çalışma alanlarından birini seç.")
        elif not data.get("name"):
            self.add_error("name", "Ekibine bir ad ver.")
        if data.get("username") == self.owner:
            self.add_error("username", "Alan sahibi olarak zaten ekibin bir üyesisin.")
        return data


class ActivityForm(forms.Form):
    body = forms.CharField(label="Yorum", required=False, max_length=2000, widget=forms.Textarea)
    attachment = forms.FileField(label="Dosya", required=False, max_length=255)

    def clean(self):
        data = super().clean()
        upload = data.get("attachment")
        if upload and upload.size > 5 * 1024 * 1024:
            self.add_error("attachment", "Dosya boyutu 5 MB’ı aşamaz.")
        if not self.errors and not (data.get("body") or upload):
            raise forms.ValidationError("Bir yorum yaz veya dosya seç.")
        return data
