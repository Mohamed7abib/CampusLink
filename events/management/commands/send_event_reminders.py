from django.core.management.base import BaseCommand

from events.services import notify_upcoming_event_reminders


class Command(BaseCommand):
    help = "Send idempotent in-app reminders for events starting within 24 hours."

    def handle(self, *args, **options):
        sent_count = notify_upcoming_event_reminders()
        self.stdout.write(
            self.style.SUCCESS(f"Sent {sent_count} event reminder(s).")
        )
