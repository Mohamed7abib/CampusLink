from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from clubs.models import Club, ClubApplication, ClubDepartment
from .models import MembershipRequest


class MembershipRequestTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.club_account = user_model.objects.create_user(
            username="club-account",
            email="club@example.com",
            password="test-password",
            role="CLUB",
        )
        self.student = user_model.objects.create_user(
            username="student",
            email="student@example.com",
            password="test-password",
            first_name="Sam",
            last_name="Student",
            phone="+216 12345678",
        )
        self.other_user = user_model.objects.create_user(
            username="other-user",
            email="other@example.com",
            password="test-password",
        )
        applicant = user_model.objects.create_user(
            username="applicant",
            email="applicant@example.com",
            password="test-password",
        )
        application = ClubApplication.objects.create(
            name="Test Club",
            category="Academic",
            description="A test club",
            official_email="club@example.com",
            president_name="Club Owner",
            president_email="president@example.com",
            submitted_by=applicant,
        )
        self.club = Club.objects.create(
            application=application,
            account=self.club_account,
            name=application.name,
            category=application.category,
            description=application.description,
            official_email=application.official_email,
            president_name=application.president_name,
            president_email=application.president_email,
        )
        self.department = ClubDepartment.objects.create(
            club=self.club,
            name="Technology",
            description="Build and learn.",
        )

    def create_membership_request(self, status=MembershipRequest.Status.PENDING):
        return MembershipRequest.objects.create(
            student=self.student,
            club=self.club,
            status=status,
            first_name=self.student.first_name,
            last_name=self.student.last_name,
            email=self.student.email,
            phone=self.student.phone,
            introduction="I am a student.",
            motivation="I want to learn.",
            department=self.department,
            department_reason="It matches my interests.",
            availability="4",
            confirmed=True,
        )

    def test_student_gets_prefilled_membership_application(self):
        self.client.force_login(self.student)

        response = self.client.get(
            reverse("memberships:join_club", kwargs={"slug": self.club.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="Sam" readonly aria-readonly="true"')
        self.assertContains(response, 'value="Student" readonly aria-readonly="true"')
        self.assertContains(response, 'value="student@example.com" readonly aria-readonly="true"')
        self.assertContains(response, 'value="+216 12345678" readonly aria-readonly="true"')
        self.assertContains(
            response,
            'class="form-control bg-light account-info" value="Sam"',
        )
        self.assertContains(response, "pointer-events: none")
        self.assertContains(response, 'tabindex="-1"')
        self.assertContains(response, "Which Department Would You Like to Join?")

    def test_all_membership_application_fields_are_required_except_comments(self):
        from memberships.forms import MembershipApplicationForm

        form = MembershipApplicationForm(club=self.club)

        for field_name, field in form.fields.items():
            if field_name == "additional_comments":
                self.assertFalse(field.required)
            else:
                self.assertTrue(field.required, field_name)

        invalid_form = MembershipApplicationForm(
            data={
                "introduction": "",
                "motivation": "",
                "department": "",
                "department_reason": "",
                "availability": "",
                "confirmed": "",
                "additional_comments": "",
            },
            club=self.club,
        )
        self.assertFalse(invalid_form.is_valid())

    def test_student_can_submit_application_and_profile_is_snapshotted(self):
        self.client.force_login(self.student)

        response = self.client.post(
            reverse("memberships:join_club", kwargs={"slug": self.club.slug}),
            {
                "introduction": "I am a student.",
                "motivation": "I want to learn.",
                "department": self.department.pk,
                "department_reason": "It matches my interests.",
                "availability": "4",
                "confirmed": "on",
                "additional_comments": "Please contact me by email.",
                "first_name": "Changed",
                "last_name": "Identity",
                "email": "changed@example.com",
                "phone": "000",
            },
        )

        self.assertRedirects(
            response,
            reverse("clubs:club_detail", kwargs={"slug": self.club.slug}),
        )
        request = MembershipRequest.objects.get(
            student=self.student,
            club=self.club,
        )
        self.assertEqual(request.first_name, "Sam")
        self.assertEqual(request.last_name, "Student")
        self.assertEqual(request.email, "student@example.com")
        self.assertEqual(request.phone, "+216 12345678")
        self.assertEqual(request.department, self.department)
        self.assertEqual(request.availability, "4")
        self.assertTrue(request.confirmed)
        self.assertEqual(
            request.additional_comments,
            "Please contact me by email.",
        )
        self.assertEqual(request.first_name, "Sam")
        self.assertEqual(request.last_name, "Student")
        self.assertEqual(request.email, "student@example.com")
        self.assertEqual(request.phone, "+216 12345678")

    def test_existing_request_cannot_be_submitted_again_while_pending(self):
        self.create_membership_request()
        self.client.force_login(self.student)

        response = self.client.get(
            reverse("memberships:join_club", kwargs={"slug": self.club.slug})
        )

        self.assertRedirects(
            response,
            reverse("clubs:club_detail", kwargs={"slug": self.club.slug}),
        )
        self.assertEqual(MembershipRequest.objects.count(), 1)
        detail_response = self.client.get(
            reverse("clubs:club_detail", kwargs={"slug": self.club.slug})
        )
        self.assertContains(detail_response, "Request already submitted")
        self.assertContains(detail_response, "Delete Request")

    def test_student_can_delete_request_from_memberships_page(self):
        membership_request = self.create_membership_request()
        self.client.force_login(self.student)
        delete_url = reverse(
            "memberships:delete_membership_request",
            kwargs={"request_id": membership_request.pk},
        )

        page = self.client.get(reverse("memberships:my_memberships"))
        self.assertContains(page, "Delete Request")

        response = self.client.post(
            delete_url,
            {"return_to": "my_memberships"},
        )

        self.assertRedirects(
            response,
            reverse("memberships:my_memberships"),
        )
        self.assertFalse(
            MembershipRequest.objects.filter(pk=membership_request.pk).exists()
        )

    def test_student_can_delete_request_from_club_page_and_reapply(self):
        membership_request = self.create_membership_request()
        self.client.force_login(self.student)

        response = self.client.post(
            reverse(
                "memberships:delete_membership_request",
                kwargs={"request_id": membership_request.pk},
            ),
            {"return_to": "club"},
        )

        self.assertRedirects(
            response,
            reverse("clubs:club_detail", kwargs={"slug": self.club.slug}),
        )
        self.assertFalse(
            MembershipRequest.objects.filter(pk=membership_request.pk).exists()
        )
        self.assertEqual(
            self.client.get(
                reverse("memberships:join_club", kwargs={"slug": self.club.slug})
            ).status_code,
            200,
        )

    def test_student_can_leave_after_request_was_approved(self):
        membership_request = self.create_membership_request(
            status=MembershipRequest.Status.APPROVED,
        )
        self.client.force_login(self.student)

        response = self.client.post(
            reverse(
                "memberships:delete_membership_request",
                kwargs={"request_id": membership_request.pk},
            ),
            {"return_to": "club"},
        )

        self.assertRedirects(
            response,
            reverse("clubs:club_detail", kwargs={"slug": self.club.slug}),
        )
        self.assertFalse(
            MembershipRequest.objects.filter(pk=membership_request.pk).exists()
        )

    def test_user_cannot_delete_another_students_request(self):
        membership_request = self.create_membership_request()
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse(
                "memberships:delete_membership_request",
                kwargs={"request_id": membership_request.pk},
            ),
            {"return_to": "my_memberships"},
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            MembershipRequest.objects.filter(pk=membership_request.pk).exists()
        )

    def test_club_account_can_view_and_approve_request(self):
        membership_request = self.create_membership_request()
        manage_url = reverse(
            "memberships:manage_membership_requests",
            kwargs={"slug": self.club.slug},
        )
        review_url = reverse(
            "memberships:review_membership_request",
            kwargs={
                "slug": self.club.slug,
                "request_id": membership_request.pk,
            },
        )
        self.client.force_login(self.club_account)

        response = self.client.get(manage_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "It matches my interests.")

        response = self.client.post(review_url, {"action": "approve"})

        self.assertRedirects(response, manage_url)
        membership_request.refresh_from_db()
        self.assertEqual(
            membership_request.status,
            MembershipRequest.Status.APPROVED,
        )

    def test_non_owner_cannot_manage_or_review_requests(self):
        membership_request = self.create_membership_request()
        self.client.force_login(self.other_user)
        manage_url = reverse(
            "memberships:manage_membership_requests",
            kwargs={"slug": self.club.slug},
        )
        review_url = reverse(
            "memberships:review_membership_request",
            kwargs={
                "slug": self.club.slug,
                "request_id": membership_request.pk,
            },
        )

        self.assertEqual(self.client.get(manage_url).status_code, 403)
        self.assertEqual(
            self.client.post(review_url, {"action": "reject"}).status_code,
            403,
        )
