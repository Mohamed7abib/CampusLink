FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_ENV=production \
    DJANGO_DEBUG=false

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY . .

RUN addgroup --system campuslink \
    && adduser --system --ingroup campuslink campuslink \
    && mkdir -p /app/staticfiles /app/private_media \
    && chown -R campuslink:campuslink /app

USER campuslink

RUN DJANGO_SECRET_KEY=build-only-not-for-runtime \
    DJANGO_ALLOWED_HOSTS=localhost \
    DJANGO_ENV=development \
    DB_ENGINE=sqlite \
    python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["sh", "-c", "python manage.py collectstatic --clear --noinput && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 60"]
