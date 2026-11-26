from django.db.models import Count, Q
from .models import ServiceRequest


def service_request_list(*, user):
    queryset = (
        ServiceRequest.objects
        .select_related("requester", "category")
        .annotate(comment_count=Count("comments"))
        .order_by("-created_at")
    )
    return queryset if user.is_staff else queryset.filter(requester=user)


def service_request_filter(*, user, status="", query=""):
    queryset = service_request_list(user=user)
    if status:
        queryset = queryset.filter(status=status)
    if query:
        queryset = queryset.filter(
            Q(title__icontains=query)
            | Q(description__icontains=query)
            | Q(location__icontains=query)
        )
    return queryset


def service_request_get(*, user, request_id):
    return service_request_list(user=user).get(id=request_id)


def service_request_summary_counts(*, user):
    queryset = ServiceRequest.objects.all()
    if not user.is_staff:
        queryset = queryset.filter(requester=user)
    return queryset.aggregate(
        open_count=Count("id", filter=Q(status=ServiceRequest.Status.OPEN)),
        assigned_count=Count("id", filter=Q(status=ServiceRequest.Status.ASSIGNED)),
        resolved_count=Count("id", filter=Q(status=ServiceRequest.Status.RESOLVED)),
    )


def service_request_status_summary(*, queryset):
    return queryset.aggregate(
        total=Count("id", distinct=True),
        open=Count("id", filter=Q(status=ServiceRequest.Status.OPEN), distinct=True),
        assigned=Count("id", filter=Q(status=ServiceRequest.Status.ASSIGNED), distinct=True),
        in_progress=Count("id", filter=Q(status=ServiceRequest.Status.IN_PROGRESS), distinct=True),
        resolved=Count("id", filter=Q(status=ServiceRequest.Status.RESOLVED), distinct=True),
        closed=Count("id", filter=Q(status=ServiceRequest.Status.CLOSED), distinct=True),
    )
