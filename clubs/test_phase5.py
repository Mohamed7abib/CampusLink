from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Club, ClubApplication, ClubFollow, ClubNotification, ClubPost


class CommunityDiscoveryTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.student = user_model.objects.create_user(
            username="phase5-student",
            email="phase5-student@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
        )
        self.teacher = user_model.objects.create_user(
            username="phase5-teacher",
            email="phase5-teacher@example.com",
            password="UserPassphrase!2026",
            role="TEACHER",
        )
        self.clubs = []
        for index in range(11):
            applicant = user_model.objects.create_user(
                username=f"phase5-applicant-{index}",
                email=f"phase5-applicant-{index}@example.com",
                password="UserPassphrase!2026",
            )
            application = ClubApplication.objects.create(
                name=f"Community Club {index}",
                category="Technology" if index % 2 else "Culture",
                description=f"Community description {index}",
                official_email=f"community-club-{index}@example.com",
                president_name="President",
                president_email=applicant.email,
                submitted_by=applicant,
                status=ClubApplication.Status.APPROVED,
            )
            self.clubs.append(
                Club.objects.create(
                    application=application,
                    name=application.name,
                    category=application.category,
                    description=application.description,
                    official_email=application.official_email,
                    president_name=application.president_name,
                    president_email=application.president_email,
                )
            )

    def test_student_can_follow_and_unfollow_club(self):
        self.client.force_login(self.student)
        url = reverse("clubs:toggle_follow", args=[self.clubs[0].slug])

        response = self.client.post(url)
        self.assertRedirects(
            response,
            reverse("clubs:club_detail", args=[self.clubs[0].slug]),
        )
        self.assertTrue(
            ClubFollow.objects.filter(
                user=self.student,
                club=self.clubs[0],
            ).exists()
        )

        self.client.post(url)
        self.assertFalse(
            ClubFollow.objects.filter(
                user=self.student,
                club=self.clubs[0],
            ).exists()
        )

    def test_follow_is_unique_and_role_restricted(self):
        ClubFollow.objects.create(user=self.student, club=self.clubs[0])
        self.client.force_login(self.student)
        response = self.client.post(
            reverse("clubs:toggle_follow", args=[self.clubs[0].slug]),
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            ClubFollow.objects.filter(
                user=self.student,
                club=self.clubs[0],
            ).count(),
            0,
        )

        self.client.force_login(self.teacher)
        response = self.client.post(
            reverse("clubs:toggle_follow", args=[self.clubs[0].slug]),
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            ClubFollow.objects.filter(
                user=self.teacher,
                club=self.clubs[0],
            ).exists()
        )

    def test_ajax_follow_returns_json(self):
        self.client.force_login(self.student)
        response = self.client.post(
            reverse("clubs:toggle_follow", args=[self.clubs[0].slug]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["following"], True)

    def test_discovery_search_filter_sort_and_pagination(self):
        response = self.client.get(
            reverse("clubs:discover_clubs"),
            {"q": "Community Club 1", "category": "Technology", "sort": "popular"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Community Club 1")
        self.assertNotContains(response, "Community Club 0")

        response = self.client.get(
            reverse("clubs:discover_clubs"),
            {"page": 2},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].paginator.num_pages, 2)

    def test_feed_only_shows_posts_from_followed_active_clubs(self):
        ClubFollow.objects.create(user=self.student, club=self.clubs[0])
        ClubPost.objects.create(club=self.clubs[0], content="Visible update")
        ClubPost.objects.create(club=self.clubs[1], content="Private to another club")
        self.clubs[2].is_active = False
        self.clubs[2].save(update_fields=["is_active"])
        ClubFollow.objects.create(user=self.student, club=self.clubs[2])
        ClubPost.objects.create(club=self.clubs[2], content="Inactive update")

        self.client.force_login(self.student)
        response = self.client.get(reverse("clubs:feed"))
        self.assertContains(response, "Visible update")
        self.assertNotContains(response, "Private to another club")
        self.assertNotContains(response, "Inactive update")

    def test_followed_club_post_creates_one_notification(self):
        ClubFollow.objects.create(user=self.student, club=self.clubs[0])
        club_account = get_user_model().objects.create_user(
            username="phase5-club-account",
            email="phase5-club-account@example.com",
            password="ClubPassphrase!2026",
            role="CLUB",
        )
        self.clubs[0].account = club_account
        self.clubs[0].save(update_fields=["account"])
        self.client.force_login(
            club_account
        )
        response = self.client.post(
            reverse("clubs:create_post"),
            {"content": "Important announcement"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            ClubNotification.objects.filter(
                club=self.clubs[0],
                message="Important announcement",
            ).count(),
            1,
        )

    def test_recommendations_exclude_followed_clubs(self):
        ClubFollow.objects.create(user=self.student, club=self.clubs[0])
        self.client.force_login(self.student)
        response = self.client.get(reverse("home"))
        recommended_names = [
            club.name for club in response.context["recommended_clubs"]
        ]
        self.assertNotIn(self.clubs[0].name, recommended_names)
        self.assertIn(self.clubs[1].name, recommended_names)
