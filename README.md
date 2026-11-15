# CampusLink

CampusLink is a Django platform for the ISET Radès university community:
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
python manage.py test
```

## Architecture

- `accounts`: users, registration, and authentication
- `clubs`: applications, official clubs, posts, and discovery
- `memberships`: club membership requests
- `core`: shared landing page and project-level templates
- `config`: Django settings and URL routing

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for completed phases, known gaps,
and the next implementation steps.

## Authentication

Users can register, sign in with an email or username, verify their email,
reset a forgotten password, and edit their profile. Club accounts remain
approval-based and cannot be created through public user registration.
Local email delivery uses Django's console backend unless an email provider is
configured in `.env.local`.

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
