from rest_framework.permissions import SAFE_METHODS, BasePermission

from accounts.models import Role


class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == Role.ADMIN


class IsAdminRoleOrReadOnly(IsAdminRole):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        return super().has_permission(request, view)


def scope_to_region(queryset, user, field="region"):
    """The one place that decides which rows a user may see."""
    if user.role in (Role.ADMIN, Role.MANAGER):
        return queryset
    if user.role == Role.ANALYST and user.region_id:
        return queryset.filter(**{f"{field}_id": user.region_id})
    return queryset.none()
