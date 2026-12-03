from django.shortcuts import render
from django.utils import timezone
from datetime import timedelta
from .models import JobPost


def job_list(request):
    """Display list of computer operator jobs from last 3 days"""
    days_back = 3
    cutoff_date = timezone.now() - timedelta(days=days_back)
    
    jobs = JobPost.objects.filter(
        date_posted__gte=cutoff_date
    ).order_by('-date_posted')
    
    context = {
        'jobs': jobs,
        'total_jobs': jobs.count(),
        'days_back': days_back,
    }
    return render(request, 'jobfind/job_list.html', context)


def job_detail(request, job_id):
    """Display detailed view of a single job"""
    from django.shortcuts import get_object_or_404
    job = get_object_or_404(JobPost, id=job_id)
    return render(request, 'jobfind/job_detail.html', {'job': job})