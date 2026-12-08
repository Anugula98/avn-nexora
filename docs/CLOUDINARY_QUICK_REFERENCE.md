# Cloudinary Media Integration - Quick Reference

## At a Glance

**Problem**: Images broken because frontend requests from `asset.cloudinary.com` (returns HTML)  
**Solution**: Use `res.cloudinary.com` with proper optimization through MediaService + OptimizedImage  
**Status**: Complete implementation provided, ready to deploy

---

## For Backend Developers

### Validating URLs

```python
from common.media_service import MediaService

# Check if URL is valid
if MediaService.validate_image_url(url):
    # Safe to use
    pass
```

### Generating Optimized URLs

```python
from common.media_service import MediaService

# Generate responsive URL with optimization
url = MediaService.generate_responsive_url(
    public_id="sample",
    width=800,
    height=600,
)
# Returns: https://res.cloudinary.com/.../image/upload/f_auto,q_auto,w_800,h_600/sample.jpg
```

### Generating Responsive Srcset

```python
from common.media_service import MediaService

srcset = MediaService.generate_srcset("sample", widths=(300, 600, 1200))
# Returns: {
#     "300w": "https://res.cloudinary.com/.../image/upload/f_auto,q_auto,w_300/sample.jpg",
#     "600w": "https://res.cloudinary.com/.../image/upload/f_auto,q_auto,w_600/sample.jpg",
#     "1200w": "https://res.cloudinary.com/.../image/upload/f_auto,q_auto,w_1200/sample.jpg",
# }
```

### Uploading Images

```python
from common.media_service import MediaService

result = MediaService.upload_image(
    file_obj,
    public_id="my-image",
    folder="products/variants",
)
# result.secure_url: https://res.cloudinary.com/.../image/upload/my-image.jpg
# result.width: 1200
# result.height: 800
```

### Repairing Database Records

```bash
# Preview repairs (safe, doesn't modify database)
python manage.py repair_cloudinary_urls --dry-run

# Apply repairs
python manage.py repair_cloudinary_urls

# Verbose output
python manage.py repair_cloudinary_urls --verbose
```

---

## For Frontend Developers

### Basic Image Usage

```typescript
import { OptimizedImage } from "@/components/media";

<OptimizedImage
  src="https://res.cloudinary.com/.../image/upload/sample.jpg"
  alt="Product image"
  width={400}
  height={300}
/>
```

### With Lazy Loading (Default)

```typescript
<OptimizedImage
  src={product.media[0]?.image_url}
  alt="Product variant"
  lazy={true}  // Default
/>
```

### Priority Images (Hero/Above-the-fold)

```typescript
<OptimizedImage
  src={heroImage.url}
  alt="Hero banner"
  priority={true}
  width={1200}
  height={400}
/>
```

### With Fallback Image

```typescript
<OptimizedImage
  src={product.media[0]?.image_url}
  alt="Product"
  fallback="/images/placeholder.jpg"
/>
```

### With Skeleton Loading

```typescript
<OptimizedImage
  src={product.media[0]?.image_url}
  alt="Product"
  showSkeleton={true}
/>
```

### Advanced: Custom Responsive Widths

```typescript
<OptimizedImage
  src={product.media[0]?.image_url}
  alt="Product"
  widths={[200, 400, 600, 800]}  // Custom widths
  objectFit="contain"
  objectPosition="top-left"
/>
```

### Advanced: Picture Element for Format Control

```typescript
import { PictureImage } from "@/components/media";

<PictureImage
  src={product.media[0]?.image_url}
  alt="Product"
  usePicture={true}
/>
```

---

## URL Validation Rules

✅ **Valid URLs** must have:
- Protocol: `https://` (required)
- Domain: `res.cloudinary.com` (required)
- Path: `/image/upload/` (required)

❌ **Invalid URLs** will be rejected:
- `asset.cloudinary.com` → ❌ Wrong domain
- `assets.cloudinary.com` → ❌ Wrong domain
- `http://res.cloudinary.com/...` → ❌ Wrong protocol
- `https://res.cloudinary.com/raw/...` → ❌ Wrong path

---

## Configuration

### Environment Variables

```bash
CLOUDINARY_CLOUD_NAME=your-cloud-name
CLOUDINARY_API_KEY=your-public-key
CLOUDINARY_API_SECRET=your-secret-key
```

### Verify Configuration

```bash
python manage.py shell
>>> from common.media_service import MediaService
>>> MediaService.is_configured()
True
```

---

## Running Tests

### Backend Tests

```bash
# MediaService tests
pytest backend/common/tests/test_media_service.py -v

# Repair command tests
pytest backend/common/tests/test_repair_command.py -v

# All common app tests
pytest backend/common/tests/ -v
```

### Frontend Tests

```bash
# OptimizedImage component tests
npm test -- src/components/media/OptimizedImage.test.tsx

# Watch mode
npm test -- src/components/media/OptimizedImage.test.tsx --watch
```

---

## Troubleshooting

### "Invalid Cloudinary URL"

**Problem**: Component warns about invalid URL  
**Solution**: Verify URL starts with `https://res.cloudinary.com/` and contains `/image/upload/`

### "Image Failed to Load"

**Problem**: Image shows error placeholder  
**Solution**:
1. Check browser Network tab for actual URL
2. Verify URL is from `res.cloudinary.com` (not `asset.cloudinary.com`)
3. Check response headers show `Content-Type: image/*`
4. Provide fallback image with `fallback` prop

### "Cloudinary Not Configured"

**Problem**: Backend throws MediaConfigurationError  
**Solution**:
```bash
# Check environment variables
echo $CLOUDINARY_CLOUD_NAME
echo $CLOUDINARY_API_KEY
echo $CLOUDINARY_API_SECRET

# Verify they're set correctly
python manage.py shell
>>> from common.media_service import MediaService
>>> MediaService.is_configured()
```

### Database Repair Fails

**Problem**: repair_cloudinary_urls command errors  
**Solution**:
1. Run with `--dry-run` first to preview
2. Add `--verbose` for detailed output
3. Check Cloudinary is configured
4. Verify database connection

---

## Common Patterns

### Product Card Component

```typescript
import { OptimizedImage } from "@/components/media";

export function ProductCard({ product }) {
  return (
    <div>
      <OptimizedImage
        src={product.media[0]?.image_url}
        alt={product.title}
        width={300}
        height={300}
        fallback="/images/product-placeholder.jpg"
      />
      <h3>{product.title}</h3>
    </div>
  );
}
```

### Product Gallery

```typescript
export function ProductGallery({ product }) {
  return (
    <div>
      {product.media.map((media) => (
        <OptimizedImage
          key={media.id}
          src={media.image_url}
          alt={`${product.title} - ${media.alt_text}`}
          width={600}
          height={400}
          lazy={true}
        />
      ))}
    </div>
  );
}
```

### Hero Banner

```typescript
export function HeroBanner({ image }) {
  return (
    <OptimizedImage
      src={image.url}
      alt={image.alt_text}
      width={1200}
      height={400}
      priority={true}
      showSkeleton={true}
    />
  );
}
```

---

## Performance Tips

1. **Hero Images**: Use `priority={true}` to improve LCP
2. **Below-the-fold**: Use `lazy={true}` (default) to defer loading
3. **Thumbnails**: Use smaller `widths` like `[150, 300]`
4. **Responsive**: Let Cloudinary handle format with `f_auto`
5. **Quality**: Trust `q_auto` for device-aware optimization

---

## Security Checklist

- ✅ API secrets never exposed to frontend
- ✅ Only HTTPS URLs from res.cloudinary.com
- ✅ No inline Cloudinary credentials
- ✅ Proper error handling (no stack traces to client)
- ✅ Input validation on all URLs

---

## Deployment Checklist

- [ ] Deploy backend MediaService
- [ ] Deploy repair command
- [ ] Run repair command: `python manage.py repair_cloudinary_urls --dry-run`
- [ ] Review repairs and apply: `python manage.py repair_cloudinary_urls`
- [ ] Deploy frontend OptimizedImage component
- [ ] Update components to use OptimizedImage
- [ ] Test images load correctly
- [ ] Monitor Cloudinary metrics
- [ ] Validate responsive images on mobile

---

## Resources

- **Backend**: `backend/common/media_service.py`
- **Frontend**: `frontend/src/components/media/OptimizedImage.tsx`
- **Repair Command**: `backend/common/management/commands/repair_cloudinary_urls.py`
- **Full Documentation**: `docs/cloudinary-integration.md`
- **Audit Report**: `docs/media-integration-audit.md`

---

## Quick Links

- [Cloudinary Documentation](https://cloudinary.com/documentation)
- [Cloudinary URL Structure](https://cloudinary.com/documentation/cloudinary_url_structure)
- [Responsive Images Guide](https://developer.mozilla.org/en-US/docs/Learn/HTML/Multimedia_and_embedding/Responsive_images)

---

**Last Updated**: December 7, 2024  
**Version**: 1.0  
**Status**: Ready for Production
