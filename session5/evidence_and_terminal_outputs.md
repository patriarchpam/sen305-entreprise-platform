# Lab Session 5 — REST API Evidence & Terminal Outputs

## 1. Installed Packages (`Step B1 & B4`)

```text
djangorestframework==3.18.3
django-filter==26.2
drf-spectacular==0.30.0
djangorestframework_simplejwt==5.5.1
```

---

## 2. Write Serializer Validation Evidence (`Step C3`)

```text
=== STEP C3: SERIALIZER VALIDATION ===
is_valid: False
errors: {
  'category': [ErrorDetail(string='This field may not be null.', code='null')],
  'title': [ErrorDetail(string='Use at least 8 characters.', code='invalid')],
  'description': [ErrorDetail(string='This field may not be blank.', code='blank')],
  'location': [ErrorDetail(string='This field may not be blank.', code='blank')],
  'priority': [ErrorDetail(string='A valid integer is required.', code='invalid')]
}
```
Server-owned fields (`requester`, `status`, `resolved_at`, `created_at`) are ignored by `ServiceRequestWriteSerializer`.

---

## 3. List Endpoint Query Count Check (`Step M2`)

```text
=== STEP M2: LIST ENDPOINT QUERY COUNT ===
rows fetched: 10
sample: [
  ('Laboratory workstation issue #12', 'Electrical', 'requester1'),
  ('Laboratory workstation issue #11', 'Electrical', 'requester1')
]
query count: 1
```
Because `service_request_list` uses `.select_related("requester", "category")`, accessing `r.category.name` and `r.requester.username` across 10 rows executes only **1 SQL query** (no N+1 query problem).

---

## 4. OpenAPI Schema Generation & Validation (`Step G3, Step M3 & Part N Task 5`)

```text
$ python manage.py spectacular --file openapi-schema.yml --validate
Schema generation summary:
Warnings: 0 (0 unique)
Errors:   0 (0 unique)
```

Documented endpoints in `openapi-schema.yml`:
- `GET /api/v1/categories/` & `GET /api/v1/categories/{id}/` (Read-only active categories)
- `GET /api/v1/requests/` & `POST /api/v1/requests/` (List & create requests)
- `GET /api/v1/requests/summary/` (User-scoped database-aggregated status counts)
- `GET /api/v1/requests/{id}/` & `PATCH /api/v1/requests/{id}/` (Retrieve & partial update)
- `POST /api/v1/requests/{id}/comments/` (Add public comment)
- `POST /api/v1/requests/{id}/internal-comments/` (Add staff-only internal comment)
- `POST /api/v1/requests/{id}/assign/` (Assign active staff technician)
- `POST /api/v1/requests/{id}/resolve/` (Resolve assigned service request)
- `POST /api/v1/token/` & `POST /api/v1/token/refresh/` (SimpleJWT token obtain & refresh)

---

## 5. Complete Automated Test Suite Output (`33 / 33` Passing Tests)

```text
$ python manage.py test requests_app.tests -v 2
Creating test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')...
Found 33 test(s).
...
test_anonymous_user_cannot_list_requests (requests_app.tests.test_api.ServiceRequestApiTests.test_anonymous_user_cannot_list_requests) ... ok
test_category_list_exposes_only_active_categories (requests_app.tests.test_api.ServiceRequestApiTests.test_category_list_exposes_only_active_categories) ... ok
test_category_post_method_not_allowed (requests_app.tests.test_api.ServiceRequestApiTests.test_category_post_method_not_allowed) ... ok
test_create_ignores_server_owned_fields (requests_app.tests.test_api.ServiceRequestApiTests.test_create_ignores_server_owned_fields) ... ok
test_internal_comment_staff_success_and_hidden_from_requester (requests_app.tests.test_api.ServiceRequestApiTests.test_internal_comment_staff_success_and_hidden_from_requester) ... ok
test_jwt_bearer_token_authentication_and_invalid_token_rejection (requests_app.tests.test_api.ServiceRequestApiTests.test_jwt_bearer_token_authentication_and_invalid_token_rejection) ... ok
test_list_contains_only_current_user_items (requests_app.tests.test_api.ServiceRequestApiTests.test_list_contains_only_current_user_items) ... ok
test_other_requester_receives_not_found (requests_app.tests.test_api.ServiceRequestApiTests.test_other_requester_receives_not_found) ... ok
test_owner_can_add_comment (requests_app.tests.test_api.ServiceRequestApiTests.test_owner_can_add_comment) ... ok
test_owner_can_retrieve_request (requests_app.tests.test_api.ServiceRequestApiTests.test_owner_can_retrieve_request) ... ok
test_request_summary_statistics_differ_for_requester_and_staff (requests_app.tests.test_api.ServiceRequestApiTests.test_request_summary_statistics_differ_for_requester_and_staff) ... ok
test_staff_assign_and_resolve_workflow (requests_app.tests.test_api.ServiceRequestApiTests.test_staff_assign_and_resolve_workflow) ... ok
test_status_filter (requests_app.tests.test_api.ServiceRequestApiTests.test_status_filter) ... ok
test_assigned_technician_resolution_changes_both_models (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_assigned_technician_resolution_changes_both_models) ... ok
test_filtered_pagination_preserves_q_and_status (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_filtered_pagination_preserves_q_and_status) ... ok
test_invalid_post_does_not_create_request (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_invalid_post_does_not_create_request) ... ok
test_list_requires_login (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_list_requires_login) ... ok
test_non_staff_assignment_returns_403_and_creates_no_work_order (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_non_staff_assignment_returns_403_and_creates_no_work_order) ... ok
test_other_requester_receives_404 (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_other_requester_receives_404) ... ok
test_owner_can_open_detail (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_owner_can_open_detail) ... ok
test_resolution_without_assignment_leaves_request_unchanged (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_resolution_without_assignment_leaves_request_unchanged) ... ok
test_staff_assignment_creates_one_work_order_and_sets_assigned (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_staff_assignment_creates_one_work_order_and_sets_assigned) ... ok
test_summary_counts_respect_visibility (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_summary_counts_respect_visibility) ... ok
test_valid_post_creates_request_for_logged_in_user (requests_app.tests.test_request_crud.ServiceRequestCrudTests.test_valid_post_creates_request_for_logged_in_user) ... ok
test_category_in_use_is_protected (requests_app.tests.test_models.ServiceRequestModelTests.test_category_in_use_is_protected) ... ok
test_closed_without_summary_or_timestamp_fails_clean (requests_app.tests.test_models.ServiceRequestModelTests.test_closed_without_summary_or_timestamp_fails_clean) ... ok
test_database_constraint_rejects_priority_six (requests_app.tests.test_models.ServiceRequestModelTests.test_database_constraint_rejects_priority_six) ... ok
test_default_status_is_open (requests_app.tests.test_models.ServiceRequestModelTests.test_default_status_is_open) ... ok
test_due_at_filtering (requests_app.tests.test_models.ServiceRequestModelTests.test_due_at_filtering) ... ok
test_priority_validator_rejects_zero (requests_app.tests.test_models.ServiceRequestModelTests.test_priority_validator_rejects_zero) ... ok
test_request_accepts_only_one_work_order (requests_app.tests.test_models.ServiceRequestModelTests.test_request_accepts_only_one_work_order) ... ok
test_resolved_without_summary_or_timestamp_fails_clean (requests_app.tests.test_models.ServiceRequestModelTests.test_resolved_without_summary_or_timestamp_fails_clean) ... ok
test_valid_resolved_passes_clean (requests_app.tests.test_models.ServiceRequestModelTests.test_valid_resolved_passes_clean) ... ok

----------------------------------------------------------------------
Ran 33 tests in 47.999s

OK
```
