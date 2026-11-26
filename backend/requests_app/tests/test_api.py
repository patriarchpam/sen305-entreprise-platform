from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from requests_app.models import Category, Comment, ServiceRequest, WorkOrder


class ServiceRequestApiTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user("owner", password="pass12345")
        self.other = User.objects.create_user("other", password="pass12345")
        self.staff = User.objects.create_user(
            "staff", password="pass12345", is_staff=True
        )
        self.category = Category.objects.create(name="ICT Support", is_active=True)
        self.inactive_category = Category.objects.create(
            name="Legacy Hardware", is_active=False
        )
        self.item = ServiceRequest.objects.create(
            requester=self.owner,
            category=self.category,
            title="Laboratory computer cannot start",
            description="The workstation has no power indication.",
            location="Software Laboratory",
            priority=1,
        )
        self.list_url = reverse("service-request-list")
        self.detail_url = reverse("service-request-detail", args=[self.item.id])

    def test_anonymous_user_cannot_list_requests(self):
        response = self.client.get(self.list_url)
        self.assertIn(response.status_code, {
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        })

    def test_owner_can_retrieve_request(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], str(self.item.id))

    def test_other_requester_receives_not_found(self):
        self.client.force_authenticate(self.other)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_ignores_server_owned_fields(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(self.list_url, {
            "category": self.category.id,
            "title": "Projector loses signal repeatedly",
            "description": "HDMI signal disappears after ten minutes.",
            "location": "Room B12",
            "priority": 2,
            "requester": self.other.id,
            "status": ServiceRequest.Status.RESOLVED,
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created = ServiceRequest.objects.get(id=response.data["id"])
        self.assertEqual(created.requester, self.owner)
        self.assertEqual(created.status, ServiceRequest.Status.OPEN)

    def test_owner_can_add_comment(self):
        self.client.force_authenticate(self.owner)
        url = reverse("service-request-add-comment", args=[self.item.id])
        response = self.client.post(url, {"body": "Cable checked."}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        comment = Comment.objects.get(service_request=self.item)
        self.assertEqual(comment.author, self.owner)
        self.assertFalse(comment.is_internal)

    def test_list_contains_only_current_user_items(self):
        ServiceRequest.objects.create(
            requester=self.other,
            category=self.category,
            title="Other user request record",
            description="This record must not appear for the owner.",
            location="Room C10",
            priority=4,
        )
        self.client.force_authenticate(self.owner)
        response = self.client.get(self.list_url)
        returned_ids = {row["id"] for row in response.data["results"]}
        self.assertIn(str(self.item.id), returned_ids)
        self.assertEqual(len(returned_ids), 1)

    def test_status_filter(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get(self.list_url, {"status": ServiceRequest.Status.OPEN})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            all(
                row["status"] == ServiceRequest.Status.OPEN
                for row in response.data["results"]
            )
        )

    def test_staff_assign_and_resolve_workflow(self):
        assign_url = reverse("service-request-assign", args=[self.item.id])
        resolve_url = reverse("service-request-resolve", args=[self.item.id])

        # Non-staff cannot assign
        self.client.force_authenticate(self.owner)
        denied_resp = self.client.post(
            assign_url, {"technician_id": self.staff.id}, format="json"
        )
        self.assertEqual(denied_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Staff assigns
        self.client.force_authenticate(self.staff)
        assign_resp = self.client.post(
            assign_url, {"technician_id": self.staff.id}, format="json"
        )
        self.assertEqual(assign_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(assign_resp.data["status"], ServiceRequest.Status.ASSIGNED)
        self.assertEqual(WorkOrder.objects.filter(service_request=self.item).count(), 1)

        # Staff resolves
        resolve_resp = self.client.post(
            resolve_url,
            {"work_notes": "Replaced the damaged HDMI cable and tested for twenty minutes."},
            format="json",
        )
        self.assertEqual(resolve_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resolve_resp.data["status"], ServiceRequest.Status.RESOLVED)
        self.assertIsNotNone(resolve_resp.data["resolved_at"])

    # --- Part N Task 1: Category Read-Only Endpoint ---

    def test_category_list_exposes_only_active_categories(self):
        self.client.force_authenticate(self.owner)
        url = reverse("category-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        rows = (
            response.data["results"]
            if isinstance(response.data, dict) and "results" in response.data
            else response.data
        )
        names = [c["name"] for c in rows]
        self.assertIn("ICT Support", names)
        self.assertNotIn("Legacy Hardware", names)

    def test_category_post_method_not_allowed(self):
        self.client.force_authenticate(self.staff)
        url = reverse("category-list")
        response = self.client.post(url, {"name": "New Category"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    # --- Part N Task 2: Request Summary Statistics ---

    def test_request_summary_statistics_differ_for_requester_and_staff(self):
        ServiceRequest.objects.create(
            requester=self.other,
            category=self.category,
            title="Other requester assigned issue",
            description="Visible to staff and other only.",
            location="Lab 3",
            priority=2,
            status=ServiceRequest.Status.ASSIGNED,
        )
        summary_url = reverse("service-request-summary")

        self.client.force_authenticate(self.owner)
        owner_resp = self.client.get(summary_url)
        self.assertEqual(owner_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(owner_resp.data["total"], 1)
        self.assertEqual(owner_resp.data["open"], 1)
        self.assertEqual(owner_resp.data["assigned"], 0)

        self.client.force_authenticate(self.staff)
        staff_resp = self.client.get(summary_url)
        self.assertEqual(staff_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(staff_resp.data["total"], 2)
        self.assertEqual(staff_resp.data["open"], 1)
        self.assertEqual(staff_resp.data["assigned"], 1)

    # --- Part N Task 3: Internal Staff Comment Action ---

    def test_internal_comment_staff_success_and_hidden_from_requester(self):
        internal_url = reverse(
            "service-request-add-internal-comment", args=[self.item.id]
        )

        # Requester is denied
        self.client.force_authenticate(self.owner)
        denied = self.client.post(
            internal_url, {"body": "Attempted internal note"}, format="json"
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        # Staff succeeds
        self.client.force_authenticate(self.staff)
        created = self.client.post(
            internal_url, {"body": "Internal escalation to network team."}, format="json"
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertTrue(created.data["is_internal"])
        self.assertEqual(created.data["author"]["username"], self.staff.username)

        # Staff sees internal comment on retrieve
        staff_detail = self.client.get(self.detail_url)
        self.assertEqual(len(staff_detail.data["comments"]), 1)

        # Ordinary requester does not see internal comment on retrieve
        self.client.force_authenticate(self.owner)
        owner_detail = self.client.get(self.detail_url)
        self.assertEqual(len(owner_detail.data["comments"]), 0)

    # --- Part N Task 4: Simple JWT Token Authentication ---

    def test_jwt_bearer_token_authentication_and_invalid_token_rejection(self):
        refresh = RefreshToken.for_user(self.owner)
        access_token = str(refresh.access_token)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        ok_resp = self.client.get(self.list_url)
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_resp.data["count"], 1)

        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid.token.value")
        bad_resp = self.client.get(self.list_url)
        self.assertIn(bad_resp.status_code, {
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        })
