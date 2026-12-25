from django.views.generic import TemplateView

from basecoat_admin.views import ModelAdminViewMixin

from .models import Order


class OrderReport(ModelAdminViewMixin, TemplateView):
    """An own page of a model, with every component that the first page does not use."""

    title = "Report"
    permission_required = "shop.view_order"
    template_name = "shop/report.html"

    def get_context_data(self, **kwargs):
        period = self.request.GET.get("period", "month")
        orders = Order.objects.count()
        return super().get_context_data(
            periods=[
                {"title": title, "link": f"?period={name}", "active": name == period, "icon": icon}
                for name, title, icon in (("week", "Week", "calendar-days"), ("month", "Month", "calendar"))
            ],
            goal=min(orders, 100),
            description=f"{orders} of 100 orders",
            **kwargs,
        )
