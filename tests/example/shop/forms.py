from django import forms

from basecoat_admin.forms import BaseDialogForm


class SendForm(BaseDialogForm):
    tracking_code = forms.CharField(max_length=40, help_text="From the parcel service.")
    notify = forms.BooleanField(label="Tell the customer", required=False, initial=True)


class ImportForm(BaseDialogForm):
    file = forms.FileField(label="CSV file")
