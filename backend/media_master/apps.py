from django.apps import AppConfig


class MediaMasterConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "media_master"
    verbose_name = "Pictures"

    def ready(self) -> None:
        from media_master import signals  # noqa: F401
