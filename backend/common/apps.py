from django.apps import AppConfig
from django.db.models.signals import post_migrate


class CommonConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "common"

    def ready(self) -> None:
        from common import checks, signals  # noqa: F401  (system checks, flag cache)
        from common.admin_filters import use_filters
        from common.admin_search import use_search_boxes
        from common.scheduled_jobs import ensure_rows

        post_migrate.connect(ensure_rows, sender=self, dispatch_uid="scheduled-job-rows")
        use_search_boxes()  # every admin has registered by now: common comes after admin
        use_filters()  # after the search boxes: a filter needs the linked screen's search
