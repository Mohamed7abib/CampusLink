
from django.contrib import admin, messages
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.html import format_html
from django.utils.http import urlsafe_base64_encode

from accounts.models import User
from .models import (
    ClubApplication,
    BureauMember,
    Department,
    Club,
    ClubBureauMember,
    ClubDepartment,
    ClubApplicationReview,
    ClubNotification,
    ClubFollow,
)
from notifications.services import notify_application_status


def _send_club_account_invitation(request, club):
    account = club.account if club.account_id else None
    if account and account.has_usable_password():
        return False

    if account is None:
        applicant_account = club.application.submitted_by
        if (
            applicant_account.role == User.Role.CLUB
            and applicant_account.email.lower() == club.official_email.lower()
            and not applicant_account.has_usable_password()
        ):
            account = applicant_account

    existing_accounts = User.objects.filter(email__iexact=club.official_email)
    if account:
        existing_accounts = existing_accounts.exclude(pk=account.pk)
    if existing_accounts.exists():
        return False

    if account is None:
        username = f"campus-club-{club.pk}"
        suffix = 1
        while User.objects.filter(username=username).exists():
            username = f"campus-club-{club.pk}-{suffix}"
            suffix += 1

        account = User.objects.create_user(
            username=username,
            email=club.official_email,
            password=None,
            role=User.Role.CLUB,
        )
        club.account = account
        club.save(update_fields=["account"])
    else:
        if account.email != club.official_email:
            account.email = club.official_email
            account.save(update_fields=["email"])
        if club.account_id is None:
            club.account = account
            club.save(update_fields=["account"])

    uid = urlsafe_base64_encode(force_bytes(account.pk))
    token = default_token_generator.make_token(account)
    setup_url = request.build_absolute_uri(
        reverse(
            "club_set_password",
            kwargs={"uidb64": uid, "token": token},
        )
    )
    sent_count = send_mail(
        subject=f"Your {club.name} CampusLink account is ready",
        message=(
            f"The application for {club.name} has been approved.\n\n"
            f"Set the club account password using this one-time link:\n"
            f"{setup_url}\n\n"
            f"Your login email is {club.official_email}."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[club.official_email],
        html_message=format_html(
            "<p>The application for <strong>{}</strong> has been approved.</p>"
            "<p>Use this button to set the club account password:</p>"
            '<p><a href="{}" style="display:inline-block;padding:12px 20px;'
            "background:#2457d6;color:#fff;text-decoration:none;"
            'border-radius:6px;">Set Club Password</a></p>',
            club.name,
            setup_url,
        ),
        fail_silently=False,
    )
    if sent_count != 1:
        raise RuntimeError(
            f"Could not send the club account invitation to {club.official_email}."
        )
    return True


def _email_uses_console_backend():
    return settings.EMAIL_BACKEND == (
        "django.core.mail.backends.console.EmailBackend"
    )


# Application inlines
class BureauMemberInline(admin.TabularInline):
    model = BureauMember
    extra = 0


class DepartmentInline(admin.TabularInline):
    model = Department
    extra = 0


class ClubApplicationReviewInline(admin.TabularInline):
    model = ClubApplicationReview
    extra = 0
    can_delete = False
    readonly_fields = ("reviewer", "previous_status", "status", "notes", "created_at")

    def has_add_permission(self, request, obj=None):
        return False


# Official club inlines
class ClubBureauMemberInline(admin.TabularInline):
    model = ClubBureauMember
    extra = 0


class ClubDepartmentInline(admin.TabularInline):
    model = ClubDepartment
    extra = 0


@admin.register(ClubApplication)
class ClubApplicationAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "category",
        "official_email",
        "status",
        "created_at",
        "reviewed_by",
    )

    list_filter = ("status", "category")
    search_fields = (
        "name",
        "official_email",
        "president_name",
        "president_email",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
        "reviewed_by",
    )

    inlines = [
        BureauMemberInline,
        DepartmentInline,
        ClubApplicationReviewInline,
    ]

    actions = [
        "approve_applications",
        "reject_applications",
        "request_changes",
    ]

    fieldsets = (
        ("Club Information", {
            "fields": (
                "name",
                "category",
                "description",
                "official_email",
                "phone",
            )
        }),
        ("President Information", {
            "fields": (
                "president_name",
                "president_email",
            )
        }),
        ("Social Media", {
            "fields": (
                "logo_url",
                "website",
                "instagram",
                "facebook",
                "linkedin",
                "objectives",
                "activities",
                "logo",
                "cover_image",
            ),
            "classes": ("collapse",),
        }),
        ("Application Review", {
            "fields": (
                "status",
                "admin_notes",
                "reviewed_by",
            )
        }),
        ("Dates", {
            "fields": (
                "created_at",
                "updated_at",
            ),
            "classes": ("collapse",),
        }),
    )

    def _record_review(self, application, request, status):
        ClubApplicationReview.objects.create(
            application=application,
            reviewer=request.user,
            previous_status=application.status,
            status=status,
            notes=application.admin_notes,
        )
        application.status = status
        application.reviewed_by = request.user
        application.save(update_fields=["status", "reviewed_by", "updated_at"])
        notify_application_status(application, status)

    def _can_review(self, application, request):
        return (
            request.user.is_superuser
            or (
                request.user.is_staff
                and request.user.has_perm("clubs.change_clubapplication")
            )
        ) and application.submitted_by_id != request.user.pk

    def save_model(self, request, obj, form, change):
        previous_status = None
        if change:
            previous_status = (
                ClubApplication.objects.only("status")
                .get(pk=obj.pk)
                .status
            )
        if (
            change
            and previous_status != obj.status
            and not self._can_review(obj, request)
        ):
            raise PermissionDenied(
                "Only an authorized administrator can review this application."
            )
        super().save_model(request, obj, form, change)
        if change and previous_status != obj.status:
            ClubApplicationReview.objects.create(
                application=obj,
                reviewer=request.user,
                previous_status=previous_status or "",
                status=obj.status,
                notes=obj.admin_notes,
            )
            notify_application_status(obj, obj.status)

    @admin.action(description="Approve selected applications")
    def approve_applications(self, request, queryset):

        approved_count = 0
        invitation_count = 0
        skipped_count = 0
        invitation_errors = []

        with transaction.atomic():

            applications = queryset.prefetch_related(
                "bureau_members",
                "departments"
            )

            for application in applications:

                if (
                    application.status != ClubApplication.Status.PENDING
                    or not self._can_review(application, request)
                ):
                    continue

                if Club.objects.filter(application=application).exists():
                    continue

                existing_account = User.objects.filter(
                    email__iexact=application.official_email
                ).first()
                applicant_is_pending_club = (
                    existing_account is not None
                    and existing_account.pk == application.submitted_by_id
                    and existing_account.role == User.Role.CLUB
                    and not existing_account.has_usable_password()
                )
                if existing_account and not applicant_is_pending_club:
                    skipped_count += 1
                    continue

                club = Club.objects.create(
                    application=application,
                    name=application.name,
                    category=application.category,
                    description=application.description,
                    official_email=application.official_email,
                    phone=application.phone,
                    president_name=application.president_name,
                    president_email=application.president_email,
                    logo_url=application.logo_url,
                    website=application.website,
                    instagram=application.instagram,
                    facebook=application.facebook,
                    linkedin=application.linkedin,
                    objectives=application.objectives,
                    activities=application.activities,
                    logo=application.logo,
                    cover_image=application.cover_image,
                )

                ClubBureauMember.objects.bulk_create([
                    ClubBureauMember(
                        club=club,
                        full_name=member.full_name,
                        role=member.role,
                        email=member.email,
                    )
                    for member in application.bureau_members.all()
                ])

                ClubDepartment.objects.bulk_create([
                    ClubDepartment(
                        club=club,
                        name=department.name,
                        description=department.description,
                    )
                    for department in application.departments.all()
                ])

                self._record_review(
                    application,
                    request,
                    ClubApplication.Status.APPROVED,
                )
                ClubNotification.objects.create(
                    club=club,
                    title="Club application approved",
                    message="Your club profile is now active and ready to manage.",
                )
                try:
                    invitation_count += _send_club_account_invitation(
                        request,
                        club,
                    )
                except (RuntimeError, ImproperlyConfigured) as error:
                    invitation_errors.append(str(error))

                approved_count += 1

        if _email_uses_console_backend():
            level = messages.WARNING
            delivery_status = (
                "Email was not delivered: the console backend only prints "
                "it in the server terminal."
            )
        elif invitation_errors:
            level = messages.WARNING
            delivery_status = (
                f"{invitation_count} invitation(s) sent; "
                f"{len(invitation_errors)} failed. "
                f"Email provider: {invitation_errors[0]}"
            )
        else:
            level = messages.SUCCESS
            delivery_status = (
                f"{invitation_count} club account invitation(s) sent."
            )
        self.message_user(
            request,
            (
                f"{approved_count} application(s) approved. "
                f"{delivery_status} {skipped_count} application(s) skipped "
                "because the club email is already used by another account."
            ),
            level,
        )

    @admin.action(description="Reject selected applications")
    def reject_applications(self, request, queryset):

        rejected_count = 0

        for application in queryset:

            if (
                application.status != ClubApplication.Status.PENDING
                or not self._can_review(application, request)
            ):
                continue

            self._record_review(application, request, ClubApplication.Status.REJECTED)

            rejected_count += 1

        self.message_user(
            request,
            f"{rejected_count} application(s) rejected.",
            messages.SUCCESS
        )

    @admin.action(description="Request changes for selected applications")
    def request_changes(self, request, queryset):

        changed_count = 0

        for application in queryset:

            if (
                application.status != ClubApplication.Status.PENDING
                or not self._can_review(application, request)
            ):
                continue

            self._record_review(
                application,
                request,
                ClubApplication.Status.CHANGES_REQUESTED,
            )

            changed_count += 1

        self.message_user(
            request,
            f"Changes requested for {changed_count} application(s).",
            messages.WARNING
        )


@admin.register(Club)
class ClubAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "category",
        "official_email",
        "is_active",
        "created_at",
    )

    list_filter = ("category", "is_active")
    search_fields = ("name", "official_email")

    readonly_fields = ("created_at",)
    actions = ("send_account_invitations",)

    inlines = [
        ClubBureauMemberInline,
        ClubDepartmentInline,
    ]

    @admin.action(description="Send club account setup invitations")
    def send_account_invitations(self, request, queryset):
        sent_count = 0
        skipped_count = 0
        invitation_errors = []
        for club in queryset:
            with transaction.atomic():
                try:
                    if _send_club_account_invitation(request, club):
                        sent_count += 1
                    else:
                        skipped_count += 1
                except (RuntimeError, ImproperlyConfigured) as error:
                    invitation_errors.append(f"{club.name}: {error}")

        if _email_uses_console_backend():
            delivery_status = (
                f"{sent_count} invitation(s) printed in the server terminal; "
                "no email was delivered."
            )
            level = messages.WARNING
        elif invitation_errors:
            delivery_status = (
                f"{sent_count} invitation(s) sent; "
                f"{len(invitation_errors)} failed. "
                f"{invitation_errors[0]}"
            )
            level = messages.WARNING
        else:
            delivery_status = (
                f"{sent_count} club account invitation(s) sent."
            )
            level = messages.SUCCESS

        self.message_user(
            request,
            (
                f"{delivery_status} {skipped_count} club(s) skipped "
                "because their account is "
                "already active or the email is already in use."
            ),
            level,
        )


@admin.register(ClubFollow)
class ClubFollowAdmin(admin.ModelAdmin):
    list_display = ("user", "club", "created_at")
    list_filter = ("club",)
    search_fields = ("user__email", "user__username", "club__name")
    readonly_fields = ("created_at",)
