from django.apps import AppConfig


class LabelPrintConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "labelprint"
    verbose_name = "Label print queue and agents"

    def ready(self) -> None:
        from labelprint import checks  # noqa: F401  (registers the system check)
