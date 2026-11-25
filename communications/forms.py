from django import forms

from .models import Message, MessageReport


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ["body"]
        widgets = {
            "body": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "maxlength": Message._meta.get_field("body").max_length,
                    "placeholder": "Write a message...",
                }
            ),
        }

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if not body:
            raise forms.ValidationError("Message cannot be empty.")
        return body


class MessageReportForm(forms.ModelForm):
    class Meta:
        model = MessageReport
        fields = ["reason", "details"]
        widgets = {
            "reason": forms.TextInput(attrs={"class": "form-control"}),
            "details": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }
