# CampusLink

CampusLink is a Django platform for the ISET RadÃ¨s university community:
**Connect. Discover. Participate.**

## Stack

- Python and Django
- Django templates, Bootstrap 5, and JavaScript
- SQLite for local development
- PostgreSQL for deployment

## Local setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env.local
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The local server is available at `http://127.0.0.1:8000/`.

## Configuration

`.env.local` is ignored by Git. Use `.env.example` as the template for Django,
database, security, and email settings. SQLite remains the default so a new
developer can run the project without PostgreSQL credentials.

## Verification

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

## Architecture

- `accounts`: users, registration, and authentication
- `clubs`: applications, official clubs, posts, and discovery
- `memberships`: club membership requests
- `notifications`: unified user notifications and notification center
- `events`: event publishing, discovery, registration, waitlists, and attendance
- `organizations`: sponsor and partner profiles, sponsorship opportunities,
  applications, and partnership requests
- `communications`: participant-scoped internal conversations, messages,
  reports, and read tracking
- `discovery`: unified search and transparent recommendations
- `analytics`: role-scoped dashboards, charts, and CSV reporting
- `moderation`: staff administration, content reports, account actions, and
  immutable administrative audit records
- `core`: shared landing page and project-level templates
- `config`: Django settings and URL routing

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for completed phases, known gaps,
security findings, and the next implementation steps.

See [DEPLOYMENT.md](DEPLOYMENT.md) for production architecture, PostgreSQL,
Docker, reverse proxy, backups, rollback, and Windows testing instructions.

## Authentication

Users can register, sign in with an email or username, verify their email,
reset a forgotten password, and edit their profile. Club accounts remain
approval-based and cannot be created through public user registration.
Local email delivery uses Django's console backend unless an email provider is
configured in `.env.local`.

## Notifications

Authenticated users can open the protected notification center at
`/notifications/`. It provides all, unread, and read views, pagination,
individual and bulk read actions, and links to relevant application,
membership, club, or announcement pages. The responsive navbar includes a
recent-notification dropdown and an unread count.

The canonical `notifications.Notification` model stores the recipient,
notification type, title, message, optional internal URL, read state, and
creation timestamp. Notifications are generated for club application
submission and review, membership submission and review, department
assignment, and announcements from followed clubs. Existing Phase 4-6
notification records remain available for compatibility with their existing
dashboard and regression tests; new notification-center behavior uses the
canonical model.

## Events

Students can discover published events at `/events/`, filter them by period,
club, category, dates, and search text, and view details at
`/events/<event-id>/`. Students register at event detail pages and manage
their history at `/events/my-registrations/`. Capacity is enforced
transactionally; full events use a FIFO waitlist when enabled.

Club accounts manage their own events at `/events/manage/`. They can save
drafts, publish or cancel events, edit event details, validate banner uploads,
review participants, mark attendance, and export a private CSV participant
list. Attendance tokens are random, stored hashed, expire after 24 hours, and
contain no participant information.

Event registration, cancellation, waitlist promotion, event cancellation, and
date/location changes use the existing unified notification service.
Run `python manage.py send_event_reminders` from a scheduler to send
idempotent in-app reminders for registered students whose events start within
24 hours.

## Sponsors and partners

Sponsor and partner accounts manage their organization profile at
`/organizations/dashboard/`. Sponsor accounts can create draft sponsorship
opportunities, publish or close them, and review club applications.
Opportunities are discoverable at `/organizations/`, while club accounts can
submit and withdraw applications at `/organizations/applications/`.

Clubs and eligible organizations can send partnership proposals to an
organization. Sent and received requests are separated at
`/organizations/partnerships/`; only the intended receiving organization can
accept or reject a pending request. Organization logos and application
documents are size- and extension-validated, and all private objects use
owner-scoped queries.

## Internal communication

Authenticated users can open the inbox at `/messages/`. Students can start
private conversations with active club accounts, and club accounts can contact
approved sponsor or partner organizations. Club leaders and organization
owners can reply only inside conversations where they are participants.
Conversation history is paginated, searchable by participant, and protected
with object-level authorization.

Messages are limited to 5,000 characters, can be edited or soft-deleted by
their sender for the configured `MESSAGE_EDIT_WINDOW_MINUTES` (15 minutes by
default), and can be reported without removing audit history. Recipients
receive a canonical Phase 7 notification for each new message; senders are
never notified about their own messages.

## Club management

Club applications are submitted through `/clubs/apply/` and tracked at
`/clubs/my-applications/`. Staff administrators review applications in Django
admin. Approval runs transactionally, creates the official club once, copies
departments and bureau members, records review history, creates a notification,
and sends the account activation email. Uploaded logo and cover images are
restricted to common image extensions and 5 MB per file.

## Community discovery

Students can browse active clubs at `/clubs/discover/`, search by name or
description, filter by category, sort by popularity, and follow/unfollow clubs.
The student home page shows followed clubs, transparent popularity-based
recommendations, applications, and followed-club notifications. The feed at
`/clubs/feed/` only exposes posts from active clubs the current student follows.

## Membership management

Students request membership at `/memberships/join/<club-slug>/` and track
requests at `/memberships/my-memberships/`. Club representatives manage only
their own requests at `/memberships/manage/<club-slug>/requests/`. Requests
record department selection, review metadata, status history, and
student/club notifications. Approvals validate that departments belong to the
managed club.

## Advanced search and recommendations

The unified search page is available at `/search/`. It searches active clubs,
authorized events, public organization profiles, open sponsorship opportunities,
and (for participants only) partnership requests. Results support content-type
and category filters, event/opportunity date ranges, relevance/newest/popularity
sorting, a clear action, and pagination that preserves the active query.

Search is implemented in `discovery/services.py` with Django ORM querysets,
`Q` conditions, `select_related`, annotations, and duplicate-safe visibility
filters. PostgreSQL uses `SearchVector`/`SearchRank`; SQLite uses compatible
`icontains` conditions. No migrations or new indexes were required because the
existing lifecycle indexes cover the date/status filters.

Authenticated users also receive deterministic rule-based recommendations on
the search page. Category matches from follows, approved memberships, and
event registrations add five points; followed-club events add four points;
upcoming events receive a base two points; and open opportunities receive a
category match score. Recommendations exclude owned clubs/organizations,
inaccessible or inactive content, and registered or waitlisted events. Each
result includes a plain-language reason, and users without activity receive
new/popular fallback results. No sensitive attributes or machine learning are
used.

Private partnership requests are only searchable by their requesting club,
requesting organization, or receiving organization. Draft/closed opportunities,
inactive clubs, unpublished events, private messages, applications, and review
notes are never included in unified search.

## Analytics and reporting

Authenticated users can open `/analytics/` for a role-specific dashboard.
Staff users receive platform-wide metrics; club leaders receive analytics for
their own club; sponsor and partner owners receive organization analytics; and
students receive private personal insights. Metrics use real database data and
identify whether values are all-time, current, or scoped to the selected
reporting period.

Supported periods are last 7 days, last 30 days, last 90 days, current year,
and validated custom date ranges. Dashboards include responsive Chart.js
visualizations plus accessible data tables and empty states. CSV exports are
available only for authorized reports: platform user statistics, club
membership/event/sponsorship/partnership reports, and organization
sponsorship/partnership reports. Exports omit passwords, tokens, private notes,
and unnecessary personal details, and protect spreadsheet formula values.

Platform analytics are staff-only. Club analytics and exports are restricted
to the authenticated club account. Organization analytics and exports are
restricted to the owning sponsor or partner account. Student analytics expose
only the current user's follows, memberships, registrations, attendance, and
eligible applications. Analytics use database aggregation and existing
status/date indexes; private results are not globally cached.

## Administration and moderation

Staff users can open `/administration/` for the protected administration
overview, paginated user management, moderation queue, and audit log.
Superusers alone can change roles; ordinary staff cannot modify privileged
fields or superuser accounts. Account deactivation, suspension, restoration,
and role changes require POST requests, confirmation, and an audit record.

Authenticated users can report public clubs, events, organizations,
sponsorship opportunities, and club posts at the corresponding report URL.
Reports use the statuses Pending, Under review, Resolved, and Dismissed, with
Spam, Inappropriate content, Impersonation, Misleading information, and Other
reasons. Moderators can assign, dismiss, resolve, hide, and restore supported
content. Hiding is a reversible `is_hidden` state rather than destructive
deletion, and affected owners receive a notification without reporter
identity or internal moderation notes.

Public discovery, detail pages, feeds, recommendations, and opportunity
listings exclude hidden content. Private messages remain in their existing
participant-scoped reporting workflow and are not exposed to public
moderation. Phase 13 adds moderation migrations for reports, actions,
suspensions, audit records, hidden content flags, and notification types.

## Security and production configuration

`DJANGO_ENV=production` requires an externally supplied
`DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`; it defaults `DEBUG` to false,
enables secure session and CSRF cookies, HTTPS redirects, HSTS, content-type
sniffing protection, `X-Frame-Options: DENY`, and a same-origin referrer
policy. Set `USE_X_FORWARDED_PROTO=true` only when a trusted HTTPS reverse
proxy sets `X-Forwarded-Proto`. Set `CSRF_TRUSTED_ORIGINS` to the complete
HTTPS origins used by the deployment.

Development remains functional with `DJANGO_ENV=development`,
`DJANGO_DEBUG=true`, and local hosts. The fallback development key is
process-local and must never be used for production. `SECURE_CSP_ENABLED`
enables an opt-in CSP compatible with the current Bootstrap and Chart.js CDN
assets; it still permits inline scripts required by legacy templates and
should be tightened when those scripts are moved to static files.

The health endpoint is `/health/` and performs a lightweight database probe,
returning JSON `{"status": "ok"}` or HTTP 503 without exposing diagnostics.
Custom 400, 403, 404, and 500 pages avoid tracebacks and secrets in user
responses. Application and request errors are logged through the `campuslink`
logger without passwords, tokens, or private message bodies.

Uploaded images are size-limited and signature-validated with Pillow.
Supporting documents are stored beneath `PRIVATE_MEDIA_ROOT` and can only be
downloaded through the authenticated owner/organization-authorized endpoint
`/organizations/applications/<id>/document/`. Django serves media only in
development; production deployments must not expose `PRIVATE_MEDIA_ROOT`.

The repository does not currently contain a dependency manifest. The audited
runtime includes Django 5.2.19, Pillow 9.0.1, and psycopg2 2.9.3; these
versions should be reviewed and pinned in deployment-specific dependency
management, with security updates applied without unplanned major upgrades.
Direct runtime dependencies are now recorded in
[requirements.txt](requirements.txt); review the pinned versions before each
production release.
