"""Sample data of the shop. The same every time, so that screenshots can be compared."""

import datetime
from decimal import Decimal

from django.utils.timezone import make_aware

from .models import (
    Attachment,
    Category,
    Customer,
    Order,
    OrderLine,
    Payment,
    Product,
    Subscription,
)

CUSTOMERS = [
    ("Amara Okafor", "Nigeria"),
    ("Bao Nguyen", "Vietnam"),
    ("Chiara Ricci", "Italy"),
    ("Daiki Mori", "Japan"),
    ("Elif Kaya", "Türkiye"),
    ("Freya Lund", "Norway"),
    ("Gael Moreau", "France"),
    ("Hana Sato", "Japan"),
]
PRODUCTS = [
    ("Desk lamp", "Home", "39.00", 24),
    ("Wool blanket", "Home", "64.50", 8),
    ("Teapot", "Kitchen", "28.00", 0),
    ("Chef's knife", "Kitchen", "82.00", 15),
    ("Notebook", "Office", "6.90", 320),
    ("Fountain pen", "Office", "45.00", 12),
    ("Typing course", "Office", "19.00", 0),
]


def fill_inlines() -> None:
    if Subscription.objects.exists():
        return
    for number, customer in enumerate(Customer.objects.all()):
        for name in ("New books", "Offers", "Events in the shop")[: 1 + number % 3]:
            Subscription.objects.create(email=customer.email, newsletter=name, since=customer.joined)
    for product in Product.objects.filter(category__name="Kitchen"):
        for title in ("Manual", "Safety notes"):
            link = f"https://example.com/{product.sku.lower()}/{title.split()[0].lower()}.pdf"
            Attachment.objects.create(target=product, title=title, link=link)


def fill() -> None:
    if Order.objects.exists():
        return
    names = list(dict.fromkeys(category for _, category, _, _ in PRODUCTS))
    categories = {
        name: Category.objects.create(name=name, position=number) for number, name in enumerate(names)
    }
    products = [
        Product.objects.create(
            name=name,
            sku=f"{category[:2].upper()}-{100 + number}",
            category=categories[category],
            price=Decimal(price),
            stock=stock,
            tags=["gift", "new"] if number % 3 == 0 else [],
            is_digital=name.endswith("course"),
            weight=None if name.endswith("course") else 200 * (number + 1),
        )
        for number, (name, category, price, stock) in enumerate(PRODUCTS)
    ]
    customers = [
        Customer.objects.create(
            name=name,
            email=f"{name.split()[0].lower()}@example.com",
            country=country,
            vip=number % 3 == 0,
            joined=datetime.date(2024 + number % 3, 1 + number, 3 + number),
        )
        for number, (name, country) in enumerate(CUSTOMERS)
    ]
    statuses = list(Order.Status)
    for number in range(60):
        order = Order.objects.create(
            number=f"2026-{1000 + number}",
            customer=customers[number * 5 % len(customers)],
            status=statuses[number * 3 % 4 if number < 57 else 0],
            express=number % 5 == 0,
            placed=make_aware(datetime.datetime(2026, 3, 1, 9, 30) + datetime.timedelta(hours=31 * number)),
            tracking_code=f"TRK{7000 + number}" if number * 3 % 4 == 2 else "",
        )
        for position in range(1 + number % 3):
            product = products[(number + position * 2) % len(products)]
            line = OrderLine.objects.create(
                order=order,
                product=product,
                quantity=1 + (number + position) % 3,
                price=product.price,
                position=position,
            )
            order.total += line.quantity * line.price
        order.save()
        if order.status in {Order.Status.PAID, Order.Status.SENT}:
            Payment.objects.create(order=order, method="Card", amount=order.total, paid=order.placed)
