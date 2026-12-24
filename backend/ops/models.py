from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Now


class JobStatus(models.TextChoices):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


def status_field():
    return models.CharField(max_length=12, choices=JobStatus, db_default=JobStatus.PENDING)


class Upload(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    filename = models.CharField(max_length=255)
    status = status_field()
    total_rows = models.PositiveIntegerField(db_default=0)
    loaded_rows = models.PositiveIntegerField(db_default=0)
    failed_rows = models.PositiveIntegerField(db_default=0)
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "uploads"
        constraints = [models.CheckConstraint(
            condition=Q(status__in=JobStatus.values), name="uploads_status_valid")]


class UploadError(models.Model):
    upload = models.ForeignKey(Upload, models.CASCADE, related_name="errors")
    row_number = models.PositiveIntegerField()
    reason = models.TextField()

    class Meta:
        db_table = "upload_errors"


class ReportJob(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    filters = models.JSONField(default=dict)
    status = status_field()
    file_path = models.CharField(max_length=500, blank=True, db_default="")
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "report_jobs"
        constraints = [models.CheckConstraint(
            condition=Q(status__in=JobStatus.values), name="report_jobs_status_valid")]
