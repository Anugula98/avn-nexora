import os
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlparse

import dj_database_url
from celery.schedules import crontab
from django.urls import reverse_lazy

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _load_dotenv(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


# Values set first win. .env names the Docker hosts; .env.local (not committed, not read by
# docker compose) points a backend that runs outside Docker at localhost.
_load_dotenv(BASE_DIR.parent / ".env.local")
_load_dotenv(BASE_DIR.parent / ".env")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
DEBUG = False

def allowed_hosts(environ: "os._Environ[str] | dict[str, str]") -> list[str]:
    """DJANGO_ALLOWED_HOSTS, plus the public host name Render gives the service, if any."""
    hosts = [
        host.strip()
        for host in environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
        if host.strip()
    ]
    render_host = environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if render_host and render_host not in hosts:
        hosts.append(render_host)
    return hosts


ALLOWED_HOSTS: list[str] = allowed_hosts(os.environ)


def public_api_origin(environ: "os._Environ[str] | dict[str, str]") -> str:
    """PUBLIC_API_ORIGIN, or the address Render gives this service, or "" if there is neither."""
    origin = environ.get("PUBLIC_API_ORIGIN", "").strip().rstrip("/")
    render_host = environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
    return origin or (f"https://{render_host}" if render_host else "")


# Where a browser reaches this API directly. Large 3D files are sent there, because the shop's
# server holds what it passes on in memory (launch gate L-62). Empty: through the shop.
# The shop's address must then be in CORS_ALLOWED_ORIGINS.
PUBLIC_API_ORIGIN = public_api_origin(os.environ)

INSTALLED_APPS = [
    "unfold",
    "unfold.contrib.filters",
    "unfold.contrib.forms",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.postgres",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "corsheaders",
    "drf_spectacular",
    # Wagtail CMS
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.contrib.settings",
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "wagtail.api.v2",
    "modelcluster",
    "taggit",
    # Local apps (modular monolith)
    "common.apps.CommonConfig",
    "accounts.apps.AccountsConfig",
    "audit.apps.AuditConfig",
    "events.apps.EventsConfig",
    "accounting.apps.AccountingConfig",
    "catalog.apps.CatalogConfig",
    "tax.apps.TaxConfig",
    "inventory.apps.InventoryConfig",
    "cart.apps.CartConfig",
    "orders.apps.OrdersConfig",
    "promotions.apps.PromotionsConfig",
    "checkout.apps.CheckoutConfig",
    "payments.apps.PaymentsConfig",
    "shipping.apps.ShippingConfig",
    "invoices.apps.InvoicesConfig",
    "labels.apps.LabelsConfig",
    "labelprint.apps.LabelPrintConfig",
    "returns.apps.ReturnsConfig",
    "notifications.apps.NotificationsConfig",
    "printing.apps.PrintingConfig",
    "pricing.apps.PricingConfig",
    "quotations.apps.QuotationsConfig",
    "manufacturing.apps.ManufacturingConfig",
    "b2b.apps.B2BConfig",
    "support.apps.SupportConfig",
    "reviews.apps.ReviewsConfig",
    "cms.apps.CmsConfig",
    "editorial.apps.EditorialConfig",
    "banners",
    "media_master.apps.MediaMasterConfig",
]

MIDDLEWARE = [
    "common.middleware.ServerErrorCountMiddleware",  # first: it must see every answer
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.two_step.TwoStepMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Database
def database_config(environ: "os._Environ[str] | dict[str, str]") -> dict:
    """The default database, from DATABASE_URL or the POSTGRES_* variables.

    connect_timeout makes a request fail fast (readiness answers 503) when PostgreSQL is down or
    unreachable; without it each attempt waited about two minutes per address (F4 fault drill).
    """
    options = {"connect_timeout": int(environ.get("DB_CONNECT_TIMEOUT", "5"))}
    # One policy for every environment: no transaction per request; services open their own
    # (docs/ARCHITECTURE.md, "Transactions").
    atomic_requests = False
    url = environ.get("DATABASE_URL")
    if url:
        config = dj_database_url.parse(
            url,
            conn_max_age=int(environ.get("DB_CONN_MAX_AGE", "600")),
            conn_health_checks=True,
        )
        config["OPTIONS"] = {**config.get("OPTIONS", {}), **options}
        config["ATOMIC_REQUESTS"] = atomic_requests
        # Neon's "-pooler" endpoint is PgBouncer in transaction mode: server-side cursors
        # (QuerySet.iterator()) cannot span its transactions. Migrations use the direct URL.
        if "-pooler" in str(config.get("HOST", "")):
            config["DISABLE_SERVER_SIDE_CURSORS"] = True
        return dict(config)
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": environ.get("POSTGRES_DB", "avn_nexora"),
        "USER": environ.get("POSTGRES_USER", "avn_nexora"),
        "PASSWORD": environ.get("POSTGRES_PASSWORD", ""),
        "HOST": environ.get("POSTGRES_HOST", "postgres"),
        "PORT": environ.get("POSTGRES_PORT", "5432"),
        "ATOMIC_REQUESTS": atomic_requests,
        "OPTIONS": options,
    }


DATABASES = {"default": database_config(os.environ)}

# Cache & Redis
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_URL,
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            "IGNORE_EXCEPTIONS": True,
            "SOCKET_CONNECT_TIMEOUT": 2,
            "SOCKET_TIMEOUT": 2,
        },
    }
}
DJANGO_REDIS_IGNORE_EXCEPTIONS = True

# Celery
CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://redis:6379/1")
CELERY_ACCEPT_CONTENT = ["json"]
# Nothing reads task results. Storing them made a request wait 60 s for Redis during an outage.
CELERY_TASK_IGNORE_RESULT = True
# A customer waits while a task is queued: give up fast (common/queueing.py handles the loss).
CELERY_BROKER_TRANSPORT_OPTIONS = {"socket_connect_timeout": 2}
CELERY_TASK_PUBLISH_RETRY_POLICY = {
    "max_retries": 1,
    "interval_start": 0,
    "interval_step": 0.2,
    "interval_max": 0.2,
}
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "Asia/Kolkata"
# Staff can change these times in Django admin, Scheduled jobs; common/scheduled_jobs.py has the
# limits. Daily jobs run at a fixed time (Indian time). Never write 86400.0: when the saved last run
# is missing, a deploy starts an interval of a day again and the job never runs.
CELERY_BEAT_SCHEDULER = "common.beat.AdminScheduler"
CELERY_BEAT_SCHEDULE = {
    # Retention (PROD-095; docs/14-compliance/RETENTION_POLICY.md): once a day.
    "purge-old-shopping-data": {
        "task": "checkout.tasks.purge_old_shopping_data_task",
        "schedule": crontab(hour=4, minute=15),
    },
    "purge-processed-payment-events": {
        "task": "payments.tasks.purge_processed_payment_events_task",
        "schedule": crontab(hour=4, minute=20),
    },
    "purge-old-return-photos": {
        "task": "returns.tasks.purge_old_return_photos_task",
        "schedule": crontab(hour=4, minute=25),
    },
    "purge-old-ticket-files": {
        "task": "support.tasks.purge_old_ticket_files_task",
        "schedule": crontab(hour=4, minute=30),
    },
    "purge-old-tickets": {
        "task": "support.tasks.purge_old_tickets_task",
        "schedule": crontab(hour=4, minute=40),
    },
    "forget-old-internet-addresses": {
        "task": "audit.tasks.forget_old_internet_addresses_task",
        "schedule": crontab(hour=4, minute=45),
    },
    "purge-old-personalised-pictures": {
        "task": "printing.tasks.purge_old_personalised_pictures_task",
        "schedule": crontab(hour=4, minute=35),
    },
    "cleanup-abandoned-model-files": {
        "task": "printing.tasks.cleanup_abandoned_model_files",
        "schedule": 3600.0,
    },
    "check-printer-maintenance-reminders": {
        "task": "manufacturing.tasks.check_printer_maintenance_reminders_task",
        "schedule": crontab(hour=8, minute=0),
    },
    # F1: expired cart holds were never released automatically before this entry.
    "release-expired-stock-reservations": {
        "task": "inventory.tasks.release_expired_reservations_task",
        "schedule": 300.0,
    },
    # Label print queue: drop used agent nonces and old scripts of finished print orders.
    "purge-label-print-data": {
        "task": "labelprint.tasks.purge_label_print_data_task",
        "schedule": crontab(hour=4, minute=40),
    },
    # Signs of life for the alert about a stopped worker (PROD-009). After an outage the old ones
    # are dropped (expires), so they do not all arrive at once.
    "file-worker-alive": {
        "task": "common.tasks.file_worker_alive_task",
        "schedule": 300.0,
        "options": {"expires": 240},
    },
    "report-alive": {
        "task": "common.tasks.report_alive_task",
        "schedule": 300.0,
        "options": {"expires": 240},
    },
    "publish-domain-events": {
        "task": "events.tasks.publish_events_task",
        "schedule": 60.0,
    },
    "reconcile-stock-ledger": {
        "task": "inventory.tasks.reconcile_stock_task",
        "schedule": crontab(hour=4, minute=5),
    },
    "check-soft-link-orphans": {
        "task": "common.tasks.check_soft_link_orphans_task",
        "schedule": crontab(hour=4, minute=10),
    },
    # F4: the four jobs below were documented but never scheduled
    # (common/tests/test_beat_schedule.py).
    "expire-unpaid-orders": {
        "task": "payments.tasks.expire_unpaid_orders_task",
        "schedule": 300.0,
    },
    # Finishes payments and invoices whose job was lost with Redis or a stopped worker.
    "catch-up-payments": {
        "task": "payments.tasks.catch_up_payments_task",
        "schedule": 300.0,
    },
    # Sends order emails whose job was lost with Redis, or which the mail server refused.
    "send-unsent-emails": {
        "task": "notifications.tasks.send_unsent_emails_task",
        "schedule": 300.0,
    },
    # Reviews, forgotten carts, late deliveries and ending quotes, by day only.
    "send-reminder-emails": {
        "task": "notifications.tasks.send_reminder_emails_task",
        "schedule": 3600.0,
    },
    # "Notify me" on the product page: one email when the variant is back in stock.
    "send-stock-alerts": {
        "task": "catalog.tasks.send_stock_alerts_task",
        "schedule": 300.0,
    },
    "reconcile-payments": {
        "task": "payments.tasks.reconcile_payments_task",
        "schedule": crontab(hour=4, minute=0),
    },
    "poll-shipment-tracking": {
        "task": "shipping.tasks.poll_shipment_tracking_task",
        "schedule": 900.0,
    },
    "check-support-deadlines": {
        "task": "support.tasks.check_support_sla_breaches",
        "schedule": 900.0,
    },
    # Wagtail pages with a future go-live or expiry date.
    "publish-scheduled-pages": {
        "task": "editorial.tasks.publish_scheduled_pages_task",
        "schedule": 300.0,
    },
    # Does each social media link still lead to a page?
    "check-social-links": {
        "task": "editorial.tasks.check_social_links_task",
        "schedule": crontab(hour=4, minute=40, day_of_week=1),
    },
    "expire-stale-quotes": {
        "task": "quotations.tasks.expire_stale_quotes_task",
        "schedule": 3600.0,
    },
}
# Whose address request limits and the audit log use (common/ratelimit.py). Name only a header that
# our own proxy sets or overwrites: "CF-Connecting-IP" on Render, "X-Real-IP" behind our nginx.
# Empty: no header is believed, and all visitors behind one proxy share its limits.
CLIENT_IP_HEADER = os.environ.get("CLIENT_IP_HEADER", "").strip()
# The shop (frontend/src/proxy.ts) sends this with its visitor's address. Same value on both sides.
SHOP_PROXY_SECRET = os.environ.get("SHOP_PROXY_SECRET", "").strip()

# Label print agent (docs/abms/print_agent_threat_model.md). The signing key is 32 random bytes in
# base64 (``manage.py make_label_signing_key``). Without it no print order can be queued.
LABEL_JOB_SIGNING_KEY = os.environ.get("LABEL_JOB_SIGNING_KEY", "").strip()
LABEL_TASK_TTL_SECONDS = int(os.environ.get("LABEL_TASK_TTL_SECONDS", "600"))
# Days a finished print order keeps its ZPL script (up to 4 MB); hash, state and audit stay.
LABEL_SCRIPT_RETENTION_DAYS = int(os.environ.get("LABEL_SCRIPT_RETENTION_DAYS", "30"))
# Price lists, tiers, tax mappings: off the admin menu while checkout ignores them (PROD-093).
SHOW_UNCONNECTED_PRICE_SCREENS = os.environ.get("SHOW_UNCONNECTED_PRICE_SCREENS", "").lower() in (
    "true",
    "1",
)
# Delivery price for every started kilogram above 3 kg (PROD-112, owner 2026-12-21).
DELIVERY_PRICE_PER_EXTRA_KG = os.environ.get("DELIVERY_PRICE_PER_EXTRA_KG", "40")
# New personalised-product requests (PROD-099): off until they have a price and a payment.
PERSONALISED_PRODUCTS_ENABLED = os.environ.get("PERSONALISED_PRODUCTS_ENABLED", "").lower() in (
    "true",
    "1",
)
# Units above which a stock adjustment needs a second person to approve it (PROD-104).
STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT = int(
    os.environ.get("STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT", "10")
)
# Days before the nightly clean-up deletes them (PROD-095). Owner's yes 2026-12-21 to 30/30/90 until
# the data-protection review (PROD-007) decides; change here or in the environment.
RETENTION_GUEST_CART_DAYS = int(os.environ.get("RETENTION_GUEST_CART_DAYS", "30"))
RETENTION_CHECKOUT_SESSION_DAYS = int(os.environ.get("RETENTION_CHECKOUT_SESSION_DAYS", "30"))
RETENTION_PAYMENT_EVENT_DAYS = int(os.environ.get("RETENTION_PAYMENT_EVENT_DAYS", "90"))
# Return photos, ticket files and personalised pictures, after the case ended (owner 2026-12-29).
RETENTION_CUSTOMER_FILE_DAYS = int(os.environ.get("RETENTION_CUSTOMER_FILE_DAYS", "180"))
# Ended support tickets, and internet addresses in the audit log. Never below one year for the
# addresses: DPDP Rules 2025, rule 6(1)(e).
RETENTION_SUPPORT_TICKET_DAYS = int(os.environ.get("RETENTION_SUPPORT_TICKET_DAYS", "730"))
RETENTION_SECURITY_LOG_DAYS = int(os.environ.get("RETENTION_SECURITY_LOG_DAYS", "365"))
# How long all visitors get the same finished product list (PROD-013); 0 builds it every time.
# The cart and the checkout always read the current price and stock.
PRODUCT_LIST_CACHE_SECONDS = int(os.environ.get("PRODUCT_LIST_CACHE_SECONDS", "30"))
REQUIRE_CLIENT_IP = False  # production: common/checks.py warns when these are missing

# Shared secret the mail provider sends (X-Support-Webhook-Secret) to the inbound-email webhook.
# Empty: only signed-in support agents can post to it.
SUPPORT_INBOUND_WEBHOOK_SECRET = os.environ.get("SUPPORT_INBOUND_WEBHOOK_SECRET", "")

# Upload malware scanning. Production sets REQUIRE_MALWARE_SCAN; common.checks then refuses to
# start without ClamAV unless ALLOW_UNSCANNED_UPLOADS is set on purpose (e.g. a staging stack).
REQUIRE_MALWARE_SCAN = False
ALLOW_UNSCANNED_UPLOADS = os.environ.get("ALLOW_UNSCANNED_UPLOADS", "").lower() in ("true", "1")

# Production sets REQUIRE_COURIER: without a courier login nothing ships, instead of the fake
# courier handing out invented tracking numbers. ALLOW_FAKE_COURIER is for a staging stack only.
REQUIRE_COURIER = False
ALLOW_FAKE_COURIER = os.environ.get("ALLOW_FAKE_COURIER", "").lower() in ("true", "1")

# Bearer token Prometheus must send to scrape /metrics; the endpoint is off when empty.
METRICS_TOKEN = os.environ.get("METRICS_TOKEN", "")

CELERY_TASK_ROUTES = {
    "printing.tasks.analyze_model_file": {"queue": "analysis"},
    "common.tasks.file_worker_alive_task": {"queue": "analysis"},
}

# Isolated 3D model analysis & ClamAV malware scanning
CLAMAV_ENABLED = os.environ.get("CLAMAV_ENABLED", "False").lower() in ("true", "1")
CLAMAV_HOST = os.environ.get("CLAMAV_HOST", "clamav")
CLAMAV_PORT = int(os.environ.get("CLAMAV_PORT", "3310"))
CLAMAV_TIMEOUT_SECONDS = int(os.environ.get("CLAMAV_TIMEOUT_SECONDS", "15"))
ANALYSIS_SOFT_TIME_LIMIT_SECONDS = int(os.environ.get("ANALYSIS_SOFT_TIME_LIMIT_SECONDS", "60"))
ANALYSIS_TIME_LIMIT_SECONDS = int(os.environ.get("ANALYSIS_TIME_LIMIT_SECONDS", "90"))
MODEL_3MF_MAX_ENTRIES = int(os.environ.get("MODEL_3MF_MAX_ENTRIES", "256"))
MODEL_3MF_MAX_EXPANDED_BYTES = int(
    os.environ.get("MODEL_3MF_MAX_EXPANDED_BYTES", str(200 * 1024 * 1024))
)
MODEL_3MF_MAX_COMPRESSION_RATIO = float(
    os.environ.get("MODEL_3MF_MAX_COMPRESSION_RATIO", "100.0")
)

# Custom User Model
AUTH_USER_MODEL = "accounts.User"

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Internationalization
LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

# Static & Media files
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
PRIVATE_STORAGE_ROOT = BASE_DIR / "private_storage"

# Cloudinary Media Storage configuration
CLOUDINARY_URL = os.environ.get("CLOUDINARY_URL", "")
CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME", "")
CLOUDINARY_API_KEY = os.environ.get("CLOUDINARY_API_KEY", "")
CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET", "")
CLOUDINARY_FOLDER_PREFIX = os.environ.get("CLOUDINARY_FOLDER_PREFIX", "avn-nexora")

# Admin CSV/Excel imports run in batches of this many rows per request (0 = no splitting).
CSV_IMPORT_BATCH_SIZE = int(os.environ.get("CSV_IMPORT_BATCH_SIZE", "20"))
CLOUDINARY_ALLOWED_DOMAINS: list[str] = [
    (
        urlparse(entry.strip()).netloc
        if "://" in entry.strip()
        else entry.strip().split("/")[0]
    ).lower()
    for entry in os.environ.get("CLOUDINARY_ALLOWED_DOMAINS", "res.cloudinary.com").split(",")
    if entry.strip()
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

def _shop_link(path: str) -> Callable[[object], str]:
    """Sidebar link to a staff page of the shop. Resolved per request: FRONTEND_URL is set below."""

    def link(request: object) -> str:
        from django.conf import settings

        return f"{settings.FRONTEND_URL}{path}"

    return link


UNFOLD = {
    "SITE_TITLE": "AVN Nexora Admin",
    "SITE_HEADER": "AVN Nexora",
    "SITE_URL": _shop_link("/"),  # "Return to site": the admin may have an address of its own
    "SITE_SUBHEADER": "3D Printing & Manufacturing Platform",
    "DASHBOARD_CALLBACK": "common.dashboard.dashboard_callback",
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    "COLORS": {
        "primary": {
            "50": "236 254 255",
            "100": "207 250 254",
            "200": "165 243 252",
            "300": "103 232 249",
            "400": "34 211 238",
            "500": "6 182 212",
            "600": "8 145 178",
            "700": "14 116 144",
            "800": "21 94 117",
            "900": "22 78 99",
            "950": "8 51 68",
        },
    },
    "COMMAND": {
        "search_models": True,
        "show_history": True,
    },
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": True,
        "navigation": [
            {
                "title": "Overview",
                "separator": True,
                "items": [
                    {
                        "title": "Dashboard",
                        "icon": "dashboard",
                        "link": reverse_lazy("admin:index"),
                    },
                    {
                        "title": "Wagtail CMS",
                        "icon": "web",
                        "link": "/cms-admin/",
                    },
                ],
            },
            {
                "title": "Catalog & Inventory",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Scan barcode",
                        "icon": "barcode_scanner",
                        "link": reverse_lazy("admin-scan"),
                        "permission": "labels.admin_nav.can_scan",
                    },
                    {
                        "title": "Products",
                        "icon": "inventory_2",
                        "link": reverse_lazy("admin:catalog_product_changelist"),
                    },
                    {
                        "title": "Categories",
                        "icon": "category",
                        "link": reverse_lazy("admin:catalog_category_changelist"),
                    },
                    {
                        "title": "3D models",
                        "icon": "deployed_code",
                        "link": reverse_lazy("admin:catalog_model3d_changelist"),
                    },
                    {
                        "title": "Brands",
                        "icon": "sell",
                        "link": reverse_lazy("admin:catalog_brand_changelist"),
                    },
                    {
                        "title": "Variants",
                        "icon": "style",
                        "link": reverse_lazy("admin:catalog_productvariant_changelist"),
                    },
                    {
                        "title": "Warehouses",
                        "icon": "warehouse",
                        "link": reverse_lazy("admin:inventory_warehouse_changelist"),
                    },
                    {
                        "title": "Stock Levels",
                        "icon": "stacked_bar_chart",
                        "link": reverse_lazy("admin:inventory_inventorylevel_changelist"),
                    },
                ],
            },
            {
                "title": "Product Attributes",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Attribute Groups",
                        "icon": "folder_open",
                        "link": reverse_lazy("admin:catalog_attributegroup_changelist"),
                    },
                    {
                        "title": "Attribute Definitions",
                        "icon": "tune",
                        "link": reverse_lazy("admin:catalog_attributedefinition_changelist"),
                    },
                    {
                        "title": "Attribute Options",
                        "icon": "checklist",
                        "link": reverse_lazy("admin:catalog_attributeoption_changelist"),
                    },
                    {
                        "title": "Product Type Mappings",
                        "icon": "account_tree",
                        "link": reverse_lazy("admin:catalog_producttypeattribute_changelist"),
                    },
                    {
                        "title": "Product Attribute Values",
                        "icon": "fact_check",
                        "link": reverse_lazy("admin:catalog_attributevalue_changelist"),
                    },
                    {
                        "title": "Variant Attribute Values",
                        "icon": "layers",
                        "link": reverse_lazy("admin:catalog_variantattributevalue_changelist"),
                    },
                ],
            },
            {
                "title": "Product Compatibility",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Compatibility Types",
                        "icon": "device_hub",
                        "link": reverse_lazy("admin:catalog_compatibilitytype_changelist"),
                    },
                    {
                        "title": "Product Compatibilities",
                        "icon": "hub",
                        "link": reverse_lazy("admin:catalog_productcompatibility_changelist"),
                    },
                    {
                        "title": "Variant Compatibilities",
                        "icon": "link",
                        "link": reverse_lazy("admin:catalog_variantcompatibility_changelist"),
                    },
                    {
                        "title": "Compatibility Rules",
                        "icon": "rule",
                        "link": reverse_lazy("admin:catalog_compatibilityrule_changelist"),
                    },
                ],
            },
            {
                "title": "GST, HSN & Tax",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Tax Categories",
                        "icon": "category",
                        "link": reverse_lazy("admin:tax_taxcategory_changelist"),
                    },
                    {
                        "title": "Tax Rates",
                        "icon": "percent",
                        "link": reverse_lazy("admin:tax_taxrate_changelist"),
                    },
                    {
                        "title": "HSN Codes",
                        "icon": "qr_code_2",
                        "link": reverse_lazy("admin:tax_hsncode_changelist"),
                    },
                    {
                        "title": "SAC Codes",
                        "icon": "assignment",
                        "link": reverse_lazy("admin:tax_saccode_changelist"),
                    },
                    {
                        "title": "Tax Jurisdictions",
                        "icon": "public",
                        "link": reverse_lazy("admin:tax_taxjurisdiction_changelist"),
                    },
                    {
                        "title": "Tax Rules",
                        "icon": "gavel",
                        "link": reverse_lazy("admin:tax_taxrule_changelist"),
                    },
                    {
                        "title": "Product Tax Mappings",
                        "icon": "receipt",
                        "link": reverse_lazy("admin:tax_producttaxmapping_changelist"),
                        "permission": "common.admin_ops.show_unconnected_price_screens",
                    },
                    {
                        "title": "Variant Tax Mappings",
                        "icon": "local_offer",
                        "link": reverse_lazy("admin:tax_varianttaxmapping_changelist"),
                        "permission": "common.admin_ops.show_unconnected_price_screens",
                    },
                ],
            },
            {
                "title": "Pricing Master",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Currencies",
                        "icon": "currency_rupee",
                        "link": reverse_lazy("admin:pricing_currency_changelist"),
                    },
                    {
                        "title": "Customer Price Groups",
                        "icon": "groups",
                        "link": reverse_lazy("admin:pricing_customerpricegroup_changelist"),
                    },
                    {
                        "title": "Price Lists",
                        "icon": "price_change",
                        "link": reverse_lazy("admin:pricing_pricelist_changelist"),
                        "permission": "common.admin_ops.show_unconnected_price_screens",
                    },
                    {
                        "title": "Price List Items",
                        "icon": "sell",
                        "link": reverse_lazy("admin:pricing_pricelistitem_changelist"),
                        "permission": "common.admin_ops.show_unconnected_price_screens",
                    },
                    {
                        "title": "Quantity Price Tiers",
                        "icon": "stacked_line_chart",
                        "link": reverse_lazy("admin:pricing_quantitypricetier_changelist"),
                        "permission": "common.admin_ops.show_unconnected_price_screens",
                    },
                    {
                        "title": "Cost Prices",
                        "icon": "account_balance_wallet",
                        "link": reverse_lazy("admin:pricing_costprice_changelist"),
                    },
                    {
                        "title": "Price History",
                        "icon": "history",
                        "link": reverse_lazy("admin:pricing_pricehistory_changelist"),
                    },
                    {
                        "title": "Pricing Rules",
                        "icon": "rule",
                        "link": reverse_lazy("admin:pricing_pricingrule_changelist"),
                    },
                    {
                        "title": "Exchange Rates",
                        "icon": "currency_exchange",
                        "link": reverse_lazy("admin:pricing_currencyexchangerate_changelist"),
                    },
                ],
            },
            {
                "title": "Warehouse & Procurement",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Warehouse Locations",
                        "icon": "location_on",
                        "link": reverse_lazy("admin:inventory_warehouselocation_changelist"),
                    },
                    {
                        "title": "Stock Policies",
                        "icon": "policy",
                        "link": reverse_lazy("admin:inventory_stockpolicy_changelist"),
                    },
                    {
                        "title": "Inventory Levels",
                        "icon": "inventory",
                        "link": reverse_lazy("admin:inventory_inventorylevel_changelist"),
                    },
                    {
                        "title": "Inventory Batches",
                        "icon": "qr_code_scanner",
                        "link": reverse_lazy("admin:inventory_inventorybatch_changelist"),
                    },
                    {
                        "title": "Serial Numbers",
                        "icon": "pin",
                        "link": reverse_lazy("admin:inventory_serialnumber_changelist"),
                    },
                    {
                        "title": "Inventory Ledger",
                        "icon": "receipt_long",
                        "link": reverse_lazy("admin:inventory_inventorymovement_changelist"),
                    },
                    {
                        "title": "Stock Adjustments",
                        "icon": "tune",
                        "link": reverse_lazy("admin:inventory_inventoryadjustment_changelist"),
                    },
                    {
                        "title": "Stock Transfers",
                        "icon": "local_shipping",
                        "link": reverse_lazy("admin:inventory_inventorytransfer_changelist"),
                    },
                    {
                        "title": "Reorder Rules",
                        "icon": "notifications_active",
                        "link": reverse_lazy("admin:inventory_reorderrule_changelist"),
                    },
                    {
                        "title": "Suppliers",
                        "icon": "storefront",
                        "link": reverse_lazy("admin:inventory_supplier_changelist"),
                    },
                    {
                        "title": "Supplier Products",
                        "icon": "link",
                        "link": reverse_lazy("admin:inventory_supplierproduct_changelist"),
                    },
                    {
                        "title": "Purchase Orders",
                        "icon": "shopping_cart",
                        "link": reverse_lazy("admin:inventory_purchaseorder_changelist"),
                    },
                    {
                        "title": "Goods Receipts",
                        "icon": "fact_check",
                        "link": reverse_lazy("admin:inventory_goodsreceipt_changelist"),
                    },
                ],
            },
            {
                "title": "Label printing",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Print labels (shop)",
                        "icon": "print",
                        "link": _shop_link("/admin/labels"),
                        "permission": "labels.admin_nav.can_use_shop_label_screens",
                    },
                    {
                        "title": "Printers and agents (shop)",
                        "icon": "print_connect",
                        "link": _shop_link("/admin/labels/printers"),
                        "permission": "labels.admin_nav.can_use_shop_label_screens",
                    },
                    {
                        "title": "Label templates",
                        "icon": "label",
                        "link": reverse_lazy("admin:labels_labeltemplate_changelist"),
                        "permission": "labels.admin_nav.can_view_templates",
                    },
                    {
                        "title": "Label jobs",
                        "icon": "receipt_long",
                        "link": reverse_lazy("admin:labels_labeljob_changelist"),
                        "permission": "labels.admin_nav.can_view_jobs",
                    },
                    {
                        "title": "Barcodes",
                        "icon": "barcode",
                        "link": reverse_lazy("admin:labels_barcodeidentifier_changelist"),
                        "permission": "labels.admin_nav.can_view_barcodes",
                    },
                    {
                        "title": "Print agents",
                        "icon": "computer",
                        "link": reverse_lazy("admin:labelprint_printagent_changelist"),
                        "permission": "labels.admin_nav.can_view_agents",
                    },
                    {
                        "title": "Label printers",
                        "icon": "print",
                        "link": reverse_lazy("admin:labelprint_labelprinter_changelist"),
                        "permission": "labels.admin_nav.can_view_printers",
                    },
                    {
                        "title": "Print orders",
                        "icon": "queue",
                        "link": reverse_lazy("admin:labelprint_printtask_changelist"),
                        "permission": "labels.admin_nav.can_view_print_orders",
                    },
                ],
            },
            {
                "title": "Orders & Fulfilment",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Orders",
                        "icon": "shopping_bag",
                        "link": reverse_lazy("admin:orders_order_changelist"),
                    },
                    {
                        "title": "Payments",
                        "icon": "payments",
                        "link": reverse_lazy("admin:payments_payment_changelist"),
                    },
                    {
                        "title": "Refunds",
                        "icon": "currency_exchange",
                        "link": reverse_lazy("admin:payments_refund_changelist"),
                    },
                    {
                        "title": "Invoices",
                        "icon": "receipt_long",
                        "link": reverse_lazy("admin:invoices_invoice_changelist"),
                    },
                    {
                        "title": "Accounting Exports",
                        "icon": "table_view",
                        "link": reverse_lazy("admin:accounting_accountingexport_changelist"),
                    },
                    {
                        "title": "Shipments",
                        "icon": "local_shipping",
                        "link": reverse_lazy("admin:shipping_shipment_changelist"),
                    },
                    {
                        "title": "Delivery Areas",
                        "icon": "pin_drop",
                        "link": reverse_lazy("admin:shipping_deliveryarea_changelist"),
                    },
                    {
                        "title": "Delivery Settings",
                        "icon": "redeem",
                        "link": reverse_lazy("admin:shipping_deliverysettings_changelist"),
                    },
                    {
                        "title": "Return and Warranty Settings",
                        "icon": "tune",
                        "link": reverse_lazy("admin:returns_returnpolicysettings_changelist"),
                    },
                    {
                        "title": "Returns",
                        "icon": "assignment_return",
                        "link": reverse_lazy("admin:returns_returnrequest_changelist"),
                    },
                    {
                        "title": "Warranty Claims",
                        "icon": "verified_user",
                        "link": reverse_lazy("admin:returns_warrantyclaim_changelist"),
                    },
                ],
            },
            {
                "title": "3D Printing & Manufacturing",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Custom Print Files",
                        "icon": "view_in_ar",
                        "link": reverse_lazy("admin:printing_modelfile_changelist"),
                    },
                    {
                        "title": "Personalised Orders",
                        "icon": "auto_fix_high",
                        "link": reverse_lazy("admin:printing_personalisedorder_changelist"),
                    },
                    {
                        "title": "Print Jobs",
                        "icon": "precision_manufacturing",
                        "link": reverse_lazy("admin:manufacturing_printjob_changelist"),
                    },
                    {
                        "title": "Printers",
                        "icon": "print",
                        "link": reverse_lazy("admin:manufacturing_printer_changelist"),
                    },
                    {
                        "title": "Quality Checks",
                        "icon": "fact_check",
                        "link": reverse_lazy("admin:manufacturing_qualityinspection_changelist"),
                    },
                    {
                        "title": "Job Costs",
                        "icon": "savings",
                        "link": reverse_lazy("admin:manufacturing_jobcostrecord_changelist"),
                    },
                    {
                        "title": "Quotations",
                        "icon": "request_quote",
                        "link": reverse_lazy("admin:quotations_quoterequest_changelist"),
                    },
                    {
                        "title": "Pricing Configs",
                        "icon": "calculate",
                        "link": reverse_lazy("admin:pricing_pricingconfigversion_changelist"),
                    },
                ],
            },
            {
                "title": "CMS & Content",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Wagtail CMS",
                        "icon": "web",
                        "link": "/cms-admin/",
                    },
                    {
                        "title": "WhatsApp & Social Media",
                        "icon": "share",
                        "link": reverse_lazy("admin:editorial_socialsettings_changelist"),
                    },
                    {
                        "title": "CMS Pages & Slugs",
                        "icon": "article",
                        "link": reverse_lazy("admin:cms_page_changelist"),
                    },
                    {
                        "title": "Banners",
                        "icon": "view_carousel",
                        "link": "/cms-admin/snippets/banners/banner/",
                    },
                    {
                        "title": "Navigation Items",
                        "icon": "menu",
                        "link": reverse_lazy("admin:cms_navigationitem_changelist"),
                    },
                    {
                        "title": "Blog Posts",
                        "icon": "rss_feed",
                        "link": reverse_lazy("admin:cms_blogpost_changelist"),
                    },
                    {
                        "title": "Redirects",
                        "icon": "alt_route",
                        "link": reverse_lazy("admin:cms_redirectrule_changelist"),
                    },
                    {
                        "title": "Help Articles",
                        "icon": "help",
                        "link": reverse_lazy("admin:support_helparticle_changelist"),
                    },
                ],
            },
            {
                "title": "Pictures",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Picture Library",
                        "icon": "perm_media",
                        "link": reverse_lazy("admin:media_master_mediaasset_changelist"),
                    },
                    {
                        "title": "Where Pictures Are Used",
                        "icon": "photo_library",
                        "link": reverse_lazy("admin:media_master_medialink_changelist"),
                    },
                ],
            },
            {
                "title": "B2B, Support & Growth",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Organisations",
                        "icon": "business",
                        "link": reverse_lazy("admin:b2b_organisation_changelist"),
                    },
                    {
                        "title": "RFQs",
                        "icon": "description",
                        "link": reverse_lazy("admin:b2b_requestforquote_changelist"),
                    },
                    {
                        "title": "Support Tickets",
                        "icon": "support_agent",
                        "link": reverse_lazy("admin:support_supportticket_changelist"),
                    },
                    {
                        "title": "Service Requests",
                        "icon": "home_repair_service",
                        "link": reverse_lazy("admin:support_servicerequest_changelist"),
                    },
                    {
                        "title": "Product Reviews",
                        "icon": "star",
                        "link": reverse_lazy("admin:reviews_productreview_changelist"),
                    },
                    {
                        "title": "Product Questions",
                        "icon": "quiz",
                        "link": reverse_lazy("admin:reviews_productquestion_changelist"),
                    },
                    {
                        "title": "Coupons",
                        "icon": "confirmation_number",
                        "link": reverse_lazy("admin:promotions_coupon_changelist"),
                    },
                    {
                        "title": "Feature Flags",
                        "icon": "toggle_on",
                        "link": reverse_lazy("admin:common_featureflag_changelist"),
                    },
                    {
                        "title": "Scheduled jobs",
                        "icon": "schedule",
                        "link": reverse_lazy("admin:common_scheduledjob_changelist"),
                    },
                ],
            },
            {
                "title": "Accounts & Security",
                "separator": True,
                "collapsible": True,
                "items": [
                    {
                        "title": "Users",
                        "icon": "group",
                        "link": reverse_lazy("admin:accounts_user_changelist"),
                    },
                    {
                        "title": "Groups",
                        "icon": "admin_panel_settings",
                        "link": reverse_lazy("admin:auth_group_changelist"),
                    },
                    {
                        "title": "Audit Logs",
                        "icon": "history",
                        "link": reverse_lazy("admin:audit_auditlog_changelist"),
                    },
                    {
                        "title": "Domain Events",
                        "icon": "bolt",
                        "link": reverse_lazy("admin:events_domainevent_changelist"),
                    },
                ],
            },
        ],
    },
}

# Wagtail CMS configuration (headless API + /cms-admin/)
WAGTAIL_SITE_NAME = "AVN Nexora"
WAGTAILADMIN_BASE_URL = os.environ.get("WAGTAILADMIN_BASE_URL", "http://localhost:8000")

# DRF
REST_FRAMEWORK = {
    "EXCEPTION_HANDLER": "common.exceptions.api_exception_handler",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 12,
}

# /api/schema/ and /api/docs/ list every route. Production turns them off unless asked.
API_DOCS_ENABLED = os.environ.get("API_DOCS_ENABLED", "True").lower() in ("true", "1")

SPECTACULAR_SETTINGS = {
    "TITLE": "AVN Nexora API",
    "DESCRIPTION": "3D printing e-commerce and custom manufacturing platform API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Separate request/response components so response types list every field the API
    # always returns (frontend/openapi/schema.yml drives the typed client).
    "COMPONENT_SPLIT_REQUEST": True,
    # Set explicitly: when guessed, drf-spectacular uses os.path.commonpath, which yields
    # "\\api\\v1" on Windows, so operation ids and tags differed between Windows and CI.
    "SCHEMA_PATH_PREFIX": r"/api/v[0-9]+",
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "common.openapi.mark_response_fields_required",
    ],
    # One stable component name per shared choice set. Without these drf_spectacular
    # invents hash-suffixed names (e.g. "Status9feEnum") that change when choices change,
    # which breaks generated frontend clients. CI runs `spectacular --fail-on-warn`.
    "ENUM_NAME_OVERRIDES": {
        "ProductTypeEnum": "catalog.models.Product.PRODUCT_TYPES",
        # catalog and tax share identical value/label pairs, so one component serves both.
        "VerificationStatusEnum": "catalog.models.VerificationStatusChoices",
        # InventoryAdjustment.status and MediaAsset.verification_status share this set.
        "ApprovalStatusEnum": "inventory.models.InventoryAdjustment.STATUS_CHOICES",
        "PublishStatusEnum": "cms.models.Page.STATUS_CHOICES",
        "OrderStatusEnum": "orders.models.Order.STATUS_CHOICES",
        "SupportTicketStatusEnum": "support.models.SupportTicket.STATUS_CHOICES",
        "ServiceRequestStatusEnum": "support.models.ServiceRequest.STATUS_CHOICES",
        "GoodsReceiptStatusEnum": "inventory.models.GoodsReceipt.STATUS_CHOICES",
        "OrganisationRoleEnum": "b2b.models.OrganisationMembership.ROLE_CHOICES",
        "LabelCategoryEnum": "labels.models.LabelTemplate.CATEGORIES",
        "SupportCategoryEnum": "support.models.SupportTicket.CATEGORY_CHOICES",
        "LabelJobStatusEnum": "labels.models.LabelJob.STATUSES",
    },
}

# Security baseline
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False  # Frontend reads csrftoken cookie for X-CSRFToken header

CSRF_TRUSTED_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.environ.get(
        "CSRF_TRUSTED_ORIGINS", "http://localhost,http://localhost:3000"
    ).split(",")
    if origin.strip()
]

CORS_ALLOWED_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.environ.get(
        "CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://localhost"
    ).split(",")
    if origin.strip()
]
CORS_ALLOW_CREDENTIALS = True

# Email
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "info@avnnexora.com")
FRONTEND_URL = os.environ.get("NEXT_PUBLIC_SITE_URL", "http://localhost").rstrip("/")
# Production sets REQUIRE_EMAIL: common.checks then refuses to start without a mail server.
REQUIRE_EMAIL = False

# Structured JSON Logging
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "common.logging.JsonFormatter",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": LOG_LEVEL,
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
        "django.template": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}
