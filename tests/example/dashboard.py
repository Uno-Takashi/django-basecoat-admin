"""The first page of the example, from components of the theme."""

import json
from collections import Counter

from django.db.models import Count, Sum
from django.db.models.functions import TruncWeek
from django.urls import reverse
from django.utils.formats import date_format

from basecoat_admin.components import BaseComponent, register_component

from .shop.models import Order, OrderLine

COLORS = {"new": "info", "paid": "success", "sent": "secondary", "cancelled": "danger"}


def dashboard(request, context):
    """`DASHBOARD_CALLBACK`: adds to the context of the index."""
    weeks = list(
        Order.objects.annotate(week=TruncWeek("placed"))
        .values("week")
        .annotate(orders=Count("pk"), revenue=Sum("total"))
        .order_by("week")
    )
    statuses = Counter(Order.objects.values_list("status", flat=True))
    total = sum(statuses.values()) or 1
    labels = [date_format(week["week"], "M j") for week in weeks]
    express = Counter(
        Order.objects.filter(express=True).annotate(week=TruncWeek("placed")).values_list("week", flat=True)
    )
    context |= {
        "revenue": json.dumps(
            {
                "labels": labels,
                "datasets": [
                    {
                        "label": "Revenue",
                        "data": [float(week["revenue"]) for week in weeks],
                        "suffixYAxis": "€",
                    }
                ],
            }
        ),
        "orders": {
            "labels": labels,
            "datasets": [
                {"label": "All orders", "data": [week["orders"] for week in weeks]},
                {"label": "Express", "data": [express[week["week"]] for week in weeks]},
            ],
        },
        "from_zero": {"scales": {"y": {"beginAtZero": True}}},
        "statuses": [
            {"title": label, "value": round(statuses[value] * 100 / total)}
            for value, label in Order.Status.choices
        ],
        "latest": [
            {
                "tooltip": f"{order.number}: {order.get_status_display()}",
                "color": COLORS[order.status],
                "href": reverse("admin:shop_order_change", args=[order.pk]),
            }
            for order in reversed(Order.objects.order_by("-placed")[:40])
        ],
        "best": {
            "headers": ["Product", "Sold"],
            "rows": OrderLine.objects.values_list("product__name")
            .annotate(Sum("quantity"))
            .order_by("-quantity__sum")[:5],
        },
    }
    return context


@register_component
class OrderTotal(BaseComponent):
    """A number that the component finds itself."""

    def get_context_data(self, **kwargs):
        orders = (
            Order.objects.filter(status=kwargs["status"]) if kwargs.get("status") else Order.objects.all()
        )
        sums = orders.aggregate(Sum("total"), Count("pk"))
        return {**kwargs, "children": f"€ {sums['total__sum'] or 0:,.0f}", "count": sums["pk__count"]}
