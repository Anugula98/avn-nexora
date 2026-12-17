# Integration testing

How connections between parts, and to other companies, are tested.

## Inside the system

| Connection | How |
| --- | --- |
| Modules with each other | pytest with a real database and real services |
| Shop and API | Types from the schema; browser journeys against the real API |
| API and worker | Browser journeys in CI run a real worker. Locally, jobs may run in place |
| API and database | Constraints, triggers and locks on PostgreSQL |
| One record, many requests | Tests with 20 to 100 connections at once |

## Other companies

| Company | Stand-in in tests | Real so far | Missing |
| --- | --- | --- | --- |
| Razorpay | `FakePaymentProvider`; fake HTTP layer for the real class | Test mode: order, card payment, part refund (2026-12-11), webhook on staging (2026-12-13) | Live payment and refund |
| Delhivery | Stand-in built from its reference, refuses incomplete requests | PIN code check and one booking by hand in its portal (2026-12-15) | Any call from the app |
| Shiprocket | Same | — | Everything; only needed after a switch |
| Cloudinary | Patched library | — | An account check |
| Mail | Django's memory mailbox | Local mail catcher; Gmail login accepted mails (2026-12-16) | The production provider |
| ClamAV | Stand-in server | — | A real scan |
| Sentry | Stand-in | — | A real project |

Run the opt-in Razorpay tests with test-mode keys:

```powershell
$env:RAZORPAY_SANDBOX_KEY_ID = "rzp_test_..."; $env:RAZORPAY_SANDBOX_KEY_SECRET = "..."
pytest integrations/tests/test_razorpay_sandbox.py
```

## A new connection needs

1. An adapter in `backend/integrations/` with a time limit and a fake version
2. A stand-in that refuses wrong requests, built from the company's reference
3. Tests for success, refusal, no answer and a repeated request
4. A line in the [integration architecture](../03-architecture/INTEGRATION_ARCHITECTURE.md)

To try mail on your own computer, see [development setup](../11-devops/DEVELOPMENT_SETUP.md#real-email).
