# API error codes

Errors use the HTTP status and a JSON body with a text for the person. There is no list of numbered error codes.

## Bodies

| Form | When | Example |
| --- | --- | --- |
| `detail` | Most errors | `{"detail": "Coupon code not found."}` |
| Field names | Input checked by a serializer | `{"email": ["Enter a valid email address."]}` |
| `detail` with `code` | Sign-in of an account that is not confirmed | `{"detail": "…", "code": "email_not_verified"}` |
| `detail`, `changes`, `session` | 409 at checkout | The new totals are in `session` |

The shop shows `detail` as it is, so write it for a customer and without technical words.

## Statuses

| Status | Meaning | What the caller does |
| --- | --- | --- |
| 200, 201, 204 | Done; created; nothing to return | — |
| 400 | Input is wrong, or a business rule refuses | Show the text |
| 403 | Not signed in, no permission, or CSRF token missing | Offer sign-in. The API answers 403, not 401, because it uses sessions |
| 404 | Not there, not yours, or behind a flag that is off | Do not say which one it is |
| 405 | Method not supported | Fix the caller |
| 409 | Price or stock changed, or the record is in another state | Show the new values and ask again |
| 413 | File too large (nginx or the shop's server) | Show the limit |
| 415 | Wrong content type | Fix the caller |
| 429 | Too many attempts | Wait a minute |
| 500 | A defect | Reported to Sentry when it is set up |
| 503 | Database, payment provider or storage does not answer | Try again; `Retry-After` gives seconds for the database |

## Useful to know

- **Payment start 503:** the order is saved; the buyer can try again for 30 minutes.
- **Upload 503:** nothing was saved; send the file again.
- **Sign-up 503:** the mail server failed and no account was created.
