> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Pictures: admin guide

Pictures live in Django admin under **Pictures**. A replaced picture gets a new address, so visitors see it within about a minute without a code change or a redeploy.

| To change | Go to |
|---|---|
| A category tile | Categories > the category > **Pictures** tab > upload, tick **Main picture** |
| A product's gallery | Products > the product > **Pictures** tab. Choose a variant for a picture of one colour or size |
| A brand logo | Brands > the brand > **Pictures** tab |
| The picture shown when a link is shared | Where Pictures Are Used > Add > Website picture: **Link preview (1200 x 630)**, tick **Main picture** |
| One picture everywhere it is used | Picture Library > the picture > upload a new file |

- Setting a main picture moves the flag from the previous one.
- A picture that is in use cannot be deleted from the library. Remove it where it is used first.
- Uploads need Cloudinary credentials on the server (see `cloudinary_configuration.md`) and are limited to 10 MB.
- A category without a picture shows an icon.
- `import_media_csv` still accepts `media_assets`, `product_media`, `variant_media`, `category_media` and `brand_media`; the last four now fill `MediaLink`.
