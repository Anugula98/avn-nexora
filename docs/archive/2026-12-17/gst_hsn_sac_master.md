> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# HSN & SAC Master Management

- `HSNCode` stores 4/6/8-digit numeric codes as strings to preserve leading zeros (`tax_categories` FK).
- `SACCode` stores 6-digit `99xxxx` service codes.
- Goods (`printer`, `scanner`, `filament`, `resin`, `accessory`, `spare_part`, `printed_product`) are restricted to `HSNCode`, while `service` is restricted to `SACCode`.
- All new records import as `pending` (`is_active=False`) until verified against official CBIC notifications.
