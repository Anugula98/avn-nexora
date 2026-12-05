from __future__ import annotations

from django.core.cache import cache

from common.models import FeatureFlag

FLAG_CACHE_PREFIX = "feature_flag:"
FLAG_CACHE_TTL_SECONDS = 300

DEFAULT_FLAGS: tuple[tuple[str, str], ...] = (
    ("slicer_auto_quote", "Automated slicer-based instant quotation"),
    ("image_to_3d", "AI image-to-3D model generation"),
    ("digital_marketplace", "Digital 3D model marketplace"),
    ("multi_vendor", "Multi-vendor marketplace support"),
    ("mfa_required", "Require TOTP MFA for user accounts"),
    ("bambu_lab_connector", "Optional Bambu Lab printer connector (off by default)"),
)


def _cache_key(name: str) -> str:
    return f"{FLAG_CACHE_PREFIX}{name}"


def is_enabled(name: str, default: bool = False) -> bool:
    """Return whether a feature flag is enabled, using Redis/Django cache."""
    key = _cache_key(name)
    cached = cache.get(key)
    if cached is not None:
        return bool(cached)

    try:
        flag = FeatureFlag.objects.only("enabled").get(name=name)
        value = flag.enabled
    except FeatureFlag.DoesNotExist:
        value = default

    cache.set(key, value, timeout=FLAG_CACHE_TTL_SECONDS)
    return value


def set_flag(name: str, enabled: bool, description: str | None = None) -> FeatureFlag:
    """Create or update a feature flag and refresh the cache."""
    defaults: dict[str, object] = {"enabled": enabled}
    if description is not None:
        defaults["description"] = description
    flag, _ = FeatureFlag.objects.update_or_create(name=name, defaults=defaults)
    cache.set(_cache_key(name), flag.enabled, timeout=FLAG_CACHE_TTL_SECONDS)
    return flag


def invalidate_flag_cache(name: str) -> None:
    """Evict a cached feature flag."""
    cache.delete(_cache_key(name))


def list_flags() -> list[dict[str, object]]:
    """Return all feature flags as serializable dicts."""
    return [
        {
            "name": flag.name,
            "enabled": flag.enabled,
            "description": flag.description,
            "updated_at": flag.updated_at.isoformat(),
        }
        for flag in FeatureFlag.objects.all()
    ]
