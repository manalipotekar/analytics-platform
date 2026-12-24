from django.urls import path
from rest_framework.routers import DefaultRouter

from . import auth, views

router = DefaultRouter()
router.register("users", views.UserViewSet)
router.register("regions", views.RegionViewSet)
router.register("products", views.ProductViewSet)
router.register("orders", views.OrderViewSet, basename="order")

router.register("reports", views.ReportViewSet, basename="report")

urlpatterns = [
    path("auth/login/", auth.LoginView.as_view()),
    path("auth/refresh/", auth.RefreshView.as_view()),
    path("auth/logout/", auth.LogoutView.as_view()),
    path("auth/me/", views.MeView.as_view()),
    path("kpis/", views.KpiView.as_view()),
    *router.urls,
]
