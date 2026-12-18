from django import forms

from .models import Board, Card, Column


class BoardForm(forms.ModelForm):
    class Meta:
        model = Board
        fields = ["title", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class ColumnForm(forms.ModelForm):
    class Meta:
        model = Column
        fields = ["title"]


class CardForm(forms.ModelForm):
    class Meta:
        model = Card
        fields = ["title", "description", "column", "label", "assignee", "due_date", "cover", "checklist"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "placeholder": "Detay ekle…"}),
            "assignee": forms.TextInput(attrs={"list": "assignees", "placeholder": "Ad soyad"}),
            "due_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "cover": forms.RadioSelect,
            "checklist": forms.Textarea(attrs={"rows": 3, "placeholder": "Her satıra bir adım yaz."}),
        }

    def __init__(self, *args, board, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["column"].queryset = board.columns.all()
        self.fields["column"].empty_label = None
        self.fields["label"].choices = [("", "Etiketsiz"), *Card.LABELS]
        self.fields["cover"].choices = [("", "Yok"), *Card.COVERS]
