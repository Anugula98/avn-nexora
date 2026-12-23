from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .models import Banner

CACHE_KEY = "banners:v1"
CACHE_SECONDS = 60  # a scheduled banner starts or stops within a minute


@require_GET
def banner_list(request):
    data = cache.get(CACHE_KEY)
    if data is None:
        data = {place: [] for place in Banner.Placement.values}
        for banner in Banner.objects.live().order_by("order", "pk"):
            data[banner.placement].append(banner.as_dict())
        cache.set(CACHE_KEY, data, CACHE_SECONDS)
    response = JsonResponse(data)
    response["Cache-Control"] = f"public, max-age={CACHE_SECONDS}"
    return response
