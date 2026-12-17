# API authentication

The API knows one way to sign in: a Django session. There are no tokens, API keys or OAuth.

## Signing in

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    B->>A: GET /api/v1/auth/csrf/
    A-->>B: Cookie csrftoken
    B->>A: POST /api/v1/auth/login/ with X-CSRFToken
    alt Two-step login is on and no code was sent
        A-->>B: 400, code needed
        B->>A: Same request with totp_code
    end
    A-->>B: Cookie sessionid
    B->>A: Further requests with both cookies
    B->>A: POST /api/v1/auth/logout/
```

## Rules

- The session cookie is `HttpOnly` and, in production, `Secure`. `SameSite` is `Lax` in development and, unless set otherwise, `None` in production ([PROD-102](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-102)).
- Every change needs the header `X-CSRFToken`. Signing in needs it too.
- The browser must call the API on the shop's own address. With the API's address, Safari and Firefox do not keep the session ([PROD-031](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-031)).
- An account needs a confirmed email address.
- Staff with sensitive roles need two-step login, set up at the admin login.
- After 5 attempts a minute, the answer is 429.

## Guests

A guest is known by a session without an account. It holds the cart and the uploaded files. To see an order, a guest sends the order number with the email address or the lookup token from the order.

## Other systems

Webhooks do not sign in. Each has its own check: see the [overview](API_OVERVIEW.md#routes-for-other-systems).

Operations: [auth](api-modules/auth.md).
