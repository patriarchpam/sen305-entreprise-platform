# VUA-SEN305 Lab Session 5 — Practical Report Sheet & Submission Package

## Group & Submission Details

| Field | Student Entry |
| :--- | :--- |
| **Project Repository Link** | https://github.com/patriarchpam/sen305-entreprise-platform.git |
| **Group Name** | Enterprise Platform |
| **Group Leader** | Pam Patriarch Yeipyeng |
| **Student Name** | Pam Patriarch Yeipyeng |
| **Registration Number** | `VUG/SEN/24/12478` |
| **Date** | 2026-11-26 |
| **Branch** | `feature/drf-service-request-api` |
| **Commit Hash** | `f84c2d6` |
| **Django Version** | `5.2.18` |
| **DRF Version** | `3.18.3` |
| **Passing API Tests** | `13 / 13` API tests (`33 / 33` total tests in `requests_app.tests`) |

---

## Endpoint Results (Part M & Part O)

| Endpoint Test | Expected | Observed |
| :--- | :--- | :--- |
| **Anonymous list** | `401` or `403` | `403 Forbidden` (SessionAuthentication) / `401 Unauthorized` (invalid Bearer token) |
| **Owner list** | `200`; own records | `200 OK`; paginated response containing only `owner`'s visible requests |
| **Valid create** | `201` | `201 Created`; returns serialized request with `requester` set from `request.user` and `status = "open"` |
| **Invalid create** | `400` | `400 Bad Request`; field-level errors on `category`, `title`, `description`, `location`, `priority` |
| **Other requester detail** | `404` | `404 Not Found` (object excluded by user-scoped selector queryset) |
| **Owner comment** | `201` | `201 Created`; `author` populated from `request.user`, `is_internal = false` |
| **Non-staff assignment** | `403` | `403 Forbidden` (`{"detail": "Staff access is required."}`) |
| **Staff assignment** | `200` | `200 OK`; creates/updates `WorkOrder` and transitions request to `"assigned"` atomically |
| **Resolution** | `200`; both models updated | `200 OK`; updates `WorkOrder` (`work_notes`, `completed_at`) and `ServiceRequest` (`status="resolved"`, `resolved_at`, `resolution_summary`) |
| **Schema validation** | Pass | `Pass` (`0 errors, 0 warnings` via `manage.py spectacular --file openapi-schema.yml --validate`) |

---

## Part N — Guided In-Lab Exercise Verification

| Area | Pass Condition | Implementation & Test Evidence |
| :--- | :--- | :--- |
| **Task 1: Categories (`/api/v1/categories/`)** | Read-only endpoint exposes active categories only | `CategoryViewSet(ReadOnlyModelViewSet)` filters `Category.objects.filter(is_active=True).order_by("name")`. Verified by `test_category_list_exposes_only_active_categories` (`200 OK`) and `test_category_post_method_not_allowed` (`405 Method Not Allowed`). |
| **Task 2: Summary (`/api/v1/requests/summary/`)** | Counts are scoped and database-aggregated | Collection action calling `service_request_status_summary(queryset=self.get_queryset())` using single-query `Count("id", filter=Q(...), distinct=True)` for `total`, `open`, `assigned`, `in_progress`, `resolved`, and `closed`. Verified by `test_request_summary_statistics_differ_for_requester_and_staff`. |
| **Task 3: Internal Comments (`/api/v1/requests/{uuid}/internal-comments/`)** | Staff-only and hidden from requesters | Action checks `request.user.is_staff`, sets `is_internal=True` via `comment_create`, and `ServiceRequestReadSerializer.get_comments` filters `is_internal=False` for non-staff users. Verified by `test_internal_comment_staff_success_and_hidden_from_requester`. |
| **Task 4: JWT Auth (`/api/v1/token/`, `/api/v1/token/refresh/`)** | Valid Bearer token works; invalid token fails | Configured `JWTAuthentication` alongside `SessionAuthentication`. Verified by `test_jwt_bearer_token_authentication_and_invalid_token_rejection` (no tokens committed). |
| **Task 5: Documentation (`/api/schema/`, `/api/docs/`)** | Custom actions and responses are understandable | Decorated custom actions with `@extend_schema` documenting request serializers and `200`, `201`, `400`, `403`, `404` responses; generated and validated `openapi-schema.yml` with 0 warnings/errors. |
| **Regression** | All earlier HTML and API tests still pass | All **33 tests** (`ServiceRequestApiTests`, `ServiceRequestCrudTests`, `ServiceRequestModelTests`) pass. |

---

## Short Reflection Answers

### 1. Which serializer fields are controlled by the server and why?
`requester`, `author`, `status`, `is_internal`, `resolved_at`, `created_at`, and `updated_at` are controlled exclusively by the server (excluded from `ServiceRequestWriteSerializer` and `CommentCreateSerializer`, or marked `read_only=True`). If the API accepted these fields from client payloads, an attacker could impersonate another user (`requester` or `author`), forge audit timestamps (`created_at`, `resolved_at`), inject staff-only notes (`is_internal=True`), or mark a request as `RESOLVED` without going through technician assignment and work-order completion.

### 2. How does the queryset stop one requester from reading another request?
`ServiceRequestViewSet.get_queryset()` delegates to `service_request_filter(user=self.request.user)`, which calls `service_request_list(user=user)`. For any non-staff user, that selector applies `.filter(requester=user)`. When `requester2` requests `/api/v1/requests/{uuid}/` for a request owned by `requester1`, DRF's `get_object()` looks up `{uuid}` strictly inside `requester2`'s scoped queryset, finds no row, and raises `Http404` (`404 Not Found`), preventing both unauthorized data access and UUID existence enumeration.

### 3. Why must workflow actions call services rather than saving models in the viewset?
Workflow transitions (`service_request_assign` and `service_request_resolve`) mutate multiple related tables (`ServiceRequest` and `WorkOrder`) and enforce domain invariants (e.g., locking rows with `select_for_update()`, rejecting assignment on completed requests, requiring an assigned technician before resolving, and running `full_clean()`). Calling the `@transaction.atomic` service functions ensures atomicity (both models succeed or roll back together) and prevents duplicating business logic between the HTML views and the REST API viewset.

### 4. What is the difference between a 400, 403 and 404 response in this API?
- **`400 Bad Request`**: The authenticated user sent malformed input or violated a domain/validation rule (e.g., a title shorter than 8 characters, an inactive category, or attempting to resolve an unassigned request).
- **`403 Forbidden`**: The client lacks permission to perform the operation (e.g., an unauthenticated session request, or a non-staff user attempting `POST /assign/` or `POST /internal-comments/`).
- **`404 Not Found`**: The target resource UUID does not exist or falls outside the current user's row-level visibility scope (`service_request_filter(user=request.user)`), avoiding disclosure of another user's private request.
