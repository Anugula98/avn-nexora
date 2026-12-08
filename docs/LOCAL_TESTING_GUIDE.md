# Local Development Guide: Razorpay & Delhivery Testing

This guide walks you through setting up and testing payment (Razorpay) and shipping (Delhivery) integrations locally without production credentials.

---

## Table of Contents

1. [Quick Start (Fake Providers)](#quick-start-fake-providers)
2. [Razorpay Test Mode](#razorpay-test-mode)
3. [Delhivery Test Mode](#delhivery-test-mode)
4. [Provider Selection & Environment Variables](#provider-selection--environment-variables)
5. [Testing Workflows](#testing-workflows)
6. [Debugging & Logs](#debugging--logs)

---

## Quick Start (Fake Providers)

For fastest local development without any credentials:

```bash
# 1. Copy environment template
cp .env.example .env

# 2. Keep default fake providers (already configured)
# DELIVERY_PROVIDER=fake (default)
# RAZORPAY_KEY_ID= (empty - triggers FakePaymentProvider)
# RAZORPAY_KEY_SECRET= (empty)

# 3. Run the application
docker-compose up

# 4. Frontend accessible at: http://localhost:3000
# 5. Backend admin at: http://localhost:8000/admin
# 6. Wagtail CMS at: http://localhost:8000/wagtail-admin/
```

**What you get:**
- Instant payment confirmations (no waiting for gateway)
- Instant shipping rate quotes
- Deterministic test data for reproducible testing
- No authentication needed

---

## Razorpay Test Mode

### Why Test with Real Razorpay Sandbox?

1. **Realistic UX**: See the actual Razorpay checkout modal
2. **Webhook Testing**: Test order confirmation via real webhooks
3. **Sandbox Isolated**: Uses test credentials, never charges real money

### Setup Steps

#### 1. Get Razorpay Test Credentials

1. Go to https://dashboard.razorpay.com/
2. Sign up or log in
3. Navigate to **Settings → API Keys**
4. Copy your **Key ID** (starts with `rzp_test_`)
5. Copy your **Key Secret**
6. For webhooks, navigate to **Settings → Webhooks** and generate a secret

#### 2. Update `.env` File

```bash
# In .env, uncomment and add your Razorpay test credentials:
RAZORPAY_KEY_ID=rzp_test_xxx...
RAZORPAY_KEY_SECRET=xxx...
RAZORPAY_WEBHOOK_SECRET=xxx...
```

#### 3. Restart Django Backend

```bash
# If running locally:
python manage.py runserver

# If using Docker:
docker-compose restart backend
```

#### 4. Test Payment Flow

1. Add items to cart at http://localhost:3000/shop
2. Proceed to checkout
3. At payment step, you'll see **Razorpay Test Checkout**
4. Use test card: `4111 1111 1111 1111`
   - **Expiry**: Any future date (e.g., 12/27)
   - **CVV**: Any 3 digits (e.g., 123)
   - **Name**: Any text
5. Click **Pay** to simulate payment success

#### 5. Verify Payment Created

Check the backend:

```bash
# In Django admin: http://localhost:8000/admin/orders/payment/
# You should see a new Payment record with:
# - provider: "razorpay"
# - status: "completed"
# - razorpay_payment_id: "pay_xxx..."
```

#### 6. Test Webhook (Optional)

Razorpay test sandbox webhooks require a public URL. For local testing:

**Option A: Use ngrok to expose local server**

```bash
# Install ngrok: https://ngrok.com/download
ngrok http 8000

# This gives you a public URL, e.g., https://abc123.ngrok.io
# In Razorpay Dashboard:
# - Settings → Webhooks
# - Add Webhook URL: https://abc123.ngrok.io/api/v1/webhooks/razorpay/
# - Select event: payment.authorized
```

**Option B: Manually trigger webhook (for development)**

```bash
# In Django shell:
python manage.py shell
>>> from orders.models import Payment
>>> from integrations.payment import RazorpayPaymentProvider
>>> provider = RazorpayPaymentProvider(key_id='...', key_secret='...')
>>> # Payment will auto-confirm on order creation; webhook is optional in dev
```

---

## Delhivery Test Mode

### Why Test with Real Delhivery API?

1. **Realistic Rates**: Get actual shipping quotes (₹70-150 vs ₹99-200 for Shiprocket)
2. **Serviceability Checks**: Test PIN code coverage
3. **Free Tier**: Generous free credits for testing
4. **Lower Rates**: Often cheaper than Shiprocket for India domestic

### Setup Steps

#### 1. Get Delhivery API Key

1. Go to https://www.delhivery.com/parcel-panel/
2. Sign up or log in with your mobile number
3. Verify OTP
4. Navigate to **Settings → API Keys**
5. Generate or copy your API Key

#### 2. Update `.env` File

```bash
# In .env:
DELIVERY_PROVIDER=delhivery
DELHIVERY_API_KEY=your-api-key-here
```

#### 3. Restart Django Backend

```bash
docker-compose restart backend
```

#### 4. Test Shipping Flow

1. Add items to cart at http://localhost:3000/shop
2. Proceed to checkout
3. At shipping step, enter a valid India PIN code (e.g., `110001` for Delhi)
4. You should see real Delhivery shipping rates:
   - **Standard (3-5 days)**: ₹70-80
   - **Express (1-2 days)**: ₹120-150
5. Select a rate and proceed

#### 5. Verify Shipment Created

Check the backend:

```bash
# In Django admin: http://localhost:8000/admin/orders/shipment/
# You should see a Shipment record with:
# - provider: "delhivery"
# - status: "created"
# - awb: "REAL-AWB-NUMBER" (from Delhivery API)
```

#### 6. Test Tracking

After shipment creation:

```bash
# In Django admin, click the shipment
# View the AWB number
# Go to https://www.delhivery.com/ and search the AWB
# You'll see real tracking information from Delhivery test API
```

---

## Provider Selection & Environment Variables

### Payment Providers

| Env Var | Behavior |
|---------|----------|
| **RAZORPAY_KEY_ID not set** | Uses `FakePaymentProvider` (instant, no credentials) |
| **RAZORPAY_KEY_ID set** | Uses `RazorpayPaymentProvider` (real Razorpay API) |
| **REQUIRE_RAZORPAY=1** | Errors if Razorpay credentials not found (enforced) |

### Shipping Providers

| DELIVERY_PROVIDER | Requirement | Use Case |
|------------------|-------------|----------|
| **fake** (default) | None | Instant testing, CI/CD, demos |
| **shiprocket** | SHIPROCKET_EMAIL + SHIPROCKET_PASSWORD | High volume testing, production-like |
| **delhivery** | DELHIVERY_API_KEY | Lower rates, free tier testing |

### Complete Configuration Examples

#### Example 1: Pure Development (Fake Everything)

```bash
# .env
DJANGO_DEBUG=True
DATABASE_URL=postgresql://...
DELIVERY_PROVIDER=fake
# RAZORPAY_KEY_ID not set
# RAZORPAY_KEY_SECRET not set
# DELHIVERY_API_KEY not set
```

#### Example 2: Payment Testing (Real Razorpay, Fake Shipping)

```bash
# .env
DJANGO_DEBUG=True
DATABASE_URL=postgresql://...
DELIVERY_PROVIDER=fake
RAZORPAY_KEY_ID=rzp_test_xyz...
RAZORPAY_KEY_SECRET=xyz...
RAZORPAY_WEBHOOK_SECRET=xyz...
```

#### Example 3: Full Integration (Real Razorpay + Real Delhivery)

```bash
# .env
DJANGO_DEBUG=True
DATABASE_URL=postgresql://...
DELIVERY_PROVIDER=delhivery
DELHIVERY_API_KEY=your-key...
RAZORPAY_KEY_ID=rzp_test_xyz...
RAZORPAY_KEY_SECRET=xyz...
RAZORPAY_WEBHOOK_SECRET=xyz...
```

---

## Testing Workflows

### Workflow 1: End-to-End Purchase (Fake Providers)

**Goal**: Verify complete flow from browsing to order confirmation

```bash
# Terminal 1: Start backend
cd backend && python manage.py runserver

# Terminal 2: Start frontend
cd storefront && npm run dev

# Browser:
1. http://localhost:3000/shop
2. Browse products
3. Add to cart
4. Checkout
5. Enter shipping address (any PIN code, e.g., 110001)
6. Select shipping rate (from FakeShippingProvider)
7. Enter payment details (fake provider auto-confirms)
8. Order confirmation page shows
9. Email receipt (sent to console)
```

**Expected Result**: Order created, payment confirmed, shipment created instantly

### Workflow 2: Razorpay Payment Flow (Real Gateway)

**Goal**: Test realistic Razorpay checkout modal

```bash
# 1. Set RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET in .env
# 2. Restart backend
# 3. Add items to cart
# 4. At checkout → payment step, see Razorpay modal
# 5. Use test card: 4111 1111 1111 1111 / 12/27 / 123
# 6. Payment processes through Razorpay sandbox
# 7. Order confirmation
# 8. Admin panel shows payment confirmed
```

**Expected Result**: Real Razorpay interaction, test charges (₹0.01 auth holds only)

### Workflow 3: Delhivery Rates & Serviceability

**Goal**: Test real shipping rates and PIN coverage

```bash
# 1. Set DELIVERY_PROVIDER=delhivery and DELHIVERY_API_KEY in .env
# 2. Restart backend
# 3. Add items to cart
# 4. At checkout → shipping step, enter:
#    - PIN: 110001 (Delhi) → Should show ₹70-150 rates
#    - PIN: 400001 (Mumbai) → Should show rates
#    - PIN: 999999 (invalid) → Should show "Not serviceable"
# 5. Select rate → shipment created with real AWB
# 6. Admin shows Delhivery shipment with real tracking
```

**Expected Result**: Real Delhivery rates, accurate coverage, real AWB numbers

### Workflow 4: Provider Switching (CI/CD)

**Goal**: Verify tests pass with different providers

```bash
# Run tests with FakeProvider (default, instant)
DELIVERY_PROVIDER=fake pytest backend/tests/

# Run tests with FakePaymentProvider (default)
RAZORPAY_KEY_ID="" pytest backend/tests/

# Run with real Delhivery (slower, hits API)
DELIVERY_PROVIDER=delhivery DELHIVERY_API_KEY=xxx pytest backend/tests/
```

---

## Debugging & Logs

### View Logs

```bash
# Backend logs (Docker)
docker-compose logs -f backend

# Frontend logs (Docker)
docker-compose logs -f frontend

# Local logs (if running python manage.py)
# Check console output directly
```

### Common Issues

#### Issue: "Payment provider not configured"
- **Cause**: RAZORPAY_KEY_ID set but RAZORPAY_KEY_SECRET missing
- **Fix**: Both must be set together, or both must be empty for FakePaymentProvider

#### Issue: "Delhivery API returned 401"
- **Cause**: DELHIVERY_API_KEY is invalid or expired
- **Fix**: Regenerate key at https://www.delhivery.com/parcel-panel/ → Settings → API Keys

#### Issue: "PIN code not serviceable"
- **Cause**: Testing with invalid or rural PIN code
- **Fix**: Try urban PIN codes (110001, 400001, 560001, etc.)

#### Issue: Razorpay checkout shows "Invalid merchant"
- **Cause**: RAZORPAY_KEY_ID doesn't match environment (test vs live)
- **Fix**: Ensure RAZORPAY_KEY_ID starts with `rzp_test_` (sandbox)

### Enable Debug Logging

In `backend/config/settings/development.py`, logging is configured to output payment & shipping details:

```python
LOGGING = {
    "loggers": {
        "payments": {"level": "DEBUG"},
        "shipping": {"level": "DEBUG"},
    }
}
```

Watch logs during checkout:

```bash
# Terminal
docker-compose logs -f backend | grep -E "(payments|shipping)"

# Then perform checkout in browser
# You'll see:
# - [payments] Processing Razorpay payment...
# - [shipping] Checking Delhivery serviceability for PIN 110001
# - [shipping] Rates: [{'carrier': 'Delhivery Standard', 'rate': 70}]
```

---

## Security Notes

⚠️ **NEVER commit `.env` to version control**
- It contains API keys and secrets
- `.gitignore` already excludes it

✅ **For production**:
- Use strong DJANGO_SECRET_KEY
- Use live Razorpay credentials (rzp_live_*)
- Use production Delhivery credentials
- Enable HTTPS
- Set CSRF_TRUSTED_ORIGINS appropriately
- Never set DEBUG=True

---

## Next Steps

1. **Choose your testing approach**:
   - Quick local testing? → Use fake providers (default)
   - Integration testing? → Use real Razorpay + Delhivery
   - CI/CD? → Fake providers in GitHub Actions

2. **Run the application**:
   ```bash
   docker-compose up
   ```

3. **Access endpoints**:
   - Frontend: http://localhost:3000
   - API: http://localhost:8000/api/v1
   - Admin: http://localhost:8000/admin
   - Wagtail CMS: http://localhost:8000/wagtail-admin/

4. **Test checkout** following one of the workflows above

5. **Report issues** with logs attached

---

## Support

For questions or issues:
1. Check the logs (`docker-compose logs -f`)
2. Review this guide's debugging section
3. Check provider documentation:
   - Razorpay: https://razorpay.com/docs/
   - Delhivery: https://www.delhivery.com/api-doc/

Happy testing! 🚀
