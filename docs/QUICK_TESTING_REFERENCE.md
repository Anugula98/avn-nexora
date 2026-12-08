# Quick Reference: Local Testing Setup

## For Development (Instant Testing - No Credentials Needed)

```bash
# 1. Copy environment template
cp .env.example .env

# 2. Keep default fake providers (no credentials needed)
# DELIVERY_PROVIDER=fake (default)
# RAZORPAY_KEY_ID= (empty - triggers FakePaymentProvider)

# 3. Run the app
docker-compose up

# 4. Test checkout with instant confirmations
# Frontend: http://localhost:3000
```

---

## For Testing Razorpay Payments (Real Gateway Sandbox)

```bash
# 1. Get test credentials from https://dashboard.razorpay.com/
#    - Key ID (starts with rzp_test_)
#    - Key Secret

# 2. Add to .env:
RAZORPAY_KEY_ID=rzp_test_xxx...
RAZORPAY_KEY_SECRET=xxx...
RAZORPAY_WEBHOOK_SECRET=xxx...

# 3. Restart backend
docker-compose restart backend

# 4. Test payment with card: 4111 1111 1111 1111 / 12/27 / 123
```

---

## For Testing Delhivery Shipping (Real Rates)

```bash
# 1. Get API key from https://www.delhivery.com/parcel-panel/

# 2. Add to .env:
DELIVERY_PROVIDER=delhivery
DELHIVERY_API_KEY=your-api-key...

# 3. Restart backend
docker-compose restart backend

# 4. Test shipping with valid PIN: 110001 (Delhi), 400001 (Mumbai)
```

---

## Configuration Matrix

| Scenario | DELIVERY_PROVIDER | RAZORPAY_KEY_ID | Use Case |
|----------|-------------------|-----------------|----------|
| Pure Dev | `fake` | (empty) | Fastest local testing |
| Razorpay Test | `fake` | `rzp_test_xxx` | Payment integration |
| Delhivery Test | `delhivery` | (empty) | Shipping rates |
| Full Integration | `delhivery` | `rzp_test_xxx` | End-to-end testing |

---

## Documentation

- **Full guide**: [docs/LOCAL_TESTING_GUIDE.md](docs/LOCAL_TESTING_GUIDE.md)
- **Provider code**: [backend/integrations/payment.py](backend/integrations/payment.py), [backend/integrations/shipping.py](backend/integrations/shipping.py)
- **Tests**: [backend/integrations/tests/test_provider_selection.py](backend/integrations/tests/test_provider_selection.py)

---

## Common Commands

```bash
# View current provider configuration
grep -E "DELIVERY_PROVIDER|RAZORPAY" .env

# Run provider selection tests
pytest backend/integrations/tests/test_provider_selection.py -v

# Check backend logs for payment/shipping debug info
docker-compose logs -f backend | grep -E "(payments|shipping)"

# View admin panel
# Payments: http://localhost:8000/admin/orders/payment/
# Shipments: http://localhost:8000/admin/orders/shipment/
```

---

## Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| "Razorpay checkout not showing" | Missing RAZORPAY_KEY_ID | Add both KEY_ID and KEY_SECRET to .env |
| "Delhivery API 401 error" | Invalid API key | Regenerate from https://www.delhivery.com/parcel-panel/ |
| "PIN not serviceable" | Invalid or rural PIN | Use urban PIN (110001, 400001, etc.) |
| Payments go through instantly | Using FakePaymentProvider | This is correct for dev - set RAZORPAY credentials to test real flow |

---

## Next Steps

1. Choose your testing approach (dev/Razorpay/Delhivery)
2. Update `.env` with appropriate credentials
3. Run `docker-compose up`
4. Test checkout flow at http://localhost:3000/shop
5. Monitor logs: `docker-compose logs -f backend`

For detailed workflows, see [docs/LOCAL_TESTING_GUIDE.md](docs/LOCAL_TESTING_GUIDE.md).
