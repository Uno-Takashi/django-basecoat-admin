"""The options of the theme's own admin classes."""

from django.contrib import admin, messages
from django.db.models import Sum
from django.http import HttpResponse

from basecoat_admin.admin import GenericTabularInline, ModelAdmin, TabularInline
from basecoat_admin.contrib.filters.admin import (
    AllValuesCheckboxFilter,
    AutocompleteSelectFilter,
    BooleanRadioFilter,
    FieldTextFilter,
    MultipleChoicesDropdownFilter,
    RangeDateFilter,
    RangeDateTimeFilter,
    RangeNumericFilter,
    RelatedDropdownFilter,
    SliderNumericFilter,
)
from basecoat_admin.contrib.inlines.admin import NonrelatedStackedInline
from basecoat_admin.decorators import action, display
from basecoat_admin.enums import ActionVariant
from basecoat_admin.paginator import InfinitePaginator
from basecoat_admin.sections import TableSection, TemplateSection

from .forms import CategoryForm, ImportForm, ProductForm, SendForm
from .models import Attachment, Category, Customer, Order, OrderLine, Payment, Product, Subscription
from .views import OrderReport


class OrderLineInline(TabularInline):
    model = OrderLine
    extra = 0
    autocomplete_fields = ["product"]
    fields = ["product", "quantity", "price"]
    hide_ordering_field = True
    ordering_field = "position"
    show_title = False


class PaymentInline(admin.TabularInline):
    """One of Django's own. Both kinds may stand together."""

    model = Payment
    extra = 0


class OrderInline(TabularInline):
    model = Order
    fields = ["status", "total", "due"]
    max_num = 0
    can_delete = False
    per_page = 5
    show_change_link = True
    show_count = True
    tab = True


class SubscriptionInline(NonrelatedStackedInline):
    """Subscriptions have no foreign key. They belong to a customer by the email address."""

    model = Subscription
    collapsible = True
    extra = 0
    fields = [("newsletter", "frequency"), "since"]
    show_count = True

    def get_form_queryset(self, customer):
        return Subscription.objects.filter(email=customer.email)

    def save_new_instance(self, customer, subscription):
        subscription.email = customer.email


class AttachmentInline(GenericTabularInline):
    model = Attachment
    extra = 0
    show_title = False


@admin.register(Customer)
class CustomerAdmin(ModelAdmin):
    compressed_fields = True
    inlines = [SubscriptionInline, OrderInline]
    list_before_template = "shop/customers_before.html"
    list_display = ["display_name", "country", "latest_orders", "vip", "joined"]
    list_filter = [
        ("name", FieldTextFilter),
        ("country", AllValuesCheckboxFilter),
        ("joined", RangeDateFilter),
        "vip",  # Django's own filters may stand between them.
    ]
    list_filter_sheet = False
    search_fields = ["name", "email"]

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("orders")

    @display(description="Customer", header=True, ordering="name")
    def display_name(self, customer):
        initials = "".join(word[0] for word in customer.name.split()[:2])
        return customer.name, customer.email, initials

    @display(description="Orders", dropdown=True)
    def latest_orders(self, customer):
        orders = customer.orders.all()[:5]
        links = [{"title": order.number, "link": f"/admin/shop/order/{order.pk}/change/"} for order in orders]
        return {"title": f"{len(customer.orders.all())} orders", "items": links}


@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    form = CategoryForm
    hide_ordering_field = True
    list_display = ["name"]
    ordering_field = "position"
    search_fields = ["name"]


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    conditional_fields = {"download": "is_digital", "weight": "!is_digital"}
    form = ProductForm
    inlines = [AttachmentInline]
    list_display = ["name", "sku", "category", "price", "stock"]
    list_filter = [
        ("category", RelatedDropdownFilter),
        ("price", SliderNumericFilter),
        ("stock", RangeNumericFilter),
        ("is_digital", BooleanRadioFilter),
    ]
    search_fields = ["name", "sku"]


@admin.register(Payment)
class PaymentAdmin(ModelAdmin):
    """A table that would be slow to count."""

    list_display = ["order", "method", "amount", "paid"]
    list_per_page = 10
    list_select_related = ["order"]
    paginator = InfinitePaginator
    show_add_link = False


class LinesSection(TableSection):
    verbose_name = "Items"
    related_name = "lines"
    fields = ["product", "quantity", "price", "sum"]
    height = 200

    @admin.display(description="Sum")
    def sum(self, line):
        return line.quantity * line.price


class DeliverySection(TemplateSection):
    template_name = "shop/delivery.html"


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    actions_list = [
        "import_orders",
        {"title": "Export", "icon": "download", "items": ["export_csv", "export_open"]},
    ]
    actions_row = ["mark_paid", "send", "cancel"]
    actions_detail = ["mark_paid", "send", {"title": "More", "items": ["receipt", "refund", "cancel"]}]
    actions_submit_line = ["save_and_pay"]
    autocomplete_fields = ["customer"]
    change_form_outer_before_template = "shop/order_note.html"
    conditional_fields = {
        "cancel_reason": "status == 'cancelled'",
        "tracking_code": "status == 'sent' || express",
    }
    custom_urls = [("report/", "shop_order_report", OrderReport.as_view())]
    date_hierarchy = "placed"
    fieldsets = [
        (None, {"fields": [("number", "customer"), ("status", "total"), "cancel_reason", "placed"]}),
        ("Delivery", {"classes": ["tab"], "fields": ["express", "due", "tracking_code"]}),
        ("Notes", {"classes": ["tab"], "fields": ["note", "handled_by"]}),
    ]
    inlines = [OrderLineInline, PaymentInline]
    list_display = ["number", "customer", "display_status", "total", "placed"]
    list_filter = [
        ("status", MultipleChoicesDropdownFilter),
        ("customer", AutocompleteSelectFilter),
        ("placed", RangeDateTimeFilter),
        "express",
    ]
    list_sections = [LinesSection, DeliverySection]
    list_sections_classes = "lg:grid-cols-2"
    list_select_related = ["customer"]
    search_fields = ["number", "customer__name"]
    warn_unsaved_form = True

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("lines__product")

    @display(
        description="Status",
        ordering="status",
        label={
            Order.Status.NEW: "info",
            Order.Status.PAID: "success",
            Order.Status.CANCELLED: "danger",
        },
    )
    def display_status(self, order):
        return order.status, order.get_status_display()

    # Above the list

    @action(
        description="Import",
        icon="upload",
        permissions=["add"],
        dialog={
            "title": "Import orders",
            "description": "One order per line, with a header.",
            "form_class": ImportForm,
            "form_submit_text": "Import",
        },
    )
    def import_orders(self, request, form):
        lines = form.cleaned_data["file"].read().decode().splitlines()
        self.message_user(request, f"{max(len(lines) - 1, 0)} orders read. The example does not keep them.")

    def _csv(self, orders):
        rows = ["number,customer,total", *(f"{o.number},{o.customer},{o.total}" for o in orders)]
        return HttpResponse(
            "\n".join(rows),
            content_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="orders.csv"'},
        )

    @action(description="All orders", icon="table-2")
    def export_csv(self, request):
        return self._csv(self.get_queryset(request).select_related("customer"))

    @action(description="Orders to send", icon="package", url_path="export-to-send")
    def export_open(self, request):
        return self._csv(
            self.get_queryset(request).filter(status=Order.Status.PAID).select_related("customer")
        )

    # On one order

    def has_payable_permission(self, request, obj=None):
        """An own permission. In rows it is asked without an object."""
        allowed = self.has_change_permission(request, obj)
        return allowed and (obj is None or obj.status == Order.Status.NEW)

    @action(
        description="Mark as paid",
        icon="circle-check",
        permissions=["payable"],
        post=True,
        extra_options={"display_in_dropdown": False},
    )
    def mark_paid(self, request, object_id):
        Order.objects.filter(pk=object_id).update(status=Order.Status.PAID)
        self.message_user(request, "The order is paid.", messages.SUCCESS)

    @action(
        description="Send",
        icon="truck",
        permissions=["change"],
        dialog={"title": "Send the order", "form_class": SendForm, "form_submit_text": "Send"},
    )
    def send(self, request, form, object_id):
        Order.objects.filter(pk=object_id).update(
            status=Order.Status.SENT, tracking_code=form.cleaned_data["tracking_code"]
        )
        self.message_user(request, "The order is on its way.", messages.SUCCESS)

    @action(
        description="Cancel",
        icon="ban",
        variant=ActionVariant.DANGER,
        permissions=["change"],
        dialog={"title": "Cancel the order?", "description": "The customer gets a message."},
    )
    def cancel(self, request, form, object_id):
        Order.objects.filter(pk=object_id).update(status=Order.Status.CANCELLED)
        self.message_user(request, "The order is cancelled.", messages.WARNING)

    @action(description="Receipt", icon="receipt", attrs={"target": "_blank"})
    def receipt(self, request, object_id):
        order = Order.objects.annotate(items=Sum("lines__quantity")).get(pk=object_id)
        return HttpResponse(f"{order}: {order.items or 0} items, {order.total}", content_type="text/plain")

    @action(description="Refund", icon="undo-2", permissions=["shop.refund_order"], post=True)
    def refund(self, request, object_id):
        self.message_user(request, "The money is on its way back.", messages.SUCCESS)

    # Next to Save

    @action(description="Save and mark as paid", icon="circle-check", permissions=["payable"])
    def save_and_pay(self, request, obj):
        obj.status = Order.Status.PAID
        obj.save()
        self.message_user(request, f"{obj} is saved and paid.", messages.SUCCESS)
