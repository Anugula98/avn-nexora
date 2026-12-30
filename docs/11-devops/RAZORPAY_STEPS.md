# Razorpay, step by step: every command on one page

Written 2026-12-30 for the owner. Use it to change the Razorpay secret, and at the end to switch to
live payments. More about the server is in [Running the Oracle server](ORACLE_SERVER_RUNBOOK.md).

**Never** put a secret into this file, a chat, an email or a screenshot: this repository is public.
Secrets belong in your password manager and in `/opt/avn/.env` on the server. `<server IP>` is the
server's public IP. Do not change settings while a deploy is running.

## 1. A new secret in Razorpay

1. Sign in at `dashboard.razorpay.com` and choose **Test Mode** or **Live Mode**.
2. Open **Account & Settings > Websites & API keys**.
3. Under **Secrets**, in the row of the secret in use, click **Rotate secret** and choose
   **Immediately**. (*Generate secret* only adds a second one; a leaked one would go on working.)
4. Save the new secret in your password manager. The Key ID stays the same.

## 2. Put it on the server

Sign in, from your own PowerShell window:

```powershell
ssh -i $HOME\.ssh\avn_oracle.key avn@<server IP>
```

Open the settings:

```sh
nano /opt/avn/.env
```

Press Ctrl+W, type `RAZORPAY_KEY_SECRET`, press Enter, and replace only the text after `=` (no spaces,
no quotes). Save with Ctrl+O and Enter, leave with Ctrl+X. Then apply it; the API is away for about
30 seconds:

```sh
dc up -d
```

## 3. Check it

Every service says *Up*:

```sh
dc ps
```

The shop answers `ok` for the database and the cache:

```sh
curl -s https://api.avnnexora.com/readyz
```

Which key is in use (the Key ID is not secret; never print the line of the secret):

```sh
grep '^RAZORPAY_KEY_ID=' /opt/avn/.env
```

The production self-check. `avn.W005` means test keys, which is right until the launch:

```sh
dc exec backend python manage.py check --deploy
```

Errors of the last 10 minutes; no line is good:

```sh
dc logs --since 10m backend celery_worker | grep -iE "error|traceback"
```

Then make one test payment in the shop, with a test card from Razorpay's page "Test Card Details". While
ordering is paused, only a signed-in staff account can do this. The order must become *Paid*. If it
does not:

| What you see | Reason |
| --- | --- |
| *Online payment is temporarily unavailable* | The key ID or the secret is missing in `.env` |
| *The order was saved. Retry to reopen payment*, and an email from Sentry | Razorpay refuses the key: the secret is wrong, or belongs to another Key ID |
| Paid in Razorpay, *pending* in the shop | The webhook address or its secret is wrong ([step 4](#4-live-payments-at-the-very-end)); the shop asks Razorpay again by itself within minutes |

## 4. Live payments, at the very end

Only when every other [launch blocker](../PRODUCTION_LAUNCH_BLOCKERS.md) is closed.

1. In Razorpay, check that the account is activated for live payments, with the right bank account.
2. In **Live Mode**, create the key and save its secret in your password manager.
3. Make a **new** webhook secret, for example in your password manager (40 letters and digits).
4. `nano /opt/avn/.env`: change `RAZORPAY_KEY_ID` (`rzp_live_...`), `RAZORPAY_KEY_SECRET` and
   `RAZORPAY_WEBHOOK_SECRET`. Then `dc up -d` and the checks of step 3: `avn.W005` must be gone.
5. In **Live Mode > Webhooks**, add `https://api.avnnexora.com/api/v1/payments/webhook/` with the
   same webhook secret and the events `payment.captured`, `payment.failed`, `refund.processed` and
   `refund.failed`.
6. Make one small real payment, look at the order, the invoice and the email, and refund it.

## 5. A safe copy of the settings

`/opt/avn/.env` is in no backup. After each change, copy it to your PC:

```powershell
scp -i $HOME\.ssh\avn_oracle.key avn@<server IP>:/opt/avn/.env $HOME\avn-settings.txt
```

Store the file in your password manager as an attachment. Without attachments (Bitwarden's free plan),
paste it into two notes, half of the lines each: one note is too short for all of it. Open them once to
see that everything is there. Then delete the copy on the PC, and clear the clipboard with Windows key
+ V, *Clear all*:

```powershell
Remove-Item $HOME\avn-settings.txt
```
