from __future__ import annotations

from typing import Any

from rest_framework.fields import Field


class StreamValues(Field):
    """Return a StreamField as a plain list of its values, without type and id."""

    def to_representation(self, value: Any) -> list[Any]:
        return [
            child.block.get_api_representation(child.value, self.context) for child in value
        ]
