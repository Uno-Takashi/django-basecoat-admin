"""A shop, to show the options of the theme's own admin classes."""

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Customer(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    country = models.CharField(max_length=60, blank=True)
    vip = models.BooleanField("VIP", default=False)
    joined = models.DateField()

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=60, unique=True)
    position = models.PositiveIntegerField(default=0, db_index=True)
    colour = models.CharField(max_length=7, blank=True, default="#4f46e5")

    class Meta:
        ordering = ["position"]
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    class Place(models.TextChoices):
        EVERYWHERE = "all", "Everywhere"
        SHOP = "shop", "Only in the shop"
        ONLINE = "online", "Only online"

    name = models.CharField(max_length=100)
    sku = models.CharField("SKU", max_length=20, unique=True)
    category = models.ForeignKey(Category, models.PROTECT, null=True, blank=True)
    price = models.DecimalField(max_digits=9, decimal_places=2, validators=[MinValueValidator(0)])
    stock = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    tags = models.JSONField(default=list, blank=True)
    sold = models.CharField(max_length=10, choices=Place, default=Place.EVERYWHERE)
    is_digital = models.BooleanField(default=False)
    download = models.URLField(blank=True, help_text="Where the customer gets the file.")
    weight = models.PositiveIntegerField(null=True, blank=True, help_text="In grams.")

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Order(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        PAID = "paid", "Paid"
        SENT = "sent", "Sent"
        CANCELLED = "cancelled", "Cancelled"

    number = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey(Customer, models.PROTECT, related_name="orders")
    status = models.CharField(max_length=20, choices=Status, default=Status.NEW)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    express = models.BooleanField(default=False)
    placed = models.DateTimeField()
    due = models.DateField(null=True, blank=True)
    tracking_code = models.CharField(max_length=40, blank=True)
    cancel_reason = models.TextField(blank=True)
    note = models.TextField(blank=True)
    handled_by = models.ForeignKey(get_user_model(), models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["-placed"]
        permissions = [("refund_order", "Can refund orders")]
        constraints = [models.CheckConstraint(condition=Q(total__gte=0), name="total_not_negative")]

    def __str__(self) -> str:
        return self.number


class OrderLine(models.Model):
    order = models.ForeignKey(Order, models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=9, decimal_places=2)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]

    def __str__(self) -> str:
        return f"{self.quantity} × {self.product}"


class Payment(models.Model):
    order = models.ForeignKey(Order, models.CASCADE, related_name="payments")
    method = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid = models.DateTimeField()

    class Meta:
        ordering = ["-paid"]

    def __str__(self) -> str:
        return f"{self.method}, {self.amount}"


class Attachment(models.Model):
    """Belongs to an object of any model."""

    title = models.CharField(max_length=80)
    link = models.URLField()
    content_type = models.ForeignKey(ContentType, models.CASCADE)
    object_id = models.PositiveIntegerField()
    target = GenericForeignKey()

    def __str__(self) -> str:
        return self.title


class Subscription(models.Model):
    """Knows a customer only by the email address."""

    class Frequency(models.TextChoices):
        WEEKLY = "weekly", "Weekly"
        MONTHLY = "monthly", "Monthly"

    email = models.EmailField()
    newsletter = models.CharField(max_length=60)
    frequency = models.CharField(max_length=10, choices=Frequency, default=Frequency.MONTHLY)
    since = models.DateField()

    class Meta:
        ordering = ["newsletter"]

    def __str__(self) -> str:
        return self.newsletter


class Delivery(models.Model):
    """Protects a subscription from being deleted."""

    subscription = models.ForeignKey(Subscription, models.PROTECT)
    issue = models.PositiveIntegerField()

    class Meta:
        verbose_name_plural = "deliveries"

    def __str__(self) -> str:
        return f"Issue {self.issue}"
