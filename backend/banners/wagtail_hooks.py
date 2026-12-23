from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

from .models import Banner
from .views import CACHE_KEY


class BannerViewSet(SnippetViewSet):
    model = Banner
    icon = "image"
    menu_label = "Banners"
    menu_order = 150
    add_to_admin_menu = True
    list_display = ["name", "placement", "order", "is_active", "starts_at", "ends_at"]
    list_filter = ["placement", "is_active"]
    search_fields = ["name", "title"]
    search_backend_name = None


register_snippet(BannerViewSet)


@receiver([post_save, post_delete], sender=Banner, dispatch_uid="banners_clear_cache")
def clear_cache(**kwargs):
    cache.delete(CACHE_KEY)
