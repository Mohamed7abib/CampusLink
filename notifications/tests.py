from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from clubs.models import Club, ClubApplication, ClubDepartment, ClubFollow
from memberships.models import MembershipRequest

from .models import Notification


class NotificationCenterTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.student = user_model.objects.create_user(
            username="notification-student",
            email="notification-student@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
        )
        self.other_student = user_model.objects.create_user(
            username="notification-other",
            email="notification-other@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
        )
        self.club_account = user_model.objects.create_user(
            username="notification-club",
            email="notification-club@example.com",
            password="ClubPassphrase!2026",
            role="CLUB",
        )
        applicant = user_model.objects.create_user(
            username="notification-applicant",
            email="notification-applicant@example.com",
            password="UserPassphrase!2026",
        )
        application = ClubApplication.objects.create(
            name="Notification Club",
            category="Academic",
            description="A notification test club.",
            official_email="notification-club@example.com",
            president_name="President",
            president_email=applicant.email,
            submitted_by=applicant,
            status=ClubApplication.Status.APPROVED,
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
        )

    def create_notification(self, recipient=None, is_read=False):
        return Notification.objects.create(
            recipient=recipient or self.student,
            notification_type=Notification.Type.CLUB_ANNOUNCEMENT,
            title="A notification",
            message="Notification message",
            is_read=is_read,
        )

    def test_notification_creation_defaults_to_unread_and_has_recipient(self):
        notification = self.create_notification()

        self.assertEqual(notification.recipient, self.student)
        self.assertFalse(notification.is_read)
        self.assertEqual(notification.notification_type, "CLUB_ANNOUNCEMENT")

    def test_membership_submission_notifies_student_and_club_manager(self):
        ClubFollow.objects.create(user=self.student, club=self.club)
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

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.student,
                notification_type=Notification.Type.MEMBERSHIP_REQUEST_SUBMITTED,
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.club_account,
                notification_type=Notification.Type.MEMBERSHIP_REQUEST_SUBMITTED,
            ).exists()
        )

    def test_mark_one_notification_read_is_user_scoped(self):
        notification = self.create_notification(recipient=self.student)
        other_notification = self.create_notification(recipient=self.other_student)
        self.client.force_login(self.student)

        response = self.client.post(
            reverse("notifications:mark_read", args=[notification.pk])
        )

        self.assertRedirects(response, reverse("notifications:list"))
        notification.refresh_from_db()
        other_notification.refresh_from_db()
        self.assertTrue(notification.is_read)
        self.assertFalse(other_notification.is_read)

    def test_user_cannot_mark_another_users_notification(self):
        notification = self.create_notification(recipient=self.other_student)
        self.client.force_login(self.student)

        response = self.client.post(
            reverse("notifications:mark_read", args=[notification.pk])
        )

        self.assertEqual(response.status_code, 404)
        notification.refresh_from_db()
        self.assertFalse(notification.is_read)

    def test_mark_all_only_updates_current_users_notifications(self):
        self.create_notification()
        other_notification = self.create_notification(recipient=self.other_student)
        self.client.force_login(self.student)

        response = self.client.post(reverse("notifications:mark_all_read"))

        self.assertRedirects(response, reverse("notifications:list"))
        self.assertFalse(Notification.objects.filter(recipient=self.student, is_read=False).exists())
        other_notification.refresh_from_db()
        self.assertFalse(other_notification.is_read)

    def test_notification_center_requires_login(self):
        response = self.client.get(reverse("notifications:list"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('notifications:list')}",
        )

    def test_notification_center_paginates_and_filters(self):
        for index in range(11):
            self.create_notification(is_read=index == 0)
        self.client.force_login(self.student)

        response = self.client.get(reverse("notifications:list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].paginator.num_pages, 2)

        unread_response = self.client.get(
            reverse("notifications:list"),
            {"filter": "unread"},
        )
        self.assertEqual(unread_response.context["notifications"].count(), 10)

    def test_announcement_notifies_followers_only(self):
        ClubFollow.objects.create(user=self.student, club=self.club)
        self.client.force_login(self.club_account)

        response = self.client.post(
            reverse("clubs:create_post"),
            {"content": "A private club update"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.student,
                notification_type=Notification.Type.CLUB_ANNOUNCEMENT,
                message="A private club update",
            ).exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                recipient=self.other_student,
                message="A private club update",
            ).exists()
        )

    def test_application_submission_notifies_submitter(self):
        applicant = get_user_model().objects.create_user(
            username="new-applicant",
            email="new-applicant@example.com",
            password="UserPassphrase!2026",
        )
        self.client.force_login(applicant)
        response = self.client.post(
            reverse("clubs:apply_for_club"),
            {
                "name": "New Notification Club",
                "category": "Academic",
                "description": "A submitted application.",
                "official_email": "new-notification-club@example.com",
                "president_name": "Applicant",
                "president_email": applicant.email,
                "departments-TOTAL_FORMS": "0",
                "departments-INITIAL_FORMS": "0",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Notification.objects.filter(
                recipient=applicant,
                notification_type=Notification.Type.CLUB_APPLICATION_SUBMITTED,
            ).exists()
        )
