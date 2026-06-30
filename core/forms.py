from django import forms
from .models import DataFile


class UploadForm(forms.ModelForm):
    class Meta:
        model = DataFile
        fields = ['name', 'file']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g. Sales Q1 2025', 'class': 'form-control'}),
            'file': forms.FileInput(attrs={'class': 'form-control', 'accept': '.csv,.xlsx,.xls'}),
        }

    def clean_file(self):
        f = self.cleaned_data.get('file')
        if f:
            ext = f.name.rsplit('.', 1)[-1].lower()
            if ext not in ('csv', 'xlsx', 'xls'):
                raise forms.ValidationError("Only CSV and Excel files are supported.")
        return f
