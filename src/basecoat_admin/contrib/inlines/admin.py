"""Inlines for models without a foreign key to the edited object."""

from functools import partial
from typing import Any

from django.contrib.admin.checks import InlineModelAdminChecks
from django.contrib.admin.utils import NestedObjects, flatten_fieldsets
from django.core.exceptions import ValidationError
from django.db import router
from django.db.models import Model, QuerySet
from django.forms import ALL_FIELDS, ModelForm
from django.forms.models import BaseModelFormSet, modelform_defines_fields, modelformset_factory
from django.http import HttpRequest
from django.utils.text import get_text_list
from django.utils.translation import gettext

from ...admin import StackedInline, TabularInline


class NonrelatedInlineChecks(InlineModelAdminChecks):
    """The usual checks without those about the foreign key."""

    def _check_relation(self, obj: Any, parent_model: Any) -> list:
        return []

    def _check_exclude_of_parent_model(self, obj: Any, parent_model: Any) -> list:
        return []


class NonrelatedFormSet(BaseModelFormSet):
    """Django creates it like an inline formset, with `instance` for the edited object."""

    inline: "NonrelatedInlineMixin"

    def __init__(
        self, *args: Any, instance: Model | None = None, save_as_new: bool = False, **kwargs: Any
    ) -> None:
        self.instance = instance
        self.save_as_new = save_as_new
        super().__init__(*args, **kwargs)

    @classmethod
    def get_default_prefix(cls) -> str:
        meta = cls.model._meta
        return f"{meta.app_label}-{meta.model_name}"

    def initial_form_count(self) -> int:
        return 0 if self.save_as_new else super().initial_form_count()

    def _construct_form(self, i: int, **kwargs: Any) -> Any:
        form = super()._construct_form(i, **kwargs)
        if self.save_as_new:  # Copies need new keys. The data is our own: the admin passes a copy.
            form.data[form.add_prefix(self._pk_field.name)] = None
        return form

    def clean(self) -> None:
        super().clean()
        for form in self.initial_forms:
            if self.can_delete and self._should_delete_form(form):
                self._check_deletion(form.instance)

    def _check_deletion(self, obj: Model) -> None:
        """The same as in Django's inlines: a message instead of an exception for protected objects."""
        if obj._state.adding:  # Someone else has deleted it.
            return
        collector = NestedObjects(using=router.db_for_write(type(obj)))
        collector.collect([obj])
        if not collector.protected:
            return
        protected = [
            gettext("%(class_name)s %(instance)s") % {"class_name": p._meta.verbose_name, "instance": p}
            for p in collector.protected
        ]
        raise ValidationError(
            gettext(
                "Deleting %(class_name)s %(instance)s would require deleting the following protected "
                "related objects: %(related_objects)s"
            ),
            code="deleting_protected",
            params={
                "class_name": obj._meta.verbose_name,
                "instance": obj,
                "related_objects": get_text_list(protected, gettext("and")),
            },
        )

    def save_new(self, form: Any, commit: bool = True) -> Model:
        obj = form.save(commit=False)
        self.inline.save_new_instance(self.instance, obj)
        if commit:
            obj.save()
            form.save_m2m()
        return obj


class NonrelatedInlineMixin:
    checks_class = NonrelatedInlineChecks
    formset = NonrelatedFormSet

    def get_form_queryset(self, obj: Model) -> QuerySet:
        """The objects to show for `obj`."""
        raise NotImplementedError(f"{type(self).__name__} must implement get_form_queryset().")

    def save_new_instance(self, parent: Model, instance: Model) -> None:
        """Connect a new object with the edited one. It is saved afterwards."""
        raise NotImplementedError(f"{type(self).__name__} must implement save_new_instance().")

    def get_formset(self, request: HttpRequest, obj: Model | None = None, **kwargs: Any) -> Any:
        form = self._guarded_form(request, obj)
        # `fields=None` comes from `get_fields`, which asks for all of them.
        if "fields" in kwargs:
            fields = kwargs.pop("fields")
        else:
            fields = flatten_fieldsets(self.get_fieldsets(request, obj))
        if fields is None and not modelform_defines_fields(form):
            fields = ALL_FIELDS
        exclude = [*(self.get_exclude(request, obj) or ()), *self.get_readonly_fields(request, obj)]
        formset = modelformset_factory(
            self.model,
            **{
                "form": form,
                "formset": self.formset,
                "fields": fields,
                "exclude": exclude or None,
                "formfield_callback": partial(self.formfield_for_dbfield, request=request),
                "extra": self.get_extra(request, obj),
                "min_num": self.get_min_num(request, obj),
                "max_num": self.get_max_num(request, obj),
                "can_delete": self.can_delete and self.has_delete_permission(request, obj),
                **kwargs,
            },
        )
        return self.extend_formset(self._bound_formset(formset, request, obj), request, obj)

    def _guarded_form(self, request: HttpRequest, obj: Model | None) -> type[ModelForm]:
        """The form with Django's protection against edits that the user may not make."""
        may_add = self.has_add_permission(request, obj)
        may_change = self.has_change_permission(request, obj)

        class GuardedForm(self.form):
            def has_changed(self) -> bool:
                if not (may_add if self.instance._state.adding else may_change):
                    return False
                return super().has_changed()

        return GuardedForm

    def _bound_formset(self, formset: Any, request: HttpRequest, obj: Model | None) -> Any:
        """The formset with the objects of its parent. Django passes every object of the model instead."""
        inline = self
        may_view = self.has_view_or_change_permission(request, obj)
        ordering = self.get_ordering(request)

        class BoundFormSet(formset):
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                self.inline = inline
                parent = kwargs.get("instance")
                if may_view and parent is not None and not parent._state.adding:
                    queryset = inline.get_form_queryset(parent)
                    if ordering and not queryset.query.is_sliced:
                        queryset = queryset.order_by(*ordering)
                    kwargs["queryset"] = queryset
                else:
                    kwargs["queryset"] = inline.model._default_manager.none()
                super().__init__(*args, **kwargs)

        BoundFormSet.__name__ = formset.__name__
        return BoundFormSet


class NonrelatedTabularInline(NonrelatedInlineMixin, TabularInline):
    pass


class NonrelatedStackedInline(NonrelatedInlineMixin, StackedInline):
    pass
