from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Notification",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "notification_type",
                    models.CharField(
                        choices=[
                            (
                                "CLUB_APPLICATION_SUBMITTED",
                                "Club application submitted",
                            ),
                            (
                                "CLUB_APPLICATION_APPROVED",
                                "Club application approved",
                            ),
                            (
                                "CLUB_APPLICATION_REJECTED",
                                "Club application rejected",
                            ),
                            (
                                "CLUB_APPLICATION_CHANGES_REQUESTED",
                                "Club application changes requested",
                            ),
                            (
                                "MEMBERSHIP_REQUEST_SUBMITTED",
                                "Membership request submitted",
                            ),
                            ("MEMBERSHIP_APPROVED", "Membership approved"),
                            ("MEMBERSHIP_REJECTED", "Membership rejected"),
                            ("DEPARTMENT_ASSIGNED", "Department assigned"),
                            ("CLUB_ANNOUNCEMENT", "Club announcement"),
                        ],
                        max_length=50,
                    ),
                ),
                ("title", models.CharField(max_length=200)),
                ("message", models.TextField()),
                ("related_url", models.URLField(blank=True, max_length=500)),
                ("is_read", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "recipient",
                    models.ForeignKey(
                        on_delete=models.deletion.CASCADE,
                        related_name="notifications",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex(
            model_name="notification",
            index=models.Index(
                fields=["recipient", "is_read", "-created_at"],
                name="notificatio_recipie_684eac_idx",
            ),
        ),
        migrations.AddIndex(
            model_name="notification",
            index=models.Index(
                fields=["recipient", "-created_at"],
                name="notificatio_recipie_a972ce_idx",
            ),
        ),
    ]
