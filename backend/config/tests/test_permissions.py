"""
Comprehensive permission tests for all API routes.
Tests anonymous, customer, and staff user access across all endpoints.
"""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

import pytest

from accounts.rbac import (
    ROLE_CUSTOMER,
    ROLE_MANUFACTURING_OPERATOR,
    ROLE_QUOTATION_MANAGER,
    ROLE_SUPER_ADMIN,
    ensure_rbac_groups,
)

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def users(db):
    """Create test users with different roles."""
    ensure_rbac_groups()

    anonymous = None

    customer = User.objects.create_user(email="customer@test.com", password="TestPass123!")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))

    operator = User.objects.create_user(email="operator@test.com", password="TestPass123!")
    operator.groups.add(Group.objects.get(name=ROLE_MANUFACTURING_OPERATOR))

    qm = User.objects.create_user(email="qm@test.com", password="TestPass123!")
    qm.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))

    admin = User.objects.create_user(email="admin@test.com", password="TestPass123!")
    admin.groups.add(Group.objects.get(name=ROLE_SUPER_ADMIN))

    return {
        "anonymous": anonymous,
        "customer": customer,
        "operator": operator,
        "qm": qm,
        "admin": admin,
    }


@pytest.mark.django_db
class TestAuthRoutes:
    """Test accounts app routes."""

    def test_register_anonymous_allowed(self, api_client):
        """POST /api/v1/auth/register/ should allow anonymous."""
        response = api_client.post(
            "/api/v1/auth/register/",
            {
                "email": "newuser@test.com",
                "password": "NewPass123!",
                "password_confirm": "NewPass123!",
            },
            format="json",
        )
        # Should be 201 (created) or 400 (bad data) but NOT 401 (auth required)
        assert response.status_code != 401, f"Register should allow anonymous, got {response.status_code}"

    def test_login_anonymous_allowed(self, api_client):
        """POST /api/v1/auth/login/ should allow anonymous."""
        response = api_client.post(
            "/api/v1/auth/login/",
            {"email": "user@test.com", "password": "pass123"},
            format="json",
        )
        assert response.status_code != 401, "Login should allow anonymous"

    def test_me_requires_auth(self, api_client):
        """GET /api/v1/auth/me/ should require authentication."""
        response = api_client.get("/api/v1/auth/me/")
        assert response.status_code == 401, f"GET /auth/me should require auth, got {response.status_code}"

    def test_me_authenticated(self, api_client, users):
        """GET /api/v1/auth/me/ should work for authenticated user."""
        api_client.force_authenticate(user=users["customer"])
        response = api_client.get("/api/v1/auth/me/")
        assert response.status_code == 200, f"GET /auth/me should return 200 for auth user, got {response.status_code}"


@pytest.mark.django_db
class TestCatalogRoutes:
    """Test catalog app routes (product listing)."""

    def test_product_list_anonymous_allowed(self, api_client):
        """GET /api/v1/products/ should allow anonymous."""
        response = api_client.get("/api/v1/products/")
        # Might be 200 or 404 if no products, but NOT 401
        assert response.status_code != 401, "Product list should allow anonymous"

    def test_product_detail_anonymous_allowed(self, api_client):
        """GET /api/v1/products/{id}/ should allow anonymous."""
        response = api_client.get("/api/v1/products/1/")
        # Might be 404 (no such product) but NOT 401
        assert response.status_code != 401, "Product detail should allow anonymous"


@pytest.mark.django_db
class TestInventoryRoutes:
    """Test inventory app routes (stock availability)."""

    def test_stock_check_anonymous_allowed(self, api_client):
        """Stock availability should allow anonymous query."""
        response = api_client.get("/api/v1/inventory/stock/")
        assert response.status_code != 401, "Stock check should allow anonymous"


@pytest.mark.django_db
class TestCartRoutes:
    """Test cart app routes."""

    def test_cart_requires_auth(self, api_client):
        """GET /api/v1/cart/ should require authentication."""
        response = api_client.get("/api/v1/cart/")
        assert response.status_code == 401, f"Cart requires auth, got {response.status_code}"

    def test_cart_customer_access(self, api_client, users):
        """Customer should access their own cart."""
        api_client.force_authenticate(user=users["customer"])
        response = api_client.get("/api/v1/cart/")
        # Should be 200 or 404 (empty cart) but NOT 403
        assert response.status_code != 403, f"Customer cart access should work, got {response.status_code}"


@pytest.mark.django_db
class TestOrdersRoutes:
    """Test orders app routes."""

    def test_orders_list_requires_auth(self, api_client):
        """GET /api/v1/orders/ should require authentication."""
        response = api_client.get("/api/v1/orders/")
        assert response.status_code == 401, f"Orders list requires auth, got {response.status_code}"

    def test_orders_customer_view_own(self, api_client, users):
        """Customer can view their own orders."""
        api_client.force_authenticate(user=users["customer"])
        response = api_client.get("/api/v1/orders/")
        assert response.status_code == 200, f"Customer should view their orders, got {response.status_code}"


@pytest.mark.django_db
class TestPaymentsRoutes:
    """Test payments app routes."""

    def test_payment_history_requires_auth(self, api_client):
        """GET /api/v1/payments/history/ should require authentication."""
        response = api_client.get("/api/v1/payments/history/")
        assert response.status_code == 401, f"Payment history requires auth, got {response.status_code}"


@pytest.mark.django_db
class TestShippingRoutes:
    """Test shipping app routes."""

    def test_tracking_requires_auth(self, api_client):
        """GET /api/v1/shipping/tracking/{id}/ should require auth."""
        response = api_client.get("/api/v1/shipping/tracking/1/")
        assert response.status_code == 401, f"Shipping tracking requires auth, got {response.status_code}"


@pytest.mark.django_db
class TestManufacturingRoutes:
    """Test manufacturing app routes (operator workflows)."""

    def test_jobs_list_requires_auth(self, api_client):
        """GET /api/v1/manufacturing/jobs/ should require auth."""
        response = api_client.get("/api/v1/manufacturing/jobs/")
        assert response.status_code == 401, f"Manufacturing jobs requires auth, got {response.status_code}"

    def test_jobs_operator_access(self, api_client, users):
        """Operator should access jobs list."""
        api_client.force_authenticate(user=users["operator"])
        response = api_client.get("/api/v1/manufacturing/jobs/")
        assert response.status_code == 200, f"Operator should access jobs, got {response.status_code}"

    def test_jobs_customer_no_access(self, api_client, users):
        """Customer should not access manufacturing jobs."""
        api_client.force_authenticate(user=users["customer"])
        response = api_client.get("/api/v1/manufacturing/jobs/")
        # Should be 403 (forbidden) since customer is not operator
        assert response.status_code == 403, f"Customer should NOT access jobs, got {response.status_code}"


@pytest.mark.django_db
class TestHealthRoutes:
    """Test health check routes (should allow anonymous)."""

    def test_healthz_anonymous(self, api_client):
        """GET /healthz should allow anonymous."""
        response = api_client.get("/healthz")
        assert response.status_code == 200, f"Healthz should allow anonymous, got {response.status_code}"


@pytest.mark.django_db
class TestMetricsRoutes:
    """Test metrics endpoint."""

    def test_metrics_anonymous_access(self, api_client):
        """GET /metrics should be accessible."""
        response = api_client.get("/metrics")
        # Might be 200 or require auth depending on config
        assert response.status_code in [200, 401], f"Metrics endpoint should exist, got {response.status_code}"
