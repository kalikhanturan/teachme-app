from django import forms

from .services import MIN_TEXT


class SourceForm(forms.Form):
    title = forms.CharField(label="Тақырып", max_length=160)
    text = forms.CharField(label="Конспект", widget=forms.Textarea(attrs={"rows": 9}), min_length=MIN_TEXT,
                           error_messages={"min_length": f"Конспект кемінде {MIN_TEXT} таңба болуы керек."})
