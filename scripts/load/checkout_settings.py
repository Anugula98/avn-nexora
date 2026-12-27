"""Settings for scripts/load/checkout_load.py: the drill settings with production's database
connections, which stay open for 10 minutes. Demo data and fake providers only."""

from drill_settings import *  # noqa: F403

DATABASES["default"]["CONN_MAX_AGE"] = 600  # noqa: F405
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True  # noqa: F405
LOGGING = {"version": 1, "disable_existing_loggers": True,
           "handlers": {"err": {"class": "logging.StreamHandler"}},
           "root": {"handlers": ["err"], "level": "ERROR"}}
