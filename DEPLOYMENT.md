# CampusLink deployment guide

This guide prepares CampusLink for deployment but does not deploy it. Do not
run production commands until the environment, backups, and rollback plan have
been reviewed.

## 1. Architecture

Recommended production layout:

```text
HTTPS reverse proxy (Nginx or hosting provider)
        |
        +-- /static/ -> collected STATIC_ROOT
        +-- everything else -> Gunicorn -> Django WSGI
                                      |
                                      +-- PostgreSQL
                                      +-- private media storage
```

Terminate TLS at the reverse proxy. Proxy `X-Forwarded-Proto: https` only when
the proxy is trusted, then set `USE_X_FORWARDED_PROTO=true`. Never configure
the proxy to serve `PRIVATE_MEDIA_ROOT` or the general media directory. Private
sponsorship documents are returned only by the authenticated Django endpoint.

Minimum production requirements:

- Linux host or managed container runtime
- Python 3.10 compatible runtime (the CI baseline)
- PostgreSQL 13+ and a private persistent media volume
- HTTPS certificate and a DNS name
- Reverse proxy/load balancer with health-check support
- A scheduled backup destination separate from the application host

## 2. Dependencies and installation

The direct runtime dependencies are pinned in
[requirements.txt](requirements.txt): Django, Pillow, Gunicorn, and the
PostgreSQL driver. Install them in a virtual environment:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

For Windows local development:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env.local
python manage.py migrate
python manage.py runserver
```

## 3. Environment variables

Copy `.env.example` to a deployment-only file that is never committed. Set:

- `DJANGO_ENV=production`
- `DJANGO_SECRET_KEY` to a long random secret
- `DJANGO_DEBUG=false`
- `DJANGO_ALLOWED_HOSTS` to comma-separated hostnames
- `CSRF_TRUSTED_ORIGINS` to comma-separated `https://` origins
- `DATABASE_URL=postgresql://user:password@host:5432/database`, or
  `DB_ENGINE=postgresql` with the `POSTGRES_*` variables
- `DB_CONN_MAX_AGE` according to the database connection budget
- `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,
  `EMAIL_USE_TLS`, and `DEFAULT_FROM_EMAIL`, or the existing Resend/Microsoft
  integration variables
- `PRIVATE_MEDIA_ROOT` to a persistent path not served by the web server

In production, explicitly set `SECURE_SSL_REDIRECT=true`,
`SESSION_COOKIE_SECURE=true`, `CSRF_COOKIE_SECURE=true`, and
`SECURE_HSTS_SECONDS=31536000` after HTTPS is confirmed. Set
`SECURE_HSTS_INCLUDE_SUBDOMAINS` and `SECURE_HSTS_PRELOAD` only when every
subdomain is HTTPS-ready. Enable `SECURE_CSP_ENABLED` after reviewing the
current CDN and inline-script policy.

The settings module fails closed in production when the secret, hosts, or
PostgreSQL configuration is missing. It never logs secret values.

## 4. PostgreSQL setup and migrations

Create a database and role using the provider's control plane or `psql`.
Restrict PostgreSQL to the application network; do not publish port 5432 to
the public internet. Set `DATABASE_URL` or the equivalent `POSTGRES_*`
variables, then validate:

```bash
python manage.py check --deploy
python manage.py migrate --plan
python manage.py migrate
python manage.py createsuperuser
```

Review the migration plan before applying it. Never run `makemigrations` in a
production startup command and never delete or reset the production database.

## 5. Static files and media

Collect static files during release preparation:

```bash
python manage.py collectstatic --noinput
```

Serve `STATIC_ROOT` through the reverse proxy or a managed static store. Keep
`MEDIA_ROOT` and `PRIVATE_MEDIA_ROOT` on persistent storage. Back up both
uploaded-content locations. Do not serve private media as a static or public
URL. The application stores supporting documents under private storage and
checks the club or organization owner before download.

## 6. Application server and reverse proxy

Run Gunicorn with the WSGI application:

```bash
gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3 --timeout 60
```

Use a process manager (systemd, Supervisor, or the hosting platform) to
restart failed workers. Configure the reverse proxy to:

1. Redirect HTTP to HTTPS.
2. Serve `/static/` from `STATIC_ROOT`.
3. Proxy `/health/` and application routes to Gunicorn.
4. Forward the original host and HTTPS protocol.
5. Set request size/time limits appropriate for the upload forms.
6. Never expose `/private_media/`, `/media/`, PostgreSQL, or Gunicorn directly
   to the public internet.

## 7. Docker workflow

[Dockerfile](Dockerfile) runs as a non-root user and collects static files at
image build time using a disposable build-only key. At each web-container
start it also runs `collectstatic --clear` before Gunicorn, so stale files
cannot remain in the persistent static volume. It does not contain runtime
secrets. [docker-compose.yml](docker-compose.yml) provides a PostgreSQL service
with a persistent volume, a private database network, and health checks.
Compose deliberately clears `DATABASE_URL` for the web service and sets
`POSTGRES_HOST=db`, so Django uses the same `POSTGRES_DB`, `POSTGRES_USER`, and
`POSTGRES_PASSWORD` values that initialize the PostgreSQL container. Do not
provide a separate `DATABASE_URL` for this Compose topology.

Create `.env.production` locally or in the deployment secret store, then pass
it to Compose for interpolation and service configuration:

```bash
docker compose --env-file .env.production build
docker compose --env-file .env.production up -d db
docker compose --env-file .env.production run --rm web python manage.py migrate --plan
docker compose --env-file .env.production run --rm web python manage.py migrate
docker compose --env-file .env.production up -d web
```

Migrations are explicit and are not run automatically by the web container.
The Compose database has no public port mapping. The static volume is named
`campuslink_staticfiles`; an external Nginx container must mount that volume
read-only at its `/static/` document root, for example:

```bash
docker run --rm \
  --mount source=campuslink_staticfiles,target=/usr/share/nginx/html,readonly \
  nginx:stable-alpine
```

Configure the reverse proxy's `/static/` location to use that document root,
and proxy application routes to `web:8000` on the private Docker network. For
a host-managed reverse proxy instead of a container, run the application
outside this Compose static-volume topology and point the proxy directly at
`STATIC_ROOT`. Never expose the PostgreSQL or private-media volumes.

The pinned dependency audit found Django 5.2.19 is the current Django 5.2
release. Pillow 9.0.1 and psycopg2-binary 2.9.3 were outdated; they are
updated to Pillow 12.3.0 and psycopg2-binary 2.9.9. The latter is the newest
release with a compatible Python 3.10 win32 wheel for the supported Windows
development environment; newer releases require a source build there. Both
are compatible with the Python 3.10 image. Gunicorn remains at 23.0.0 because
no required security or compatibility change was established for this
targeted audit.

## 8. Email

Use a transactional provider in production. Configure either the existing
Resend/Microsoft integration or SMTP variables, then send a controlled test
message from a maintenance shell. Do not put credentials in the repository or
in container images. Keep console email only for local development.

## 9. Health checks and monitoring

`GET /health/` performs `SELECT 1` and returns:

```json
{"status": "ok"}
```

Database failures return HTTP 503 with `{"status": "unhealthy"}` and details
only in server logs. Monitor response status, latency, Gunicorn worker health,
database connections, disk space, backup age, and email delivery. The
`campuslink` and `django.request` loggers emit safe operational diagnostics.

## 10. Backups and recovery

Recommended baseline:

- Daily encrypted PostgreSQL logical backups with a 30-day retention window.
- Weekly tested restore to an isolated database.
- Continuous or daily provider snapshots where available.
- Versioned, encrypted backups of `MEDIA_ROOT` and `PRIVATE_MEDIA_ROOT`.
- At least one backup copy in a separate account/region.

Example backup:

```bash
pg_dump --format=custom --file=campuslink-$(date +%F).dump "$DATABASE_URL"
```

Example restore to a new isolated database:

```bash
createdb campuslink_restore
pg_restore --clean --if-exists --dbname=campuslink_restore campuslink-YYYY-MM-DD.dump
```

Never restore over the active database automatically. Verify migrations,
application health, user login, private document authorization, and media
integrity before any controlled cutover.

## 11. Updates and rollback

For each release:

1. Review the diff and dependency changes.
2. Run CI and `python manage.py check --deploy`.
3. Build an immutable application image or release artifact.
4. Back up PostgreSQL and media.
5. Review and apply the migration plan.
6. Collect static files.
7. Roll out the new Gunicorn/container version.
8. Check `/health/` and smoke-test authentication, uploads, and private files.

To roll back, restore the previous application image and static artifact. Do
not automatically reverse migrations; follow a reviewed forward migration or
restore an isolated database backup after an explicit incident decision.

## 12. CI/CD

`.github/workflows/ci.yml` installs the pinned dependencies and runs Django
checks, migration consistency, the complete test suite, and `collectstatic`.
It does not deploy, access production secrets, or run production migrations.
Deployment remains a separately reviewed operation.
