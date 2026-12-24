from django.contrib import admin

from .models import Customer, Order, OrderItem, Product


class ItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    raw_id_fields = ["product"]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["external_id", "order_date", "region", "status"]
    list_filter = ["status", "region"]
    list_select_related = ["region"]
    search_fields = ["external_id"]
    raw_id_fields = ["customer"]
    inlines = [ItemInline]
    show_full_result_count = False


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["sku", "name", "category", "unit_price"]
    search_fields = ["sku", "name"]


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    search_fields = ["email"]
