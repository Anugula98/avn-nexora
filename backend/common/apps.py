from django.apps import AppConfig


class CommonConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "common"

    def ready(self) -> None:
        from common import checks, signals  # noqa: F401  (system checks, flag cache)
        from common.admin_filters import use_filters
        from common.admin_search import use_search_boxes

        use_search_boxes()  # every admin has registered by now: common comes after admin
        use_filters()  # after the search boxes: a filter needs the linked screen's search
