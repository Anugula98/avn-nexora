from __future__ import annotations

from functools import partial
from typing import Any

from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from common.flags import invalidate_flag_cache
from common.models import FeatureFlag


@receiver([post_save, post_delete], sender=FeatureFlag)
def forget_flag(sender: type[FeatureFlag], instance: FeatureFlag, **kwargs: Any) -> None:
    """A flag changed in Django admin works at once, not when its cached value expires.

    After the commit: until then another request would read and remember the old value.
    """
    transaction.on_commit(partial(invalidate_flag_cache, instance.name))
