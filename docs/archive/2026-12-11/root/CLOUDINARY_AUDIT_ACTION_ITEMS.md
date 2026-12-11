# Cloudinary Integration Audit - Action Items

## Priority Breakdown

### CRITICAL (Implement Before Production - 2-3 days)

#### 1. Add AVIF Format Support to Frontend
**Current State:** AVIF defined in backend but never used
**Impact:** Modern browsers get AVIF (40% smaller), old browsers get WebP (25% smaller)
**Effort:** 2-3 hours

**Changes Needed:**

a) **Update ProductCard.tsx:**
```typescript
// BEFORE
<img src={...} srcSet="..." />

// AFTER
<picture>
  <source 
    srcSet={/* Generate AVIF URLs */} 
    type="image/avif" 
    sizes="..."
  />
  <source 
    srcSet={/* Generate WebP URLs */} 
    type="image/webp" 
    sizes="..."
  />
  <img 
    src={resolvePublicBackendUrl(primaryImage.image_url)}
    srcSet={/* Original JPEG URLs */}
    sizes="..."
    alt={primaryImage.alt_text}
  />
</picture>
```

b) **Backend: Extend serializer to include format variants**
```python
# catalog/serializers.py
class ProductMediaSerializer(ModelSerializer):
    @property
    def image_sources(self):
        base_id = self.get_public_id()
        return {
            'avif': catalog_image_url(base_id, width=800, format='avif'),
            'webp': catalog_image_url(base_id, width=800, format='webp'),
            'jpeg': catalog_image_url(base_id, width=800)
        }
```

c) **Update catalog_image_url() to support format parameter**
```python
def catalog_image_url(public_id: str, width: int, format: str = 'auto') -> str:
    if format != 'auto':
        format = f_specific_format  # cloudinary doesn't support f_avif directly
    # Use dpr_auto for high-DPI devices
```

**Testing:**
- Verify AVIF URLs work: `https://res.cloudinary.com/.../f_avif/image.jpg`
- Test in Chrome DevTools (Network tab shows format)
- Verify fallback chain works in Safari (no AVIF support)

---

#### 2. Implement Upload Security (Pre-signed URLs)
**Current State:** Admin endpoints use full API credentials
**Impact:** Prevents unauthorized uploads consuming quota
**Effort:** 4-5 hours

**Changes Needed:**

a) **Create signed upload endpoint**
```python
# catalog/views.py - NEW VIEW
class ProductMediaSignedUploadView(APIView):
    permission_classes = [RBACPermission('product_manager')]
    
    def post(self, request):
        # Generate restricted upload token
        # Token valid for 24 hours, single upload only
        timestamp = int(time.time())
        signature = cloudinary.utils.sign_request(
            {
                'timestamp': timestamp,
                'folder': 'avn-nexora/products',
                'eager': 'w_300,h_300,c_fill|w_800,h_800,c_fill',  # Auto-generate sizes
                'resource_type': 'image',
            },
            settings.CLOUDINARY_API_SECRET
        )
        return Response({
            'upload_url': 'https://api.cloudinary.com/v1_1/{}/image/upload'.format(
                settings.CLOUDINARY_CLOUD_NAME
            ),
            'api_key': settings.CLOUDINARY_API_KEY,
            'timestamp': timestamp,
            'signature': signature,
            'folder': 'avn-nexora/products'
        })
```

b) **Frontend: Use signed upload**
```typescript
// Use Cloudinary Upload Widget (browser-based)
// Or direct POST to signed URL
const formData = new FormData();
formData.append('file', file);
formData.append('upload_preset', 'preset_name');  // If using public mode
formData.append('api_key', token.api_key);
formData.append('timestamp', token.timestamp);
formData.append('signature', token.signature);

await fetch(token.upload_url, { method: 'POST', body: formData });
```

**Testing:**
- Verify upload without API secret works
- Verify token expiry prevents late uploads
- Verify folder restriction works

**Security Benefit:** API secret never leaves backend

---

#### 3. Add Image URL Validation Migration
**Current State:** URLs not validated, could have typos or old format
**Impact:** Catch broken images before they reach frontend
**Effort:** 3-4 hours

**Changes Needed:**

a) **Create validation migration**
```python
# catalog/migrations/0002_validate_image_urls.py
def validate_all_urls(apps, schema_editor):
    ProductMedia = apps.get_model('catalog', 'ProductMedia')
    invalid = []
    
    for media in ProductMedia.objects.all():
        if not MediaService.validate_image_url(media.image_url):
            invalid.append(media)
            # Could auto-fix or flag for manual review
            
    if invalid:
        raise ValueError(
            f"Found {len(invalid)} invalid image URLs. "
            "Please fix URLs before migration."
        )
```

b) **Add URL validator to model**
```python
# catalog/models.py
from django.core.validators import URLValidator

class ProductMedia(models.Model):
    image_url = CharField(
        max_length=500,
        validators=[
            URLValidator(schemes=['https']),
            # Custom validator
            lambda u: MediaService.validate_image_url(u) 
                or (_ for _ in ()).throw(ValidationError("Invalid Cloudinary URL"))
        ]
    )
```

c) **Management command to fix URLs**
```python
# catalog/management/commands/fix_image_urls.py
class Command(BaseCommand):
    def handle(self, *args, **options):
        for media in ProductMedia.objects.all():
            if not MediaService.validate_image_url(media.image_url):
                # Try to repair
                fixed = MediaService.repair_image_url(media.image_url)
                if fixed:
                    media.image_url = fixed
                    media.save()
                    self.stdout.write(f"Fixed {media.id}")
                else:
                    self.stdout.write(f"MANUAL REVIEW: {media.id}")
```

**Testing:**
- Run on staging first
- Verify all Cloudinary URLs pass validation
- Check for any local /media/ URLs (should be migrated to Cloudinary)

---

#### 4. Add Rate Limiting to Upload Endpoint
**Current State:** No protection against upload spam
**Impact:** Prevent quota exhaustion attacks
**Effort:** 1-2 hours

**Changes Needed:**

a) **Apply rate limit decorator**
```python
# catalog/views.py
from django_ratelimit.decorators import ratelimit

class ProductMediaUploadView(APIView):
    @ratelimit.ratelimit("20/h", ip=True)  # Per IP: 20 uploads/hour
    def post(self, request, *args, **kwargs):
        # Existing code
```

b) **Add user-based limit**
```python
# Check daily quota
user_uploads_today = AuditLog.objects.filter(
    actor=request.user,
    action='media_upload',
    created_at__date=date.today()
).count()

if user_uploads_today >= 100:  # Daily limit
    return Response({'detail': 'Daily upload quota exceeded'}, status=429)
```

c) **Monitor Cloudinary usage**
```python
# settings.py
CLOUDINARY_UPLOAD_LIMITS = {
    'per_minute': 10,
    'per_hour': 100,
    'per_day': 500,
    'per_month': 5000,
}
```

**Testing:**
- Verify 429 response after limit
- Verify quota resets correctly
- Check rate limit headers included

---

### HIGH PRIORITY (Implement This Quarter - 1-2 weeks)

#### 5. Refactor ProductMedia Schema
**Current State:** Stores full URLs in DB (inefficient, brittle)
**Impact:** Better performance, easier maintenance, reduced DB size
**Effort:** 8-10 hours

**Changes Needed:**

a) **Create new migration**
```python
# catalog/migrations/0003_productmedia_public_id.py

def migrate_urls_to_public_ids(apps, schema_editor):
    ProductMedia = apps.get_model('catalog', 'ProductMedia')
    
    for media in ProductMedia.objects.all():
        # Extract public ID from URL
        public_id = MediaService.get_public_id_from_url(media.image_url)
        if public_id:
            media.public_id = public_id
            media.save()

class Migration(migrations.Migration):
    operations = [
        migrations.AddField(
            model_name='productmedia',
            name='public_id',
            field=models.CharField(max_length=255, blank=True),
        ),
        migrations.AddField(
            model_name='productmedia',
            name='width',
            field=models.IntegerField(null=True),
        ),
        migrations.AddField(
            model_name='productmedia',
            name='height',
            field=models.IntegerField(null=True),
        ),
        migrations.RunPython(migrate_urls_to_public_ids),
        # Then can remove image_url, thumb_url, medium_url
    ]
```

b) **Update model**
```python
# catalog/models.py
class ProductMedia(models.Model):
    product = ForeignKey(Product, on_delete=models.CASCADE)
    variant = ForeignKey(ProductVariant, null=True, blank=True, on_delete=models.SET_NULL)
    public_id = CharField(max_length=255)  # Only store public_id
    width = IntegerField(null=True)
    height = IntegerField(null=True)
    alt_text = CharField(max_length=255, blank=True)
    is_primary = BooleanField(default=False)
    created_at = DateTimeField(auto_now_add=True)
    
    @property
    def image_url(self):
        """Generate URL on-demand"""
        return catalog_image_url(self.public_id, width=1200)
    
    @property
    def thumb_url(self):
        """Generate 300px variant"""
        return catalog_image_url(self.public_id, width=300)
    
    @property
    def medium_url(self):
        """Generate 800px variant"""
        return catalog_image_url(self.public_id, width=800)
```

c) **Update serializer to handle both old and new**
```python
# catalog/serializers.py
class ProductMediaSerializer(ModelSerializer):
    image_url = SerializerMethodField()
    thumb_url = SerializerMethodField()
    medium_url = SerializerMethodField()
    
    def get_image_url(self, obj):
        # Will use property or fall back to old CharField
        return obj.image_url
```

**Benefits:**
- DB size reduced by ~60%
- Easier to regenerate all URLs if Cloudinary format changes
- Proper relationship to Cloudinary assets
- Can implement versioning/auditing

**Testing:**
- Verify property access returns correct URLs
- Test old/new data coexistence
- Verify API responses unchanged

---

#### 6. Implement Image Error Handling
**Current State:** No fallback for broken images
**Impact:** Users see broken image icons instead of graceful degradation
**Effort:** 3-4 hours

**Changes Needed:**

a) **Backend: Add validation endpoint**
```python
# catalog/views.py - NEW
class ImageHealthCheckView(APIView):
    def post(self, request):
        """Check if Cloudinary URLs are accessible"""
        urls = request.data.get('urls', [])
        results = {}
        
        for url in urls:
            try:
                response = requests.head(url, timeout=5)
                results[url] = {'status': response.status_code}
            except Exception as e:
                results[url] = {'error': str(e)}
        
        return Response(results)
```

b) **Frontend: Add error handling**
```typescript
// ProductCard.tsx
const [imageFailed, setImageFailed] = useState(false);

const handleImageError = () => {
    setImageFailed(true);
    // Could fallback to placeholder or placeholder image
};

<img
    src={resolvePublicBackendUrl(primaryImage.medium_url)}
    onError={handleImageError}
/>

{imageFailed && (
    <div className="bg-muted flex items-center justify-center">
        <Package size={34} />
    </div>
)}
```

c) **Frontend: Add loading state**
```typescript
const [imageLoading, setImageLoading] = useState(true);

<div className="bg-muted">
    {imageLoading && <Skeleton className="h-full w-full" />}
    <img onLoad={() => setImageLoading(false)} />
</div>
```

d) **Monitoring: Alert on delivery failures**
```python
# settings.py
IMAGE_DELIVERY_ALERTING = {
    'enabled': True,
    'threshold': 0.05,  # Alert if >5% of images fail
    'check_interval': 300,  # Every 5 minutes
}
```

**Testing:**
- Simulate 404 responses
- Verify placeholder displays
- Check monitoring alerts

---

#### 7. Add Responsive Widths Strategy
**Current State:** Only 300px and 800px generated
**Impact:** Optimal image sizing for all device widths
**Effort:** 4-6 hours

**Changes Needed:**

a) **Define standard widths**
```python
# settings.py
IMAGE_RESPONSIVE_WIDTHS = (
    300,    # Mobile thumbnail
    480,    # Mobile detail
    600,    # Small desktop
    800,    # Tablet detail
    1200,   # Desktop detail
    1600,   # Desktop large
    2000,   # 2x high-DPI
)
```

b) **Update serializer to include multiple widths**
```python
# catalog/serializers.py
class ProductMediaSerializer(ModelSerializer):
    image_sources = SerializerMethodField()
    
    def get_image_sources(self, obj):
        """Return srcset for all widths and formats"""
        from settings import IMAGE_RESPONSIVE_WIDTHS
        
        sources = {}
        for width in IMAGE_RESPONSIVE_WIDTHS:
            sources[f'{width}w'] = {
                'jpeg': catalog_image_url(obj.public_id, width, format='jpeg'),
                'webp': catalog_image_url(obj.public_id, width, format='webp'),
                'avif': catalog_image_url(obj.public_id, width, format='avif'),
            }
        return sources
```

c) **Frontend: Use srcset properly**
```typescript
// ProductCard.tsx
const srcset = primaryImage.image_sources['800w'];

<picture>
    <source srcSet={srcset.avif} type="image/avif" />
    <source srcSet={srcset.webp} type="image/webp" />
    <img srcSet={srcset.jpeg} />
</picture>
```

d) **Optimize sizes attribute**
```typescript
sizes={
    list 
        ? "(max-width: 640px) 160px, 200px"
        : "(max-width: 460px) 100vw, (max-width: 1200px) 40vw, 320px"
}
```

**Testing:**
- Verify srcset URLs are generated
- Test image selection at different viewport sizes
- Verify format selection with DevTools

---

#### 8. Custom Domain Support
**Current State:** Hardcoded "res.cloudinary.com"
**Impact:** Support for custom CDN CNAME domains
**Effort:** 2-3 hours

**Changes Needed:**

a) **Add CDN configuration**
```python
# settings.py
CLOUDINARY_CDN_DOMAIN = os.environ.get(
    'CLOUDINARY_CDN_DOMAIN',
    'res.cloudinary.com'  # Can be "cdn.example.com"
)
```

b) **Update validators**
```python
# media_service.py
@staticmethod
def validate_image_url(url: str) -> bool:
    parsed = urlparse(url)
    
    if parsed.scheme != "https":
        return False
    
    # Allow configured CDN domain
    allowed_domains = [
        settings.CLOUDINARY_CDN_DOMAIN,
        'res.cloudinary.com',  # Always support standard
    ]
    
    if parsed.netloc not in allowed_domains:
        return False
    
    # Rest of validation...
```

c) **Update URL generation**
```python
def catalog_image_url(public_id: str, width: int) -> str:
    url, _ = cloudinary.utils.cloudinary_url(
        public_id,
        cdn_subdomain=getattr(settings, 'CLOUDINARY_CDN_DOMAIN', None),
        secure=True,
        **other_options
    )
    return str(url)
```

**Testing:**
- Test with custom domain in env
- Verify URL structure
- Test fallback to standard domain

---

### MEDIUM PRIORITY (Next Quarter - 2-4 weeks)

#### 9. Wagtail Cloudinary Backend
**Current State:** Wagtail images stored locally
**Impact:** Reduce server storage, improve CDN delivery
**Effort:** 6-8 hours

**Implementation:**
- Install `wagtail-cloudinary` package
- Configure Wagtail to use Cloudinary for image storage
- Migrate existing images to Cloudinary
- Set up automatic URL rewriting

---

#### 10. Image Analytics & Monitoring
**Current State:** No visibility into image performance
**Impact:** Identify problems and optimize
**Effort:** 4-5 hours

**Implementation:**
- Set up Cloudinary analytics
- Create dashboard showing bandwidth usage
- Alert on 404s and failed deliveries
- Track LCP metrics per image

---

#### 11. CDN Pre-warming Strategy
**Current State:** Cold start for new images
**Impact:** Faster first request
**Effort:** 2-3 hours

**Implementation:**
```python
@shared_task
def prewarm_image_cdn(public_id: str, widths: tuple = (480, 1200)):
    """Trigger CDN cache for new images"""
    for width in widths:
        url = catalog_image_url(public_id, width)
        # Trigger fetch to warm cache
        requests.head(url)
```

---

## Implementation Timeline

```
Week 1 (CRITICAL):
  Day 1-2: AVIF format support
  Day 2-3: Upload security (pre-signed URLs)
  Day 3-4: Image URL validation migration
  Day 4-5: Rate limiting

Week 2 (HIGH):
  Day 1-2: ProductMedia schema refactor
  Day 2-3: Image error handling
  Day 3-4: Responsive widths strategy
  Day 4-5: Custom domain support

Week 3-4 (MEDIUM):
  Wagtail integration
  Analytics setup
  CDN pre-warming
```

## Testing Checklist

### After Each Change:
- [ ] Unit tests pass
- [ ] Integration tests pass
- [ ] Manual testing on staging
- [ ] Cross-browser testing (Chrome, Firefox, Safari, Edge)
- [ ] Mobile device testing
- [ ] Network throttling tests (3G, 4G)
- [ ] Image quality verification

### Before Production:
- [ ] All CRITICAL items implemented
- [ ] Load testing at expected traffic
- [ ] Cloudinary quota monitoring active
- [ ] Monitoring/alerting configured
- [ ] Rollback plan documented
- [ ] Security review complete
- [ ] Performance benchmarking done

## Rollback Plan

If issues occur:

1. **For URL Schema Change:**
   - Keep old CharField fields populated
   - Fallback code can read from old columns
   - Revert migration if needed

2. **For Upload Security:**
   - Keep old signed upload endpoint functional
   - Gradual rollout to 10%, 50%, 100% of users

3. **For Frontend Format Support:**
   - Feature-detect AVIF/WebP support
   - Graceful fallback to JPEG
   - No hard requirement for formats

## Success Metrics

- [ ] AVIF adoption: >90% of modern browsers served AVIF
- [ ] WebP adoption: >95% of browsers served WebP
- [ ] Image optimization: >40% smaller median file size
- [ ] Delivery reliability: <0.1% 404 rate
- [ ] Security: Zero unauthorized uploads
- [ ] Performance: LCP < 2.5s with optimized images

