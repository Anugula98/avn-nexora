# Media data model

| Django model | Table | Purpose |
| --- | --- | --- |
| `MediaAsset` | `media_assets` | One picture, video or file: address, size, alt text |
| `MediaLink` | `media_links` | Where a picture is used: product, variant, category, brand or website |

See `media_architecture.md` for the rules. New, uploaded and deleted assets are recorded in the audit log (`audit.AuditLog`).
