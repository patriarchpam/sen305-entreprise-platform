from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Category, ServiceRequest
from .permissions import IsRequestOwnerOrStaff
from .selectors import (
    service_request_filter,
    service_request_status_summary,
)
from .serializers import (
    AssignmentSerializer,
    CategorySerializer,
    CommentCreateSerializer,
    CommentSerializer,
    RequestSummarySerializer,
    ResolutionSerializer,
    ServiceRequestReadSerializer,
    ServiceRequestWriteSerializer,
)
from .services import (
    comment_create,
    service_request_assign,
    service_request_create,
    service_request_resolve,
    service_request_update,
)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only endpoint exposing active service categories ordered by name."""

    permission_classes = [IsAuthenticated]
    serializer_class = CategorySerializer
    queryset = Category.objects.filter(is_active=True).order_by("name")


class ServiceRequestViewSet(viewsets.ModelViewSet):
    queryset = ServiceRequest.objects.none()
    permission_classes = [IsAuthenticated, IsRequestOwnerOrStaff]
    filterset_fields = ["status", "priority", "category"]
    search_fields = ["title", "description", "location"]
    ordering_fields = ["created_at", "updated_at", "priority"]
    ordering = ["-created_at"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ServiceRequest.objects.none()
        return service_request_filter(user=self.request.user)

    def get_serializer_class(self):
        if self.action in {"create", "partial_update"}:
            return ServiceRequestWriteSerializer
        if self.action == "add_comment" or self.action == "add_internal_comment":
            return CommentCreateSerializer
        if self.action == "assign":
            return AssignmentSerializer
        if self.action == "resolve":
            return ResolutionSerializer
        if self.action == "summary":
            return RequestSummarySerializer
        return ServiceRequestReadSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = service_request_create(
            requester=request.user,
            **serializer.validated_data,
        )
        output = ServiceRequestReadSerializer(item, context={"request": request})
        return Response(output.data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        item = self.get_object()
        serializer = self.get_serializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        values = {
            "category": serializer.validated_data.get("category", item.category),
            "title": serializer.validated_data.get("title", item.title),
            "description": serializer.validated_data.get("description", item.description),
            "location": serializer.validated_data.get("location", item.location),
            "priority": serializer.validated_data.get("priority", item.priority),
        }
        try:
            item = service_request_update(item=item, actor=request.user, **values)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc

        output = ServiceRequestReadSerializer(item, context={"request": request})
        return Response(output.data)

    @extend_schema(
        summary="Get user-scoped service request summary statistics",
        description="Returns database-aggregated counts of total, open, assigned, in_progress, resolved, and closed requests visible to the current user.",
        responses={
            200: RequestSummarySerializer,
            403: OpenApiResponse(description="Authentication credentials were not provided."),
        },
    )
    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        counts = service_request_status_summary(queryset=self.get_queryset())
        return Response(counts, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Add a comment to a visible service request",
        description="Creates a public comment on a visible service request with author set automatically from request.user.",
        request=CommentCreateSerializer,
        responses={
            201: CommentSerializer,
            400: OpenApiResponse(description="Validation error on comment body."),
            403: OpenApiResponse(description="Not authenticated or access denied."),
            404: OpenApiResponse(description="Service request not found or not visible."),
        },
    )
    @action(detail=True, methods=["post"], url_path="comments")
    def add_comment(self, request, pk=None):
        item = self.get_object()
        serializer = CommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = comment_create(
            item=item,
            author=request.user,
            **serializer.validated_data,
        )
        output = CommentSerializer(comment, context={"request": request})
        return Response(output.data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Add an internal staff-only comment to a service request",
        description="Creates an internal comment (is_internal=True) visible only to staff users.",
        request=CommentCreateSerializer,
        responses={
            201: CommentSerializer,
            400: OpenApiResponse(description="Validation error on comment body."),
            403: OpenApiResponse(description="Staff access is required."),
            404: OpenApiResponse(description="Service request not found."),
        },
    )
    @action(detail=True, methods=["post"], url_path="internal-comments")
    def add_internal_comment(self, request, pk=None):
        if not request.user.is_staff:
            raise PermissionDenied("Staff access is required.")
        item = self.get_object()
        serializer = CommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = comment_create(
            item=item,
            author=request.user,
            is_internal=True,
            **serializer.validated_data,
        )
        output = CommentSerializer(comment, context={"request": request})
        return Response(output.data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Assign an active staff technician to a service request",
        description="Atomically creates or updates the WorkOrder and transitions the request status to ASSIGNED. Restricted to staff.",
        request=AssignmentSerializer,
        responses={
            200: ServiceRequestReadSerializer,
            400: OpenApiResponse(description="Invalid technician or request already completed."),
            403: OpenApiResponse(description="Staff access is required."),
            404: OpenApiResponse(description="Service request not found."),
        },
    )
    @action(detail=True, methods=["post"], url_path="assign")
    def assign(self, request, pk=None):
        if not request.user.is_staff:
            raise PermissionDenied("Staff access is required.")
        item = self.get_object()
        serializer = AssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            service_request_assign(
                item=item,
                technician=serializer.validated_data["technician"],
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        item.refresh_from_db()
        return Response(
            ServiceRequestReadSerializer(item, context={"request": request}).data
        )

    @extend_schema(
        summary="Resolve an assigned service request",
        description="Atomically records work notes and completion timestamp on the WorkOrder and marks the ServiceRequest as RESOLVED.",
        request=ResolutionSerializer,
        responses={
            200: ServiceRequestReadSerializer,
            400: OpenApiResponse(description="Validation error or no technician assigned."),
            403: OpenApiResponse(description="Only the assigned technician or staff may resolve."),
            404: OpenApiResponse(description="Service request not found or not visible."),
        },
    )
    @action(detail=True, methods=["post"], url_path="resolve")
    def resolve(self, request, pk=None):
        item = self.get_object()
        serializer = ResolutionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            item = service_request_resolve(
                item=item,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        return Response(
            ServiceRequestReadSerializer(item, context={"request": request}).data
        )
