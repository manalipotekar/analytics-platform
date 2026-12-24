from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.db.models import Q


class Region(models.Model):
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        db_table = "regions"

    def __str__(self):
        return self.name


class Role(models.TextChoices):
    ADMIN = "admin"
    MANAGER = "manager"
    ANALYST = "analyst"


class AppUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra):
        extra.setdefault("role", Role.ADMIN)
        return super().create_superuser(username, email, password, **extra)


class User(AbstractUser):
    role = models.CharField(max_length=10, choices=Role, default=Role.ANALYST)
    region = models.ForeignKey(Region, models.PROTECT, null=True, blank=True)

    objects = AppUserManager()

    class Meta:
        db_table = "users"
        constraints = [
            models.CheckConstraint(condition=Q(role__in=Role.values), name="users_role_valid"),
            models.CheckConstraint(
                condition=~Q(role="analyst") | Q(region__isnull=False),
                name="users_analyst_has_region",
            ),
        ]
