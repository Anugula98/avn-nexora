"""The guest link of an order works only with its own token (PROD-087)."""

from unittest import mock

import pytest

from common.testing import make_order
from orders import services


@pytest.mark.django_db
def test_only_the_right_token_opens_the_order():
    order = make_order()
    find = services.get_order_for_lookup
    with mock.patch.object(
        services.secrets, "compare_digest", wraps=services.secrets.compare_digest
    ) as compared:
        assert find(order_number=order.order_number, token=order.lookup_token) == order
        assert find(order_number=order.order_number, token=order.lookup_token[:-1]) is None
        assert find(order_number=order.order_number, token="é₹") is None
        assert compared.call_count == 3
    assert find(order_number=order.order_number, token="") is None
