from typing import Any

from django.apps import AppConfig, apps
from django.db.models.signals import post_migrate


def _sync_roles(sender: AppConfig, using: str = "default", **kwargs: Any) -> None:
    """Set every role to the permissions in accounts/rbac.py after each migrate.

    post_migrate is sent once per app; permissions of all apps exist only after the last one.
    """
    if sender is not list(apps.get_app_configs())[-1] or using != "default":
        return
    from accounts.rbac import ensure_rbac_groups

    ensure_rbac_groups()


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"

    def ready(self) -> None:
        from accounts import two_step  # noqa: F401  (connects the login signal)

        post_migrate.connect(_sync_roles, dispatch_uid="accounts.sync_roles")
