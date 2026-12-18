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
        fields = ["title", "description", "column"]
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, board, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["column"].queryset = board.columns.all()
        self.fields["column"].empty_label = None
