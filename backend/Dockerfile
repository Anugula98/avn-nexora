FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

COPY . .

RUN DJANGO_SETTINGS_MODULE=config.settings.development python manage.py collectstatic --noinput

RUN addgroup --system app && adduser --system --ingroup app app && \
    chown -R app:app /app
USER app

EXPOSE 8000

CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py seed_storefront --publish && ALLOW_DEMO_SEED=True python manage.py seed_printing_options && (if [ -n \"$DJANGO_SUPERUSER_EMAIL\" ] && [ -n \"$DJANGO_SUPERUSER_PASSWORD\" ]; then python manage.py shell -c \"import os; from django.contrib.auth import get_user_model; U = get_user_model(); u, _ = U.objects.get_or_create(email=os.environ['DJANGO_SUPERUSER_EMAIL']); u.full_name = os.environ.get('DJANGO_SUPERUSER_NAME', 'admin'); u.is_staff = True; u.is_superuser = True; u.is_email_verified = True; u.set_password(os.environ['DJANGO_SUPERUSER_PASSWORD']); u.save()\"; fi) && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 3"]
