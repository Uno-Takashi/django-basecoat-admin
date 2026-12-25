from django import forms

from basecoat_admin.contrib.forms.widgets import ArrayWidget
from basecoat_admin.forms import BaseDialogForm
from basecoat_admin.widgets import (
    AdminColorInputWidget,
    AdminExpandableTextareaWidget,
    AdminPrefixSuffixInputWidget,
    AdminRadioCardsWidget,
    BooleanSwitchWidget,
)

from .models import Category, Product


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = "__all__"
        widgets = {"colour": AdminColorInputWidget}


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = "__all__"
        widgets = {
            "description": AdminExpandableTextareaWidget,
            "is_digital": BooleanSwitchWidget,
            "price": AdminPrefixSuffixInputWidget({"prefix": "€", "inputmode": "decimal"}),
            "sold": AdminRadioCardsWidget,
            "tags": ArrayWidget(as_json=True),
            "weight": AdminPrefixSuffixInputWidget({"prefix_icon": "weight", "suffix": "g"}),
        }


class SendForm(BaseDialogForm):
    tracking_code = forms.CharField(max_length=40, help_text="From the parcel service.")
    notify = forms.BooleanField(label="Tell the customer", required=False, initial=True)


class ImportForm(BaseDialogForm):
    file = forms.FileField(label="CSV file")
