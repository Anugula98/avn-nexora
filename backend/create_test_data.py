#!/usr/bin/env python
"""
Step 3.2: Get or create test data for manual payment flow testing
"""
import os
import sys
import django
import uuid

# Fix Windows encoding
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.manual_test')
django.setup()

from catalog.models import Category, Brand, Product, ProductVariant
from django.contrib.auth import get_user_model
from decimal import Decimal

User = get_user_model()

try:
    # Get or create brand
    brand, created = Brand.objects.get_or_create(
        slug="test-brand",
        defaults={'name': "Test Brand"}
    )
    status = "created" if created else "found"
    print(f"[OK] Brand {status}: ID {brand.id}")

    # Get or create category
    category, created = Category.objects.get_or_create(
        slug="3d-printing",
        defaults={'name': "3D Printing"}
    )
    status = "created" if created else "found"
    print(f"[OK] Category {status}: ID {category.id}")

    # Get or create product
    product, created = Product.objects.get_or_create(
        slug="test-3d-print-local",
        defaults={
            'name': "Test 3D Print - Local",
            'brand': brand,
            'category': category,
            'product_type': 'printer',
            'description': "Test product for Part D payment flow",
            'is_active': True
        }
    )
    status = "created" if created else "found"
    print(f"[OK] Product {status}: ID {product.id}")

    # Get or create variant (using sku as unique key since it's required)
    variant_sku = "TEST-3D-PRINT-LOCAL-001"
    variant, created = ProductVariant.objects.get_or_create(
        sku=variant_sku,
        defaults={
            'product': product,
            'title': "Default Variant",
            'price_inr': Decimal("500.00"),
            'is_active': True
        }
    )
    status = "created" if created else "found"
    print(f"[OK] Variant {status}: ID {variant.id}, SKU: {variant.sku}")

    # Get or create test customer
    customer, created = User.objects.get_or_create(
        email="test-payment@example.com",
        defaults={
            'password': 'testpass123',
            'full_name': "Test Customer",
            'phone': "+919876543210"
        }
    )
    status = "created" if created else "found"
    print(f"[OK] Customer {status}: ID {customer.id}, {customer.email}")
    print("")
    print("SUCCESS: TEST DATA READY")
    
    # Store IDs for next step
    print("")
    print("TEST DATA IDS FOR NEXT STEP:")
    print(f"BRAND_ID={brand.id}")
    print(f"CATEGORY_ID={category.id}")
    print(f"PRODUCT_ID={product.id}")
    print(f"VARIANT_ID={variant.id}")
    print(f"VARIANT_SKU={variant.sku}")
    print(f"CUSTOMER_ID={customer.id}")
    print(f"CUSTOMER_EMAIL={customer.email}")
    
except Exception as e:
    print(f"ERROR: {e}", file=sys.stderr)
    import traceback
    traceback.print_exc()
    sys.exit(1)
