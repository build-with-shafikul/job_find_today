from django.db import models
from django.utils import timezone


class JobPost(models.Model):
    title = models.CharField(max_length=255)
    company = models.CharField(max_length=255, blank=True, default='')
    location = models.CharField(max_length=255, blank=True, default='')
    description = models.TextField(blank=True, default='')
    date_posted = models.DateTimeField(default=timezone.now)
    source_url = models.URLField(max_length=500, blank=True, default='')
    source_site = models.CharField(max_length=100, blank=True, default='')
    job_type = models.CharField(max_length=50, blank=True, default='')
    salary = models.CharField(max_length=100, blank=True, default='')
    requirements = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date_posted']
        indexes = [
            models.Index(fields=['-date_posted']),
            models.Index(fields=['source_site']),
        ]

    def __str__(self):
        return f"{self.title} at {self.company or 'Unknown'}"