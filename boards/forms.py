from django import forms

from .models import Board, Card, Column, Role, Workspace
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
        return data

    def clean_version(self):
        current = self.instance.version
        if self.instance.column_id and self.instance.column.board.space_id:
            if self.cleaned_data.get("version") != current:
                raise forms.ValidationError("Kart değişti. Güncel kartı açıp düzenlemelerini tekrar uygula.")
        return current

    class Meta:
        model = Card
        fields = ["title", "description", "column", "label", "assignee", "assigned_to", "priority", "start_date", "due_date", "cover", "checklist"]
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
        self.fields["cover"].choices = [("", "Yok"), *Card.COVERS]


class InviteForm(forms.Form):
    username = forms.CharField(label="Kullanıcı adı", max_length=150)
    role = forms.ChoiceField(label="Rol", choices=Role.choices, initial=Role.EDITOR)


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
