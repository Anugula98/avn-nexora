FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# upgrade: take Debian security fixes newer than the base image (F4 image scan).
# No compiler: every dependency has a ready-made wheel (psycopg[binary] brings its own libpq). The
# compiler's packages were most of the open HIGH findings.
RUN apt-get update && apt-get upgrade -y && \
    apt-get install -y --no-install-recommends fonts-dejavu-core && \
    rm -rf /var/lib/apt/lists/*

COPY pyproject.toml requirements.lock ./
# pip, setuptools: not used at run time. pip bundles part of setuptools 70.3.0, which the image scan
# reports as CVE-2025-47273.
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -c requirements.lock . && \
    pip uninstall -y setuptools wheel pip

COPY . .

RUN DJANGO_SETTINGS_MODULE=config.settings.development python manage.py collectstatic --noinput

RUN addgroup --system app && adduser --system --ingroup app app && \
    chown -R app:app /app
USER app

EXPOSE 8000

CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 3 --timeout 300"]
