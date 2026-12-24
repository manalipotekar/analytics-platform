from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.http import FileResponse, Http404
from django.db.models.functions import TruncMonth
from django.db.models import Count, DecimalField, F, OuterRef, Subquery, Sum
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Region, Role, User
from ops.models import ReportJob
from sales.models import Order, OrderItem, Product

from . import serializers as s
from .permissions import IsAdminRole, IsAdminRoleOrReadOnly, scope_to_region


class MeView(APIView):
    def get(self, request):
        return Response(s.UserSerializer(request.user).data)


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.order_by("id")
    serializer_class = s.UserSerializer
    permission_classes = [IsAdminRole]
    # No DELETE: deactivate instead, so upload history keeps its owner.
    http_method_names = ["get", "post", "patch"]


class RegionViewSet(viewsets.ModelViewSet):
    queryset = Region.objects.order_by("name")
    serializer_class = s.RegionSerializer
    permission_classes = [IsAdminRoleOrReadOnly]
    http_method_names = ["get", "post", "patch"]


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Product.objects.order_by("sku")
    serializer_class = s.ProductSerializer


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    def get_serializer_class(self):
        return s.OrderDetailSerializer if self.action == "retrieve" else s.OrderSerializer

    def get_queryset(self):
        total = (OrderItem.objects.filter(order=OuterRef("pk")).values("order")
                 .annotate(t=Sum(F("quantity") * F("unit_price"),
                                 output_field=DecimalField(max_digits=16, decimal_places=2)))
                 .values("t"))
        qs = Order.objects.select_related("customer", "region").annotate(total=Subquery(total))
        qs = scope_to_region(qs, self.request.user)
        if self.action == "retrieve":
            return qs.prefetch_related("items__product")

        params = s.OrderFilterSerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        data = params.validated_data
        lookups = {"status": "status", "region": "region_id", "date_from": "order_date__gte",
                   "date_to": "order_date__lte", "search": "external_id__icontains"}
        qs = qs.filter(**{lookup: data[k] for k, lookup in lookups.items() if k in data})
        return qs.order_by(data["ordering"], "-id")


def revenue_and_orders(items):
    result = items.aggregate(
        revenue=Sum(F("quantity") * F("unit_price"),
                    output_field=DecimalField(max_digits=18, decimal_places=2)),
        orders=Count("order_id", distinct=True))
    return result["revenue"] or Decimal("0"), result["orders"]


class KpiView(APIView):
    """Completed orders only. Growth compares the last two full calendar months."""

    def get(self, request):
        params = s.OrderFilterSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        data = params.validated_data

        items = OrderItem.objects.filter(order__status="completed")
        items = scope_to_region(items, request.user, field="order__region")
        if "region" in data:
            items = items.filter(order__region_id=data["region"])

        selected = items
        if "date_from" in data:
            selected = selected.filter(order__order_date__gte=data["date_from"])
        if "date_to" in data:
            selected = selected.filter(order__order_date__lte=data["date_to"])
        revenue, count = revenue_and_orders(selected)

        this_month = date.today().replace(day=1)
        last_month = (this_month - timedelta(days=1)).replace(day=1)
        month_before = (last_month - timedelta(days=1)).replace(day=1)
        last, _ = revenue_and_orders(items.filter(
            order__order_date__gte=last_month, order__order_date__lt=this_month))
        before, _ = revenue_and_orders(items.filter(
            order__order_date__gte=month_before, order__order_date__lt=last_month))

        cents = Decimal("0.01")
        year_ago = this_month.replace(year=this_month.year - 1)
        monthly = (items.filter(order__order_date__gte=year_ago, order__order_date__lt=this_month)
                   .annotate(month=TruncMonth("order__order_date")).values("month")
                   .annotate(revenue=Sum(F("quantity") * F("unit_price"),
                                         output_field=DecimalField(max_digits=18, decimal_places=2)))
                   .order_by("month"))
        return Response({
            "monthly": [{"month": m["month"].isoformat(), "revenue": float(m["revenue"])}
                        for m in monthly],
            "revenue": str(revenue.quantize(cents)),
            "orders": count,
            "average_order_value": str((revenue / count if count else Decimal("0")).quantize(cents)),
            "growth_percent": round(float((last - before) / before * 100), 1) if before else None,
            "growth_month": last_month.strftime("%B %Y"),
        })


class ReportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = s.ReportSerializer

    def get_queryset(self):
        qs = ReportJob.objects.order_by("-id")
        user = self.request.user
        return qs if user.role == Role.ADMIN else qs.filter(user=user)

    def create(self, request):
        params = s.ReportFilterSerializer(data=request.data)
        params.is_valid(raise_exception=True)
        filters = {k: str(v) if k.startswith("date") else v
                   for k, v in params.validated_data.items()}
        if request.user.role == Role.ANALYST:
            filters["region"] = request.user.region_id
        job = ReportJob.objects.create(user=request.user, filters=filters)
        job.refresh_from_db()  # loads database defaults
        return Response(s.ReportSerializer(job).data, status=202)

    @action(detail=True)
    def download(self, request, pk=None):
        job = self.get_object()
        user = request.user
        # An analyst moved to another region loses access to old reports.
        if user.role == Role.ANALYST and job.filters.get("region") != user.region_id:
            raise Http404
        path = settings.REPORT_DIR / job.file_path
        if job.status != "completed" or not path.is_file():
            raise Http404
        return FileResponse(path.open("rb"), as_attachment=True, filename=f"report-{job.id}.csv")
