# CampusLink Project Status

## Completed phases

### Phase 1 - Project audit

- Audited the existing `accounts`, `clubs`, `memberships`, `core`, and `config` applications.
- Confirmed the custom `accounts.User` model and existing migrations.
- Confirmed the local SQLite database is initialized.
- Confirmed the baseline Django check and test suite pass.

### Phase 2 - Core configuration

- Added environment-driven secret, debug, host, and security settings.
- Added optional PostgreSQL configuration while preserving SQLite for local development.
- Added static and media root/URL configuration.
- Added foundational user profile and verification metadata.
- Added `.env.example` without credentials.

### Phase 3 - Authentication foundation

- Added email verification tokens and verification flow.
- Added password reset request, confirmation, and completion flows using Django's built-in views.
- Added authenticated profile editing without exposing role or administrative fields.
- Added email-change re-verification.
- Added verification and password-reset templates with consistent Bootstrap styling.
- Added regression tests for verification, password reset privacy, profile authorization, and registration email delivery.

### Phase 4 - Club management and administrative authorization

- Added application objectives, activities, logo, and cover-image uploads.
- Added file extension, MIME type, and 5 MB upload validation.
- Added applicant application tracking with status and review history.
- Added immutable administrative review history.
- Protected approval, rejection, and change requests against unauthorized reviewers and self-approval.
- Added transactional official-club creation with copied application media and content.
- Added approval notifications and dashboard metrics.
- Added dynamic department leader, member, and active/inactive fields.
- Added focused security and duplicate-creation regression tests.

### Phase 5 - Community, discovery, and follows

- Added the unique student-to-club `ClubFollow` relationship.
- Added student-only follow/unfollow actions with CSRF-protected POST handling and AJAX JSON responses.
- Added efficient discovery annotations for followers and approved members.
- Added keyword search, category filters, alphabetical/popularity sorting, and pagination.
- Added followed-club community feed with active/public visibility filtering.
- Added transparent recommendations based on popularity and membership counts.
- Added student dashboard sections for followed clubs, recommendations, applications, and notifications.
- Added followed-club announcement notifications when club posts are published.

### Phase 6 - Membership management

- Extended `MembershipRequest` with `LEFT`, review metadata, and administrative notes.
- Added `MembershipHistory` for status and department assignment history.
- Added recipient `MembershipNotification` records with duplicate protection.
- Added student membership tracking and notification UI.
- Added club request search and status/department filters.
- Added transactional approve/reject workflows with owner authorization.
- Added cross-club department assignment protection.
- Added member-by-department and recent activity dashboard metrics.
- Added focused membership security, notification, and statistics tests.

## Current phase

Phase 6 is complete. Phase 7 (recruitment and events) is next.

## Implemented features

- Custom user model with role, phone, profile URL, university ID, verification, and timestamps.
- Registration and login with account-type validation.
- Email verification, password reset, and authenticated profile editing.
- Club applications, tracking, review history, upload validation, approval authorization, and official club dashboards.
- Club discovery, follows, recommendations, personalized feed, and student dashboard community data.
- Membership requests, review history, department assignment, notifications, and club membership metrics.
- Club applications, approval flow, club profiles, posts, comments, and likes.
- Membership request and review workflow.
- Bootstrap shared base template and public club discovery.

## Remaining tasks

- Build recruitment, events, user notifications, organizations, and advanced dashboards.
- Add upload validation and complete responsive UI polish.
- Add PostgreSQL dependency and deployment configuration when PostgreSQL is selected.

## Known issues

- The project currently uses SQLite by default and has no dependency manifest yet.
- Profile pictures are currently represented by a URL; validated uploads remain planned.
- The legacy `CLUB` user role remains for compatibility, but public registration excludes it.
- The current notification model is club-scoped; user-wide notifications and preferences are planned for the notifications phase.
- Approved members who leave are retained in status history while the legacy request record is removed to preserve existing re-application behavior.

## Configuration requirements

1. Copy `.env.example` to `.env.local`.
2. Set a unique `DJANGO_SECRET_KEY` outside local development.
3. Set `DB_ENGINE=postgresql` and the `POSTGRES_*` values for PostgreSQL deployments.
4. Configure the email provider variables documented in `RESEND_EMAIL_SETUP.md` when email delivery is needed.

## Next development steps

1. Build recruitment and event management.
2. Build user notifications, preferences, and organization profiles.
3. Add advanced member management and analytics.
