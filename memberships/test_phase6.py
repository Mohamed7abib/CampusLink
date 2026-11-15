from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from clubs.models import Club, ClubApplication, ClubDepartment, ClubNotification
from .models import MembershipHistory, MembershipNotification, MembershipRequest


class MembershipManagementPhase6Tests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.club_account = user_model.objects.create_user(
            username="phase6-club",
            email="phase6-club@example.com",
            password="ClubPassphrase!2026",
            role="CLUB",
        )
        self.student = user_model.objects.create_user(
            username="phase6-student",
            email="phase6-student@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
            first_name="Phase",
            last_name="Student",
        )
        self.other_club_account = user_model.objects.create_user(
            username="phase6-other-club",
            email="phase6-other-club@example.com",
            password="ClubPassphrase!2026",
            role="CLUB",
        )
        self.club = self._create_club(
            "Phase 6 Club",
            "phase6-club@example.com",
            self.club_account,
        )
        self.other_club = self._create_club(
            "Phase 6 Other Club",
            "phase6-other@example.com",
            self.other_club_account,
        )
        self.department = ClubDepartment.objects.create(
            club=self.club,
            name="Technology",
            status=ClubDepartment.Status.ACTIVE,
        )
        self.other_department = ClubDepartment.objects.create(
            club=self.other_club,
            name="External Relations",
            status=ClubDepartment.Status.ACTIVE,
        )

    def _create_club(self, name, email, account):
        applicant = get_user_model().objects.create_user(
            username=f"applicant-{name.lower().replace(' ', '-')}",
            email=f"{name.lower().replace(' ', '-')}@example.com",
            password="UserPassphrase!2026",
        )
        application = ClubApplication.objects.create(
            name=name,
            category="Academic",
            description="A Phase 6 club.",
            official_email=email,
            president_name="President",
            president_email=applicant.email,
            submitted_by=applicant,
            status=ClubApplication.Status.APPROVED,
        )
        return Club.objects.create(
            application=application,
            account=account,
            name=name,
            category="Academic",
            description=application.description,
            official_email=email,
            president_name="President",
            president_email=applicant.email,
        )

    def test_student_submission_creates_history_and_notifications(self):
        self.client.force_login(self.student)
        response = self.client.post(
            reverse("memberships:join_club", args=[self.club.slug]),
            {
                "introduction": "I build things.",
                "motivation": "I want to contribute.",
                "department": self.department.pk,
                "department_reason": "Technology fits me.",
                "availability": "4",
                "confirmed": "on",
            },
        )
        self.assertRedirects(
            response,
            reverse("clubs:club_detail", args=[self.club.slug]),
        )
        membership = MembershipRequest.objects.get(
            student=self.student,
            club=self.club,
        )
        self.assertTrue(
            MembershipHistory.objects.filter(
                membership_request=membership,
                status=MembershipRequest.Status.PENDING,
            ).exists()
        )
        self.assertTrue(
            MembershipNotification.objects.filter(
                recipient=self.student,
                membership_request=membership,
                kind="SUBMITTED",
            ).exists()
        )
        self.assertTrue(
            ClubNotification.objects.filter(
                club=self.club,
                title="New membership request",
            ).exists()
        )

    def test_club_can_approve_and_assign_valid_department(self):
        membership = MembershipRequest.objects.create(
            student=self.student,
            club=self.club,
            department=self.department,
            motivation="Motivation",
            confirmed=True,
        )
        self.client.force_login(self.club_account)
        response = self.client.post(
            reverse(
                "memberships:review_membership_request",
                args=[self.club.slug, membership.pk],
            ),
            {
                "action": "approve",
                "department": self.department.pk,
                "admin_notes": "Welcome to the team.",
            },
        )
        self.assertRedirects(
            response,
            reverse("memberships:manage_membership_requests", args=[self.club.slug]),
        )
        membership.refresh_from_db()
        self.assertEqual(membership.status, MembershipRequest.Status.APPROVED)
        self.assertEqual(membership.reviewed_by, self.club_account)
        self.assertEqual(membership.department, self.department)
        self.assertTrue(
            MembershipNotification.objects.filter(
                recipient=self.student,
                membership_request=membership,
                kind="APPROVED",
            ).exists()
        )

    def test_cross_club_department_assignment_is_rejected(self):
        membership = MembershipRequest.objects.create(
            student=self.student,
            club=self.club,
            department=self.department,
            motivation="Motivation",
            confirmed=True,
        )
        self.client.force_login(self.club_account)
        response = self.client.post(
            reverse(
                "memberships:review_membership_request",
                args=[self.club.slug, membership.pk],
            ),
            {
                "action": "approve",
                "department": self.other_department.pk,
            },
        )
        self.assertRedirects(
            response,
            reverse("memberships:manage_membership_requests", args=[self.club.slug]),
        )
        membership.refresh_from_db()
        self.assertEqual(membership.status, MembershipRequest.Status.PENDING)
        self.assertEqual(membership.department, self.department)

    def test_other_club_cannot_manage_requests(self):
        membership = MembershipRequest.objects.create(
            student=self.student,
            club=self.club,
            department=self.department,
            motivation="Motivation",
            confirmed=True,
        )
        self.client.force_login(self.other_club_account)
        response = self.client.post(
            reverse(
                "memberships:review_membership_request",
                args=[self.other_club.slug, membership.pk],
            ),
            {"action": "approve"},
        )
        self.assertEqual(response.status_code, 404)
        membership.refresh_from_db()
        self.assertEqual(membership.status, MembershipRequest.Status.PENDING)

    def test_dashboard_exposes_membership_statistics(self):
        MembershipRequest.objects.create(
            student=self.student,
            club=self.club,
            department=self.department,
            status=MembershipRequest.Status.APPROVED,
        )
        self.client.force_login(self.club_account)
        response = self.client.get(reverse("clubs:dashboard"))
        self.assertEqual(response.context["member_count"], 1)
        self.assertContains(response, "Members by department")
