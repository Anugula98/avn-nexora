# AVN Nexora Database ERD (Phase 0 + Phase 1)

```mermaid
erDiagram
    User ||--o{ Address : has
    User ||--o{ AuditLog : performs
    Brand ||--o{ Product : manufactures
    Category ||--o{ Category : parent
    Category ||--o{ Product : categorizes
    Product ||--o{ ProductVariant : has
    Product ||--o{ ProductMedia : has
    Product ||--o{ AttributeValue : has
    AttributeDefinition ||--o{ AttributeValue : defines
    Product ||--o{ ProductCompatibility : compatible_with
    Product ||--o{ BundleItem : bundles
    ProductVariant ||--o{ BundleItem : included_in
    Warehouse ||--o{ StockLevel : stores
    Supplier ||--o{ StockLevel : supplies
    Warehouse ||--o{ StockMovement : logs
    Warehouse ||--o{ StockReservation : holds
    Cart ||--o{ CartItem : contains
```

Cross-app references (`inventory.StockLevel.variant_id`, `cart.CartItem.variant_id`, `cart.WishlistItem.variant_id`, `cart.Cart.user_id`) are stored as integer IDs and resolved via app `services.py` modules to preserve modular-monolith boundaries.
