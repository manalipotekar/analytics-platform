from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from accounts.models import Region, Role, User
from ops.models import ReportJob
from sales.models import Order, OrderItem, OrderStatus, Product


class RegionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Region
        fields = ["id", "name"]


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ["id", "sku", "name", "category", "unit_price"]


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = ["id", "username", "email", "role", "region", "is_active", "password"]

    def validate(self, data):
        def current(name, default=None):
            return data.get(name, getattr(self.instance, name, default))

        if current("role", Role.ANALYST) == Role.ANALYST and not current("region"):
            raise serializers.ValidationError({"region": "An analyst needs a region."})
        if not self.instance and "password" not in data:
            raise serializers.ValidationError({"password": "This field is required."})
        if "password" in data:
            validate_password(data["password"], self.instance)
        me = self.context["request"].user
        if self.instance == me and (current("role") != Role.ADMIN or not current("is_active")):
            raise serializers.ValidationError("You cannot demote or deactivate yourself.")
        return data

    def save(self, **kwargs):
        password = self.validated_data.pop("password", None)
        user = super().save(**kwargs)
        user.is_staff = user.is_superuser = user.role == Role.ADMIN
        if password:
            user.set_password(password)
        user.save()
        return user


class OrderItemSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="product.sku")

    class Meta:
        model = OrderItem
        fields = ["sku", "quantity", "unit_price"]


class OrderSerializer(serializers.ModelSerializer):
    customer = serializers.CharField(source="customer.email")
    region = serializers.CharField(source="region.name")
    total = serializers.DecimalField(max_digits=16, decimal_places=2)

    class Meta:
        model = Order
        fields = ["id", "external_id", "order_date", "status", "customer", "region", "total"]


class OrderDetailSerializer(OrderSerializer):
    items = OrderItemSerializer(many=True)

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + ["items"]


class OrderFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=OrderStatus.choices, required=False)
    region = serializers.IntegerField(required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    search = serializers.CharField(required=False, max_length=64)
    ordering = serializers.ChoiceField(
        choices=["order_date", "-order_date", "external_id", "-external_id"],
        default="-order_date")


class ReportFilterSerializer(serializers.Serializer):
    region = serializers.IntegerField(required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    status = serializers.ChoiceField(choices=OrderStatus.choices, required=False)

    def validate(self, data):
        if "date_from" in data and "date_to" in data and data["date_from"] > data["date_to"]:
            raise serializers.ValidationError("date_from must not be after date_to")
        return data


class ReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReportJob
        fields = ["id", "status", "filters", "created_at"]
        read_only_fields = fields
