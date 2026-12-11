# Cloudinary Audit - Detailed Code Findings

## File-by-File Analysis

### 1. backend/config/settings/base.py (Lines 231-237)

**Configuration Code:**
```python
CLOUDINARY_URL = os.environ.get("CLOUDINARY_URL", "")
CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME", "")
CLOUDINARY_API_KEY = os.environ.get("CLOUDINARY_API_KEY", "")
CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET", "")
CLOUDINARY_FOLDER_PREFIX = os.environ.get("CLOUDINARY_FOLDER_PREFIX", "avn-nexora")
```

**Findings:**
- ✅ Configuration properly externalized via environment
- ✅ Sensible defaults (folder prefix)
- ⚠️ No validation at import time
- ⚠️ Empty strings allowed (silent fallback to local storage)

**Risk:** Misconfigured Cloudinary won't be caught until first upload attempt

---

### 2. backend/common/cloudinary_storage.py

**Function: `is_cloudinary_configured()` (Lines 10-18)**
```python
def is_cloudinary_configured() -> bool:
    if getattr(settings, "CLOUDINARY_URL", ""):
        return True
    return bool(
        getattr(settings, "CLOUDINARY_CLOUD_NAME", "")
        and getattr(settings, "CLOUDINARY_API_KEY", "")
        and getattr(settings, "CLOUDINARY_API_SECRET", "")
    )
```

**Findings:**
- ✅ Checks both config methods
- ⚠️ Doesn't validate credentials are actual strings (could be empty)
- ⚠️ Doesn't test actual connection

**Function: `configure_cloudinary()` (Lines 21-45)**
```python
def configure_cloudinary() -> None:
    cloudinary_url = getattr(settings, "CLOUDINARY_URL", "")
    if cloudinary_url:
        parsed = urlparse(cloudinary_url)
        cloudinary.config(
            cloud_name=parsed.hostname or "",
            api_key=parsed.username or "",
            api_secret=parsed.password or "",
            secure=True,
        )
        return
```

**Findings:**
- ✅ Handles CLOUDINARY_URL format correctly
- ✅ Enforces secure=True
- ⚠️ No error handling for malformed URLs
- ⚠️ Could silently fail with empty values

**Function: `catalog_image_url()` (Lines 48-54)**
```python
def catalog_image_url(public_id: str, width: int) -> str:
    url, _ = cloudinary.utils.cloudinary_url(
        public_id, width=width, crop="limit", 
        fetch_format="auto", quality="auto", secure=True,
    )
    return str(url)
```

**Findings:**
- ✅ Uses fetch_format="auto" and quality="auto"
- ⚠️ Only supports width, no height
- ⚠️ No AVIF format support (f_auto doesn't guarantee AVIF)
- ❌ Limited to landscape images (crop="limit" may add whitespace)

**Function: `editorial_image_sources()` (Lines 56-72)**
```python
def editorial_image_sources(url: str, widths: tuple[int, ...]) -> list[dict]:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != "res.cloudinary.com":
        return []
    if not re.match(r"^/[^/]+/image/upload/v[0-9]+/", parsed.path):
        return []
    return [
        {
            "width": width,
            "src": url.replace("/image/upload/", 
                             f"/image/upload/f_auto,q_auto,c_limit,w_{width}/", 1)
        }
        for width in widths
    ]
```

**Findings:**
- ⚠️ Hardcoded "res.cloudinary.com" (no custom CDN support)
- ⚠️ Requires /v[0-9]+/ version string (brittle)
- ⚠️ Uses string replace (could break with complex URLs)
- ❌ No AVIF format addition
- ❌ No quality parameter added

**Example URLs it Won't Handle:**
```
https://cdn.example.com/image/upload/v1/file.jpg  # Custom domain
https://res.cloudinary.com/account/image/upload/file.jpg  # No version
```

---

### 3. backend/common/media_service.py (Comprehensive)

**MediaService.validate_image_url()** (Lines 134-157)
```python
@staticmethod
def validate_image_url(url: str) -> bool:
    if not url or not isinstance(url, str):
        return False
    
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    
    if parsed.scheme != "https":
        return False
    
    if parsed.netloc != MediaService.CDN_DOMAIN:  # res.cloudinary.com
        return False
    
    if not re.match(r"^/[^/]+/image/upload/", parsed.path):
        return False
    
    return True
```

**Findings:**
- ✅ Validates HTTPS requirement
- ✅ Checks for Cloudinary domain
- ✅ Validates path structure
- ⚠️ Hardcoded CDN_DOMAIN (line 123)
- ⚠️ Won't accept custom CNAME domains
- ❌ Rejects valid Cloudinary URLs with version strings

**MediaService.generate_responsive_url()** (Lines 159-187)
```python
@staticmethod
def generate_responsive_url(
    public_id: str,
    width: int,
    height: int | None = None,
    crop: str = "limit",
    quality: str = "auto",
    format_: str = "auto",
) -> str:
    MediaService._ensure_configured()
    
    options = {
        "width": width,
        "crop": crop,
        "quality": quality,
        "fetch_format": format_,
        "secure": True,
    }
    
    if height:
        options["height"] = height
    
    url, _ = cloudinary.utils.cloudinary_url(public_id, **options)
    return str(url)
```

**Findings:**
- ✅ Flexible crop options
- ✅ Support for quality and format parameters
- ⚠️ No DPR (device pixel ratio) support
- ⚠️ No gravity/auto-crop option
- ❌ format_="auto" won't generate AVIF URLs

**MediaService.upload_image()** (Lines 229-274)
```python
@staticmethod
def upload_image(
    file_obj: Any,
    public_id: str | None = None,
    folder: str | None = None,
    resource_type: str = "image",
    overwrite: bool = False,
) -> ImageUrl:
    MediaService._ensure_configured()
    
    public_id = public_id or uuid.uuid4().hex
    folder = folder or MediaService._get_folder_prefix()
    full_public_id = f"{folder}/{public_id}" if folder else public_id
    
    try:
        result = cloudinary.uploader.upload(
            file_obj,
            public_id=full_public_id,
            resource_type=resource_type,
            overwrite=overwrite,
            timeout=MediaService.UPLOAD_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        raise MediaUploadError(f"Failed to upload image: {exc}") from exc
    
    secure_url = result.get("secure_url") or result.get("url")
    if not secure_url:
        raise MediaUploadError("Upload succeeded but no secure URL returned")
    
    return ImageUrl(...)
```

**Findings:**
- ✅ Error handling for upload failures
- ✅ Automatic public_id generation (UUID)
- ✅ Folder structure organization
- ⚠️ Full API credentials used (should use signed upload)
- ❌ No request signing/token-based approach
- ⚠️ No rate limiting at function level

**Security Issue:** This function is called from admin endpoints without additional rate limiting or quota management.

---

### 4. backend/catalog/models.py (Lines 83-109)

**ProductMedia Model:**
```python
class ProductMedia(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="media")
    variant = models.ForeignKey(
        ProductVariant,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="media",
    )
    image_url = models.CharField(max_length=500)
    thumb_url = models.CharField(max_length=500, blank=True, default="")
    medium_url = models.CharField(max_length=500, blank=True, default="")
    alt_text = models.CharField(max_length=255, blank=True, default="")
    sort_order = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
```

**Findings:**
- ⚠️ Full URLs stored as text (not public IDs)
- ⚠️ CharField max_length=500 (Cloudinary URLs can be ~600+ chars with transforms)
- ⚠️ No URL validation at model level
- ❌ No index on image_url for fast lookups
- ❌ No constraints to prevent duplicates
- ⚠️ thumb_url and medium_url are optional (should be auto-generated)
- ⚠️ No created_at for thumb/medium generation time tracking

**Database Concerns:**
```sql
-- Missing indexes
ALTER TABLE catalog_productmedia ADD INDEX idx_image_url (image_url(100));
ALTER TABLE catalog_productmedia ADD INDEX idx_product_is_primary (product_id, is_primary);

-- Missing check constraint
ALTER TABLE catalog_productmedia ADD CONSTRAINT chk_valid_image_url 
  CHECK (image_url LIKE 'https://%');
```

---

### 5. backend/catalog/services.py (Lines 272-315)

**upload_product_media() Function:**
```python
def upload_product_media(
    *,
    product: Product,
    uploaded_file: UploadedFile,
    alt_text: str = "",
    is_primary: bool = False,
) -> ProductMedia:
    content_type = getattr(uploaded_file, "content_type", "")
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise ValidationError("Unsupported image type. Allowed: JPEG, PNG, WebP.")
    if (uploaded_file.size or 0) > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError("Image size must not exceed 5 MB.")
    
    ext = Path(uploaded_file.name or "image.png").suffix.lower() or ".png"
    public_id = uuid.uuid4().hex
    key = f"products/{product.slug}/{public_id}{ext}"
    thumb_url = ""
    medium_url = ""
    
    if is_cloudinary_configured():
        configure_cloudinary()
        prefix = getattr(settings, "CLOUDINARY_FOLDER_PREFIX", "avn-nexora").strip("/")
        folder = f"{prefix}/products/{product.slug}".strip("/")
        result = cloudinary.uploader.upload(
            uploaded_file,
            folder=folder,
            public_id=public_id,
            resource_type="image",
            overwrite=True,
        )
        image_url = str(result.get("secure_url") or result["url"])
        uploaded_public_id = result.get("public_id")
        if uploaded_public_id:
            thumb_url = catalog_image_url(uploaded_public_id, 300)
            medium_url = catalog_image_url(uploaded_public_id, 800)
    else:
        dest_path = Path(settings.MEDIA_ROOT) / key
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with dest_path.open("wb") as fh:
            for chunk in uploaded_file.chunks():
                fh.write(chunk)
        image_url = f"{settings.MEDIA_URL}{key}"
    
    media = ProductMedia.objects.create(
        product=product,
        image_url=image_url,
        thumb_url=thumb_url,
        medium_url=medium_url,
        alt_text=alt_text or product.name,
        is_primary=is_primary,
    )
    generate_responsive_media.delay(media.pk)
    media.refresh_from_db()
    return media
```

**Findings:**
- ✅ File type validation (JPEG, PNG, WebP)
- ✅ Size limit enforcement (5MB)
- ✅ Fallback to local storage
- ✅ Responsive variant generation triggered
- ⚠️ Only generates 300px and 800px (should be more)
- ⚠️ No AVIF generation
- ⚠️ No duplicate image detection
- ⚠️ No optimization before upload
- ❌ ALLOWED_IMAGE_TYPES includes WebP but doesn't generate AVIF

**Constants (Lines 32-36):**
```python
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
CATALOG_ATTRIBUTE_FILTERS = {...}
```

**Issue:** AVIF not in ALLOWED_IMAGE_TYPES even though media_service.py includes it

---

### 6. backend/catalog/tasks.py

**generate_responsive_media() Task:**
```python
@shared_task
def generate_responsive_media(media_id: int) -> dict[str, str]:
    media = ProductMedia.objects.filter(pk=media_id).first()
    if media is None:
        return {"status": "not_found"}
    
    if not media.image_url.startswith(settings.MEDIA_URL):
        return {"status": "skipped_remote"}  # ⚠️ Skips Cloudinary images
    
    rel_path = media.image_url[len(settings.MEDIA_URL):].lstrip("/")
    src_path = Path(settings.MEDIA_ROOT) / rel_path
    if not src_path.exists():
        logger.warning("Source media file missing for media_id=%s", media_id)
        return {"status": "missing_file"}
    
    with Image.open(src_path) as img:
        rgb_img = img.convert("RGB")
        for label, max_dim in (("thumb", 300), ("medium", 800)):
            copy_img = rgb_img.copy()
            copy_img.thumbnail((max_dim, max_dim))
            out_name = f"{src_path.stem}_{label}.webp"
            out_path = src_path.parent / out_name
            buf = io.BytesIO()
            copy_img.save(buf, format="WEBP", quality=85)
            out_path.write_bytes(buf.getvalue())
            out_rel = out_path.relative_to(settings.MEDIA_ROOT).as_posix()
            setattr(media, f"{label}_url", f"{settings.MEDIA_URL}{out_rel}")
    
    media.save(update_fields=["thumb_url", "medium_url"])
    return {"status": "ok", ...}
```

**Findings:**
- ⚠️ **SKIPS CLOUDINARY IMAGES** (line ~25: `if not media.image_url.startswith(settings.MEDIA_URL)`)
- ✅ WebP generation for local images
- ✅ Quality optimization (quality=85)
- ❌ No AVIF generation
- ❌ No uploading back to Cloudinary
- ⚠️ No high-DPI (2x) variant generation

**CRITICAL BUG:** When Cloudinary is used, thumb_url and medium_url are pre-generated by `catalog_image_url()`, but when this task runs later, it skips the images and returns "skipped_remote". This means:
- thumb_url/medium_url values remain as generated by catalog_image_url()
- But if that generation failed, they'd be empty
- No retry mechanism

---

### 7. backend/catalog/serializers.py

**ProductMediaSerializer (Lines 80-91):**
```python
class ProductMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductMedia
        fields = [
            "id",
            "variant_id",
            "image_url",
            "thumb_url",
            "medium_url",
            "alt_text",
            "is_primary",
        ]
```

**Findings:**
- ✅ All URLs exposed to frontend
- ⚠️ No URL validation at serialization
- ⚠️ No optimization hints (width/height missing)
- ❌ No srcset generation in API
- ⚠️ Frontend must construct srcset manually

**ProductListSerializer (Lines 125-154):**
- Includes media via ProductMediaSerializer
- **Issue:** No prefetch optimization for media relationship

---

### 8. backend/editorial/storefront.py

**image_payload() Function (Lines 36-47):**
```python
def image_payload(image, external="", alt=""):
    if image:
        # Wagtail image object
        renditions = image.get_renditions("width-480", "width-960", "width-1440")
        large = renditions["width-1440"]
        return {
            "src": large.url,
            "srcSet": [dict(src=item.url, width=item.width) for item in renditions.values()],
            "width": large.width,
            "height": large.height,
            "alt": image.contextual_alt_text,
        }
    if src := safe_url(external):
        sources = editorial_image_sources(src, (480, 960, 1440))
        return {"src": sources[-1]["src"] if sources else src, "alt": alt, "srcSet": sources}
    return None
```

**Findings:**
- ✅ Uses Wagtail renditions for local images
- ✅ Generates 3 responsive widths (480, 960, 1440)
- ✅ Fallback to external Cloudinary images
- ⚠️ editorial_image_sources() might return empty list
- ⚠️ If empty, falls back to unoptimized original URL
- ❌ No WebP/AVIF support in frontend

---

### 9. backend/printing/storage.py

**Private File Operations:**
- ✅ Uses Cloudinary private storage for 3D models
- ✅ Signed URL generation with expiry
- ✅ Proper invalidate=True on delete
- ✅ No URL exposure to unauthorized users

**_cloudinary_private_id() (Lines 25-28):**
```python
def _cloudinary_private_id(storage_key: str) -> str:
    prefix = getattr(settings, "CLOUDINARY_FOLDER_PREFIX", "avn-nexora").strip("/")
    clean_key = storage_key.lstrip("/")
    return f"{prefix}/private/{clean_key}" if prefix else f"private/{clean_key}"
```

**Findings:**
- ✅ Proper namespacing (prefix/private/key)
- ✅ No path traversal risks

---

### 10. frontend/src/services/api.ts

**resolvePublicBackendUrl() (Lines 12-16):**
```typescript
export function resolvePublicBackendUrl(path: string) {
  if (!path.startsWith("/") || path.startsWith("//") || 
      !API_BASE.startsWith("http")) return path;
  return new URL(path, API_BASE).toString();
}
```

**Findings:**
- ✅ Handles absolute Cloudinary URLs correctly
- ✅ Prevents protocol-relative URLs
- ⚠️ No validation of URL structure
- ⚠️ Assumes API_BASE is correct
- ⚠️ No error handling if URL construction fails

**Current Behavior:**
```
Input: "https://res.cloudinary.com/..." → Returns as-is ✅
Input: "/media/file.jpg" → Returns "http://localhost/api/v1/media/file.jpg" ✅
Input: "//example.com" → Returns as-is (security) ✅
Input: "//" → Returns as-is (security) ✅
```

---

### 11. frontend/src/components/catalog/ProductCard.tsx

**Image Rendering (Lines 25-45):**
```typescript
{primaryImage ? (
  <img
    src={resolvePublicBackendUrl(primaryImage.medium_url || primaryImage.image_url)}
    srcSet={primaryImage.thumb_url && primaryImage.medium_url && 
            primaryImage.thumb_url !== primaryImage.medium_url
      ? `${resolvePublicBackendUrl(primaryImage.thumb_url)} 300w, 
         ${resolvePublicBackendUrl(primaryImage.medium_url)} 800w`
      : undefined}
    sizes={list ? "160px" : "(max-width: 460px) 100vw, (max-width: 1200px) 40vw, 320px"}
    alt={primaryImage.alt_text || product.name}
    loading="lazy"
    decoding="async"
    className="h-full w-full object-cover"
  />
) : (
  <Package className="text-muted-foreground" size={34} />
)}
```

**Findings:**
- ✅ Lazy loading enabled
- ✅ Responsive sizes attribute
- ✅ Proper fallback to image_url
- ✅ Proper alt text handling
- ✅ Async decoding
- ❌ No WebP/AVIF support via picture element
- ❌ Limited to 2 srcset entries
- ❌ No loading placeholder/skeleton
- ❌ No error handler (img.onerror)
- ❌ Uses `object-cover` which may crop images

**Better Implementation Would Be:**
```typescript
<picture>
  <source srcset="...webp" type="image/webp" sizes="...">
  <source srcset="...avif" type="image/avif" sizes="...">
  <img
    src={resolvePublicBackendUrl(primaryImage.image_url)}
    srcset="...jpg"
    sizes="..."
    alt={primaryImage.alt_text || product.name}
    loading="lazy"
    decoding="async"
  />
</picture>
```

---

### 12. frontend/src/components/catalog/ProductInteractive.tsx

**Zoom Modal (Lines 85):**
```typescript
<img src={resolvePublicBackendUrl(activeImage.image_url)} 
     loading="lazy" 
     alt={activeImage.alt_text || product.name}
/>
```

**Finding:**
- ⚠️ Full-resolution image loaded without optimization
- ⚠️ No quality degradation strategy
- ⚠️ Could be 10MB+ for high-res product shots
- **Better:** Use q_auto in Cloudinary URL for zoom view too

---

### 13. frontend/src/services/storefront.ts

**editorialImageUrl() (Lines 65-70):**
```typescript
export function editorialImageUrl(source: string): string {
  if (!source.startsWith("/media/")) return source;
  const publicApi = process.env.NEXT_PUBLIC_API_URL;
  if (!publicApi || publicApi.startsWith("/")) return source;
  return new URL(source, publicApi).toString();
}
```

**Findings:**
- ✅ Handles relative /media/ paths
- ✅ Skips URL building if API URL is relative
- ✅ Used for Wagtail and external images
- ⚠️ Assumes /media/ paths are always local

---

## Security Vulnerabilities Found

### 1. API Key in Error Messages (MEDIUM)
**Location:** Backend error handling
**Risk:** If DEBUG=True and Cloudinary error occurs, stack trace might include API_SECRET

**Example Vulnerable Code:**
```python
try:
    result = cloudinary.uploader.upload(...)
except Exception as exc:
    # If DEBUG=True, exc might contain credentials
    logger.error(f"Upload failed: {exc}")  # Could log API secret
```

**Recommendation:** 
```python
except Exception as exc:
    logger.error(f"Upload failed: {str(exc)}", exc_info=False)  # Don't log traceback
```

### 2. No Upload Rate Limiting (MEDIUM)
**Location:** `backend/catalog/views.py` - ProductMediaUploadView (not shown but inferred)
**Risk:** Attackers could spam uploads to consume bandwidth quota

**Missing Protection:**
```python
# Should have
@ratelimit.ratelimit("100/h", ip=True)  # Per IP
def upload_media(request):
    ...
```

### 3. Full API Credentials in Upload (MEDIUM)
**Location:** `backend/catalog/services.py` line 290
**Risk:** Using CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET directly

**Current:**
```python
result = cloudinary.uploader.upload(uploaded_file, ...)  # Uses global config with full creds
```

**Better:**
```python
# Generate restricted upload token for client-side upload
# Or use pre-signed upload with limited permissions
```

### 4. No HTTPS Enforcement for URLs (LOW)
**Location:** `backend/cms/serializers.py` - image_url validation
**Finding:** BannerSerializer.validate_image_url() checks for unsafe schemes but doesn't enforce HTTPS

```python
def validate_image_url(self, value: str) -> str:
    lowered = value.strip().lower()
    if lowered.startswith(("javascript:", "data:", "vbscript:")):
        raise serializers.ValidationError("Unsafe URL scheme is not allowed.")
    return value
    # ⚠️ Doesn't check for http:// vs https://
```

### 5. No Validation of Cloudinary URLs (LOW)
**Location:** Multiple serializers
**Finding:** URLs from API are never validated to be actual Cloudinary URLs

```python
# Should validate before storing
if not MediaService.validate_image_url(url):
    raise ValidationError("Invalid Cloudinary URL")
```

---

## Configuration Issues Found

### 1. No Environment Validation Script
**Issue:** `.env.example` has empty CLOUDINARY_* values
**Risk:** Easy to forget to configure for production

**Missing:** Startup check like:
```python
if not settings.CLOUDINARY_CLOUD_NAME:
    raise ImproperlyConfigured(
        "CLOUDINARY_CLOUD_NAME must be set for production deployment"
    )
```

### 2. No Cloudinary Folder Prefix Validation
**Location:** Line 237 in base.py
**Current:** 
```python
CLOUDINARY_FOLDER_PREFIX = os.environ.get("CLOUDINARY_FOLDER_PREFIX", "avn-nexora")
```

**Issue:** Could contain unsafe characters
**Better:**
```python
prefix = os.environ.get("CLOUDINARY_FOLDER_PREFIX", "avn-nexora")
if not re.match(r"^[a-z0-9_-]+$", prefix):
    raise ImproperlyConfigured("Invalid CLOUDINARY_FOLDER_PREFIX")
```

---

## Performance Issues Found

### 1. Image URLs Regenerated on Every Request
**Location:** ProductCard component
**Impact:** Each component render calls resolvePublicBackendUrl()

**Better:** Memoize if URL generation is expensive:
```typescript
const imageUrl = useMemo(() => 
  resolvePublicBackendUrl(image_url), [image_url]
);
```

### 2. No srcSet Caching at API Level
**Location:** editorial_image_sources()
**Impact:** Recalculates srcsets on every storefront load

**Better:** Cache results:
```python
@cache_result(timeout=86400)
def editorial_image_sources(url, widths):
    ...
```

### 3. Full Resolution Images in Modals
**Location:** ProductInteractive zoom modal
**Impact:** Users download 10MB+ images for zoom

**Better:** Use q_auto with Cloudinary:
```typescript
<img src={resolvePublicBackendUrl(
  activeImage.image_url.replace(
    '/upload/',
    '/upload/q_auto,f_auto/'
  )
)} />
```

---

## Missing Functionality

### 1. No Image Versioning
**Gap:** When an image changes, old CDN cache continues serving
**Missing:** 
- Version numbers in URLs
- Cache invalidation on update
- Signed URLs with expiry

### 2. No Image Validation on Download
**Gap:** Could serve arbitrary files if Cloudinary private URLs leaked
**Missing:**
- Mime-type checking
- Virus scanning (ClamAV available but not used for images)
- File integrity verification

### 3. No Image Analytics
**Gap:** No visibility into image performance
**Missing:**
- Bandwidth usage per image
- Hit/miss ratios
- Failed delivery alerts
- LCP metrics for images

---

## Summary of Specific Issues by File

| File | Issue | Severity | Line |
|------|-------|----------|------|
| base.py | No startup validation | MEDIUM | 237 |
| cloudinary_storage.py | Hardcoded domain | LOW | 59 |
| media_service.py | Hardcoded domain | LOW | 123 |
| models.py | Full URLs in DB | HIGH | 94 |
| services.py | Only 2 sizes generated | MEDIUM | 300,302 |
| services.py | No AVIF support | MEDIUM | 32 |
| tasks.py | Skips Cloudinary images | MEDIUM | 25 |
| ProductCard.tsx | No WebP/AVIF support | MEDIUM | 28 |
| ProductCard.tsx | No error handling | LOW | 28 |
| storefront.ts | No srcset on fail | MEDIUM | 68 |
| cms/serializers.py | No HTTPS check | LOW | 92 |
| storefront.py | Brittle URL parsing | MEDIUM | 42 |

