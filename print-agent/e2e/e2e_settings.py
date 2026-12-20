"""Settings for run_e2e.py only: the backend's test settings with the throwaway database."""

import os

from config.settings.test import *  # noqa: F403

DATABASES = {
    "default": {
        **DATABASES["default"],  # noqa: F405
        "NAME": os.environ["E2E_DB"],
        "HOST": os.environ.get("PGHOST", "localhost"),
        "USER": os.environ.get("PGUSER", "postgres"),
        "PASSWORD": os.environ.get("PGPASSWORD", "postgres"),
        "TEST": {"NAME": os.environ["E2E_DB"] + "_unused"},
    }
}
