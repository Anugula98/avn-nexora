# Cart and wishlist

`cart` · Implemented

## Business purpose

Lets customers collect products before they buy.

## Design

A cart belongs to a guest session or a user. Adding an item reserves stock through the inventory module. Signing in merges the guest cart.

## Features

- Add, change and remove items
- Save for later
- Wishlist
- Live price and stock check

## Rules

- The cart shows the current price, not the price at the time of adding.
- An item that cannot be reserved cannot be added.

## Screens

Shop: `/cart`, `/wishlist` and the header counters.

## Permissions

None. A guest sees only the cart of their own session.

## Processes

[PROC-004](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None.

## Testing

Cart rules here; races and merging in `common` and `orders`.

## Known limitations

- Old guest carts are not cleaned up.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-085 | [`cart.Cart`](../../06-database/tables/cart.md#db-085--cartcart) | A shopping cart of a guest session or a customer |
| DB-086 | [`cart.CartItem`](../../06-database/tables/cart.md#db-086--cartcartitem) | A variant and quantity in a cart |
| DB-087 | [`cart.WishlistItem`](../../06-database/tables/cart.md#db-087--cartwishlistitem) | A variant a customer saved for later |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `get_or_create_cart` | `cart/services.py` | — |
| `get_existing_cart` | `cart/services.py` | — |
| `missing_personal_text` | `cart/services.py` | Why this cart cannot be ordered yet, or "" when every text is there. |
| `pieces_by_variant` | `cart/services.py` | All pieces of each variant: with several texts, one product has several cart lines. |
| `get_cart_summary` | `cart/services.py` | Read cart and re-validate current prices and stock availability. |
| `add_or_update_cart_item` | `cart/services.py` | Set how many of a product there are, or with ``add`` put that many more in the cart. |
| `remove_cart_item` | `cart/services.py` | Take a product out of the cart: every line of it, or only ``line_id``. |
| `merge_guest_cart` | `cart/services.py` | Merge guest session cart items into the authenticated user's cart. |
| `handle_user_logged_in` | `cart/services.py` | — |
| `list_wishlist` | `cart/services.py` | — |
| `add_to_wishlist` | `cart/services.py` | — |
| `remove_from_wishlist` | `cart/services.py` | — |
| `save_cart_item_for_later` | `cart/services.py` | — |
| `get_cart_for_owner` | `cart/services.py` | — |
| `clear_cart_items` | `cart/services.py` | — |
| `purge_guest_carts` | `cart/services.py` | Delete guest carts (no account) untouched for ``older_than``, with their items and holds. |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-045](../../07-api/api-modules/cart.md#api-045--get-apiv1cart) | GET `/api/v1/cart/` | Public |
| [API-046](../../07-api/api-modules/cart.md#api-046--get-apiv1cartbadges) | GET `/api/v1/cart/badges/` | Public |
| [API-047](../../07-api/api-modules/cart.md#api-047--post-apiv1cartitems) | POST `/api/v1/cart/items/` | Public |
| [API-048](../../07-api/api-modules/cart.md#api-048--delete-apiv1cartitemsintvariant_id) | DELETE `/api/v1/cart/items/<int:variant_id>/` | Public |
| [API-049](../../07-api/api-modules/cart.md#api-049--post-apiv1cartitemsintvariant_idsave) | POST `/api/v1/cart/items/<int:variant_id>/save/` | Signed in |
| [API-351](../../07-api/api-modules/wishlist.md#api-351--get-apiv1wishlist) | GET `/api/v1/wishlist/` | Signed in |
| [API-352](../../07-api/api-modules/wishlist.md#api-352--post-apiv1wishlist) | POST `/api/v1/wishlist/` | Signed in |
| [API-353](../../07-api/api-modules/wishlist.md#api-353--delete-apiv1wishlistintvariant_id) | DELETE `/api/v1/wishlist/<int:variant_id>/` | Signed in |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| carts | — |
| cart items | — |
| wishlist items | — |

### Dependencies and tests

- **Uses:** [b2b](b2b.md), [catalog](catalog.md), [common](common.md), [integrations](integrations.md), [inventory](inventory.md), [shipping](shipping.md)
- **Used by:** [accounts](accounts.md), [checkout](checkout.md), [notifications](notifications.md), [orders](orders.md)
- **Tests** in `backend/cart/tests/`: `test_cart.py`, `test_delivery_estimate.py`, `test_personal_text.py`, `test_query_count.py`, `test_several_texts.py`

<!-- generated:end -->
