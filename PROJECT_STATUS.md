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

### Phase 7 - Unified notifications

- Added the canonical recipient-scoped `notifications.Notification` model.
- Added notification services for application, membership, department, and
  followed-club announcement events.
- Added the protected `/notifications/` center with filters, pagination,
  individual read actions, bulk read actions, and relevant links.
- Added responsive navbar notification dropdown and accurate unread count.
- Added user-isolation and workflow integration tests.
- Preserved legacy Phase 4-6 notification records for compatibility while
  routing new center and navbar behavior through the canonical model.

### Phase 8 - Events management and registration

- Added club-owned event drafts, publishing, cancellation, editing, deletion,
  visibility, capacity, deadlines, and validated banner uploads.
- Added public, follower, and member event discovery with search, filters,
  period views, sorting, and pagination.
- Added transactional student registration, duplicate protection, capacity
  checks, FIFO waitlists, cancellation, and automatic promotion.
- Added organizer participant management, attendance statistics, private CSV
  export, and expiring hashed attendance tokens.
- Integrated event registration, cancellation, update, cancellation, and
  waitlist promotion notifications with the Phase 7 service.
- Added student and club dashboard event summaries and focused regression
  tests.

### Phase 9 - Sponsors and partners portal

- Added role-matched sponsor and partner organization profiles with validated
  logos, public profile pages, contact details, social links, verification
  metadata, and completion indicators.
- Added sponsor-owned sponsorship opportunities with draft, published, and
  closed lifecycle states, deadline validation, search, filtering, detail
  pages, pagination, and ownership checks.
- Added club sponsorship applications with duplicate prevention, deadline and
  file validation, withdrawal, sponsor review, status transitions, private
  application pages, and unified notifications.
- Added role-protected partnership requests for clubs and organizations with
  separate sent/received views, recipient-only decisions, cancellation, date
  validation, and decision notifications.
- Added sponsor, partner, and club dashboard summaries and navigation links.
- Added seven focused Phase 9 tests; the complete suite passes with 83 tests.

### Phase 10 - Internal communication

- Added participant-scoped one-to-one conversations with message history,
  inbox search, pagination, unread counts, and explicit read actions.
- Added student-to-club and club-to-organization contact workflows using
  existing club ownership and Phase 9 organization ownership rules.
- Added message length validation, sender-only short-window edits and
  soft-deletion, plus participant-only abuse reports.
- Integrated new-message notifications with the canonical Phase 7
  notification model without notifying senders.
- Added responsive inbox, conversation, composer, reporting, and empty-state
  templates with CSRF-protected POST actions.
- Added focused communication authorization, pagination, validation, report,
  read-state, and notification tests.

### Phase 11 - Advanced search and recommendations

- Added the unified `/search/` experience for clubs, authorized events,
  organizations, open sponsorship opportunities, and participant-visible
  partnership requests.
- Added normalized keyword search, content-type/category/date filters,
  relevance/newest/popularity sorting, responsive Bootstrap filters, clear and
  empty states, accessible labels, and pagination with preserved parameters.
- Added PostgreSQL full-text ranking with an SQLite-compatible ORM fallback,
  queryset visibility enforcement, related-object loading, and duplicate-safe
  event filtering.
- Added a dedicated rule-based recommendation service using followed clubs,
  approved memberships, event registrations, category matches, freshness, and
  popularity fallbacks. Recommendations include reasons and exclude owned,
  inaccessible, inactive, unpublished, and already registered content.
- Added focused search privacy, filter, pagination, and recommendation tests.

### Phase 12 - Analytics and reporting

- Added the protected `/analytics/` dashboard with role-specific staff,
  club-leader, organization-owner, and student views.
- Added real platform metrics for users, activity, roles, clubs, applications,
  events, memberships, sponsorships, partnerships, and notifications.
- Added club metrics for followers, members, membership decisions, events,
  registrations, attendance, sponsorship outcomes, and recent activity.
- Added sponsor and partner metrics for opportunities, applications,
  opportunity performance, and partnership activity.
- Added private student insights for follows, memberships, registrations,
  attendance, eligible applications, and recent activity.
- Added validated 7-day, 30-day, 90-day, current-year, and custom periods.
- Added accessible Chart.js visualizations with tabular summaries and empty
  states.
- Added scoped CSV exports with formula-injection protection and no private
  notes, tokens, passwords, or unnecessary personal information.
- Added focused authorization, date validation, aggregate, empty-state, export,
  and privacy tests.

### Phase 13 - Administration and moderation

- Added the staff-only `/administration/` overview, reusing Phase 12 platform
  metrics and adding moderation queue and recent audit summaries.
- Added paginated staff user management with username/email search, role and
  account-status filters, account deactivation, timed suspension, restoration,
  and protected superuser handling.
- Added a reusable generic report workflow for clubs, events, organizations,
  sponsorship opportunities, and public club posts.
- Added Pending, Under review, Resolved, and Dismissed report states; standard
  report reasons; moderator assignment; reversible hide/restore actions; and
  owner notifications.
- Added immutable administrative audit records for account, role, report, and
  moderation actions, plus read-only Django Admin registrations.
- Added `is_hidden` visibility enforcement to public clubs, posts, events,
  organizations, opportunities, discovery, recommendations, and feeds.
- Added moderation migrations and Phase 13 Bootstrap templates for dashboard,
  users, reports, report decisions, and audit history.

Phase 13 is implemented. Calendar synchronization, richer attendance
analytics, scheduled opportunity closing reminders, graphical QR rendering,
communication rate limiting, and broader moderation of private communications
remain future work.

### Phase 14 - Security, performance, and quality assurance

- Hardened environment-aware settings: production requires a supplied secret
  and allowed hosts, defaults `DEBUG` off, and enables secure cookies, HTTPS,
  HSTS, clickjacking, MIME-sniffing, and referrer protections.
- Added documented environment variables and opt-in CSP middleware compatible
  with the current Bootstrap and Chart.js CDN assets.
- Added `/health/` with a database probe, safe custom 400/403/404/500 pages,
  and structured application/request logging.
- Stopped Django from serving media in production. Sponsorship supporting
  documents now use private storage and an owner-authorized download endpoint.
- Hardened image and document upload validation with size, extension, MIME,
  and file-signature checks.
- Added hidden-content checks to contact, follow, opportunity application,
  partnership, and dashboard paths.
- Added health, private-document authorization, and upload-security coverage.

Phase 14 hardening is complete.

### Phase 15 - Production deployment preparation

- Added pinned direct runtime dependencies in `requirements.txt`.
- Added explicit production database validation with `DATABASE_URL` support
  while preserving SQLite for local development.
- Added `.env.example` coverage for database, email, security, storage, and
  proxy settings.
- Added a non-root `Dockerfile` and Docker Compose PostgreSQL service with
  persistent volumes and health checks. Compose uses the same `POSTGRES_*`
  credentials for Django and PostgreSQL, keeps PostgreSQL private, and clears
  the persistent static volume before each web startup. Migrations remain
  explicit commands.
- Added a non-deploying GitHub Actions workflow for checks, migrations,
  tests, and static collection.
- Added [DEPLOYMENT.md](DEPLOYMENT.md) covering PostgreSQL, Gunicorn, reverse
  proxy/TLS, static/media, backups, recovery, updates, and rollback.
- Updated Pillow to 12.3.0 and psycopg2-binary to 2.9.9 after checking
  Python 3.10 compatibility; Django remains on the current 5.2.19 release.

Phase 15 prepares deployment artifacts but is not a production deployment.
Hosting, DNS, TLS certificates, secrets, database provisioning, reverse proxy
configuration, and a reviewed dependency update remain launch blockers.

## Implemented features

- Custom user model with role, phone, profile URL, university ID, verification, and timestamps.
- Registration and login with account-type validation.
- Email verification, password reset, and authenticated profile editing.
- Club applications, tracking, review history, upload validation, approval authorization, and official club dashboards.
- Club discovery, follows, recommendations, personalized feed, and student dashboard community data.
- Membership requests, review history, department assignment, notifications, and club membership metrics.
- Unified user notification center, navbar unread count, read actions, and workflow events.
- Event publishing, discovery, registration, waitlists, attendance, CSV export, and event notifications.
- Sponsor and partner organization profiles, sponsorship opportunities,
  club applications, partnership requests, dashboards, and notifications.
- Internal participant-scoped messaging, inbox search, read tracking,
  message notifications, soft deletion, and abuse reporting.
- Unified advanced search and transparent personalized recommendations.
- Role-scoped analytics dashboards, charts, reporting periods, and CSV exports.
- Staff administration dashboard, protected user management, public-content
  reporting, reversible moderation, owner notifications, and audit logging.
- Club applications, approval flow, club profiles, posts, comments, and likes.
- Membership request and review workflow.
- Bootstrap shared base template and public club discovery.

## Remaining tasks

- Build recruitment, notification preferences, and advanced dashboards.
- Add upload validation and complete responsive UI polish.
- Add communication rate limiting and advanced member analytics.

## Known issues

- SQLite remains the local default; direct deployment dependencies are recorded
  in `requirements.txt` and require regular security review.
- Profile pictures are currently represented by a URL; validated uploads remain planned.
- The legacy `CLUB` user role remains for compatibility, but public registration excludes it.
- Legacy club-scoped and membership notification tables remain for Phase 4-6 compatibility; the user-facing notification center uses the canonical user-scoped model.
- Approved members who leave are retained in status history while the legacy request record is removed to preserve existing re-application behavior.
- Search currently materializes the small cross-content result set before
  pagination; a database-native union/search index may be appropriate at much
  larger scale. Recently viewed tracking and explicit profile interests are not
  present, so recommendations use only existing follows, memberships, and
  event registrations.
- Analytics currently materializes small chart/table result sets for display;
  high-volume deployments may need time-series rollups. Chart.js is loaded
  from a CDN and requires network access in the browser.
- Moderation currently supports the public content models with an
  `is_hidden` field; private message reports remain participant-scoped and
  are intentionally not part of the public moderation queue.
- Account suspension records the administrative reason and optional end date;
  automated expiry enforcement beyond login status is not yet scheduled.
- `python manage.py check --deploy` reports warnings in development because
  the local environment intentionally uses HTTP, DEBUG, and non-secure
  cookies. Production deployments must set `DJANGO_ENV=production` and the
  documented HTTPS variables; these warnings are deployment blockers if they
  remain in production.

## Configuration requirements

1. Copy `.env.example` to `.env.local`.
2. Set a unique `DJANGO_SECRET_KEY` outside local development.
3. Set `DB_ENGINE=postgresql` and the `POSTGRES_*` values for PostgreSQL deployments.
4. Configure the email provider variables documented in `RESEND_EMAIL_SETUP.md` when email delivery is needed.

## Next development steps

1. Add calendar synchronization, graphical attendance QR rendering, and
   notification preferences.
2. Add scheduled closing-soon reminders for sponsorship opportunities.
3. Add communication rate limiting and advanced member analytics.

## Phase 12 verification

- `python manage.py check` passed.
- `python manage.py makemigrations --check --dry-run` passed; no migration was
  needed.
- `python manage.py test analytics` passed with 6 tests during implementation.
- The complete `python manage.py test` suite is the final verification command
  for this phase.

## Phase 13 verification

- `python manage.py check` passed with no issues.
- `python manage.py makemigrations --check --dry-run` passed; no changes were
  detected after the Phase 13 migrations.
- `python manage.py test moderation` passed with 4 tests.
- The final complete `python manage.py test` suite passed with 103 tests.
- `git diff --check` passed.

## Phase 14 verification

- Baseline `python manage.py check --deploy` identified six development-only
  security warnings before hardening: HSTS, HTTPS redirect, secret key,
  secure session cookie, secure CSRF cookie, and DEBUG.
- Targeted health/private-file tests passed with 9 tests.
- `python manage.py check` passed with no issues.
- `python manage.py makemigrations --check --dry-run` passed.
- `python manage.py test` passed with 105 tests.
- `git diff --check` passed.
- `python manage.py check --deploy` reports five expected warnings in the
  development environment; with explicit production variables it passed with
  no warnings.

## Phase 15 verification

- Deployment files were added without staging or deployment actions.
- `python manage.py check` passed with no issues.
- `python manage.py check --deploy` passed with explicit production
  PostgreSQL-style and HTTPS settings; local development warnings remain
  expected when those settings are not enabled.
- `python manage.py makemigrations --check --dry-run` passed with no changes.
- `python manage.py test` passed with 105 tests.
- `python manage.py collectstatic --noinput` passed; 127 files were already
  collected.
- `git diff --check` passed.
- Docker Compose uses the documented `.env.production` file for both service
  configuration and Compose invocation; no production deployment was run.
