# Running the Oracle server, step by step

Written 2026-12-22 for the production server `avn-nexora-prod` on Oracle Cloud. How it was built is in
[Production on Oracle Cloud](../PRODUCTION_ORACLE_CLOUD.md); this page is for **using** it: signing
in, changing a setting, deploying, rolling back, backups, the switch from the rehearsal address to the
real domain, and what to do when something breaks.

**Launch status: NO-GO** until every check in [step 10 of the VPS guide](PRODUCTION_VPS.md#10-prove-it-works-before-customers-arrive)
passes. See the [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md).

Throughout, `<server IP>` is the server's public IP (Oracle console > *Compute* > *Instances* >
`avn-nexora-prod`) and `<shop address>` is the address the shop answers on: today the rehearsal
address `<server IP with dashes>.sslip.io` (for example `203-0-113-7.sslip.io`), after launch the
real domain. Keep the real values, the SSH key and a copy of `.env` in your password manager, never
in this repository: it is public.

## 1. What is where

| What | Where |
| --- | --- |
| Accounts | `ubuntu`: Oracle's account, has `sudo` (updates, firewall, certificate). `avn`: runs the shop, **no** `sudo`, in the `docker` group |
| Code | `/opt/avn` (a copy of GitHub `main`, owned by `avn`) |
| Settings and secrets | `/opt/avn/.env` (mode 600, owner `avn`). Never copy it into git, chat or email |
| Settings before the rehearsal | `/opt/avn/.env.before-rehearsal` (mode 600) |
| Certificate | `/etc/letsencrypt/live/shop/` (name `shop` whatever the domain), renews by itself |
| Backups | `/var/backups/avn/` (`db-<time>.dump`, `files-<time>.tgz`, `backup.log`), every night at 02:30 India time |
| Deploy history | `/opt/avn/deploy-history.log` |
| Services (Docker) | `postgres`, `redis`, `clamav`, `migrate` (runs once per deploy), `backend`, `celery_worker`, `celery_beat`, `analysis_worker`, `frontend`, `nginx` |
| Data (Docker volumes) | `avn_postgres_data` (database), `avn_media_files` and `avn_private_files` (uploads), `avn_redis_data`, `avn_clamav_db` |

## 2. Sign in

From Windows PowerShell on your PC (the key is the private key Oracle gave you when the server was
created):

```powershell
ssh -i $HOME\.ssh\avn_oracle.key avn@<server IP>
```

Use `ubuntu@<server IP>` only for the `sudo` jobs in this page. After signing in as `avn`, the
shortcut `dc` means `docker compose -f /opt/avn/docker-compose.yml -f /opt/avn/docker-compose.vps.yml`
(it is in `avn`'s `~/.bashrc`). Every `dc` command below is run as `avn`.

Password sign-in, `root` sign-in and more than 3 tries are refused (SSH hardening); fail2ban blocks an
address for 1 hour after 5 failures within 10 minutes. If your own address gets blocked, wait the
hour or sign in from another network (mobile data).

## 3. Everyday commands

```sh
dc ps                                     # every service Up; backend, postgres, redis, clamav "healthy"
dc logs --tail 100 backend                # the API; also celery_worker, celery_beat, nginx, frontend
dc logs -f backend celery_worker          # follow live; Ctrl+C stops following, not the shop
dc exec backend python manage.py check --deploy   # the production self-check
dc restart backend                        # restart one service
docker stats --no-stream                  # memory and processor per service
df -h /                                   # disk; keep it under 80 %
curl -s -o /dev/null -w '%{http_code}\n' https://<shop address>/readyz   # 200 = up
```

## 4. Your admin account

Once per database (again after the wipe in step 8). From PowerShell; it asks for an email and a
password, which you type yourself:

```powershell
ssh -i $HOME\.ssh\avn_oracle.key -t avn@<server IP> "cd /opt/avn && docker compose -f docker-compose.yml -f docker-compose.vps.yml exec backend python manage.py createsuperuser"
```

Then open `https://<shop address>/admin/` and:

1. Fill in the seller details (name, address, state, PAN; GSTIN stays empty until registered).
2. *Feature flags*: turn on `courier_delhivery`.
3. Add the godowns and products, or import them ([catalogue import](../12-operations/CATALOGUE_IMPORT_GUIDE.md)).

## 5. Change a setting (a variable in `.env`)

1. Sign in as `avn`, then open the file: `nano /opt/avn/.env`.
2. Change the line, for example `EMAIL_HOST_PASSWORD=...`. No spaces around `=`, no quotes needed.
   Save with Ctrl+O, Enter; leave with Ctrl+X.
3. Check you did not leave a placeholder: `grep -n 'CHANGE-ME' /opt/avn/.env` prints nothing.
4. Apply it:

| You changed | Run | Why |
| --- | --- | --- |
| A `NEXT_PUBLIC_...` value (address, contact details, social links, free-shipping threshold) | `bash /opt/avn/scripts/vps/deploy.sh` | They are built into the shop's pages; only a rebuild changes them |
| Anything else (mail, Razorpay, Delhivery, Sentry, Django) | `dc up -d` | Recreates every service whose settings changed; about 30 seconds of downtime for the API |

5. Check: `dc ps` (all Up) and `dc exec backend python manage.py check --deploy`.

To read one value without opening the file: `grep '^RAZORPAY_KEY_ID=' /opt/avn/.env`. Do not paste
secret values into chat, tickets or screenshots.

### The variables

The secrets marked *generated* were made on the server and must stay as they are (changing
`POSTGRES_PASSWORD` or `DATABASE_URL` locks the shop out of its own database).

| Variable | Rehearsal (now) | At launch | Who fills it in |
| --- | --- | --- | --- |
| `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `DATABASE_URL`, `METRICS_TOKEN`, `SHIPROCKET_WEBHOOK_TOKEN`, `SUPPORT_INBOUND_WEBHOOK_SECRET` | generated | unchanged | nobody |
| `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS`, `PUBLIC_API_ORIGIN`, `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_API_URL` | the sslip.io address | the domain ([step 8](#8-launch-day-from-the-rehearsal-address-to-the-real-domain)) | one `sed` command |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS` | `smtp.gmail.com`, `587`, `True` | `smtp.hostinger.com`, `587`, `True` | step 8 |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | the Gmail address and its app password | the Hostinger mailbox (for example `orders@` the domain) and its password | you |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | `rzp_test_...` keys | `rzp_live_...` keys (Razorpay dashboard in Live mode > *API Keys*) | you |
| `RAZORPAY_WEBHOOK_SECRET` | generated; enter the same value in the Razorpay test webhook | enter it in the live webhook too (or set the live webhook's secret here) | you, in Razorpay |
| `DELHIVERY_API_KEY`, `DELHIVERY_PICKUP_LOCATION` | test key and test pickup name | live key and the pickup name exactly as in Delhivery's live panel | you |
| `DELHIVERY_TEST_MODE` | `true` | `false` | step 8 |
| `ALLOW_FAKE_COURIER` | `True` (needed while Delhivery is in test mode) | **delete the line** | step 8 |
| `SENTRY_DSN` | empty | the DSN from sentry.io (free plan) | you |
| `NEXT_PUBLIC_CONTACT_EMAIL`, `NEXT_PUBLIC_CONTACT_PHONE`, `NEXT_PUBLIC_CONTACT_CITY`, `NEXT_PUBLIC_SOCIAL_*`, `NEXT_PUBLIC_FREE_SHIPPING_THRESHOLD` | empty | the shop's public contact details | you |
| `CLOUDINARY_URL`, `SHOP_PROXY_SECRET`, `LABEL_JOB_SIGNING_KEY`, Shiprocket | empty | empty (files stay on the server, no Cloudflare proxy, labels off, Shiprocket later) | nobody |

## 6. Deploy a new version

1. Merge to `main` on GitHub and wait until CI is green.
2. Sign in as `avn` and run:

   ```sh
   cd /opt/avn && bash scripts/vps/deploy.sh
   ```

   It backs up first, builds the new images while the old ones keep serving, runs the database
   migrations, switches over (about 30 seconds) and ends with `deploy: <commit> is live`. A deploy
   that changes the shop takes 5–15 minutes on this server. Deploy at a quiet hour.
3. Check: open the shop, sign in, `dc ps`, `dc logs --tail 50 backend celery_worker`.

A specific commit or tag: `bash scripts/vps/deploy.sh <commit>`.

## 7. Roll back

The deploy prints `deploy: <previous> -> <new>`; the same lines are in `/opt/avn/deploy-history.log`.

```sh
cd /opt/avn && bash scripts/vps/deploy.sh <previous commit>
```

That puts the old code back but not the old database. If the bad version changed the database in a
way the old code cannot read, restore the backup the deploy took just before, as in
[VPS step 11](PRODUCTION_VPS.md#11-every-later-release).

## 8. Launch day: from the rehearsal address to the real domain

Do it in this order. Steps marked **you** need your accounts or passwords.

1. **you, at Hostinger** (*Domains* > the domain > *DNS / Nameservers*): delete any existing `A`
   record for `@` and `www` (Hostinger adds parking records), then add:

   | Type | Name | Points to | TTL |
   | --- | --- | --- | --- |
   | A | `@` | `<server IP>` | 3600 |
   | A | `www` | `<server IP>` | 3600 |

   Add Hostinger's mail records too: *Emails* > the domain > *DNS settings* shows the MX, SPF
   (`TXT`), DKIM (`CNAME` or `TXT`) and DMARC (`TXT`) records; Hostinger can add them for you with
   one button when the domain is in the same account.
2. **Wait** until the domain answers with the server's address. On your PC:
   `nslookup <domain>` shows `<server IP>`. Usually minutes, at most a day.
3. **Stop the rehearsal** (as `avn`): `dc stop nginx`.
4. **New certificate** (as `ubuntu`; port 80 must be free, which step 3 did). It replaces the
   rehearsal certificate under the same name:

   ```sh
   sudo certbot certonly --standalone --cert-name shop -d <domain> -d www.<domain>
   ```

   If it asks whether to change the names of the certificate, answer yes.
5. **Settings** (as `avn`): replace the address and switch off the rehearsal settings:

   ```sh
   cd /opt/avn
   sed -i 's/<server IP with dashes>\.sslip\.io/<domain>/g' .env
   sed -i '/^ALLOW_FAKE_COURIER=/d; s/^DELHIVERY_TEST_MODE=.*/DELHIVERY_TEST_MODE=false/' .env
   sed -i 's/^EMAIL_HOST=.*/EMAIL_HOST=smtp.hostinger.com/' .env
   grep -c sslip .env      # 0
   ```

   Then **you** put in the live values with `nano .env` ([step 5](#5-change-a-setting-a-variable-in-env)):
   `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `RAZORPAY_KEY_ID` and
   `RAZORPAY_KEY_SECRET` (live), `DELHIVERY_API_KEY` and `DELHIVERY_PICKUP_LOCATION` (live),
   `SENTRY_DSN`, the `NEXT_PUBLIC_CONTACT_*` values.
6. **Wipe the rehearsal data**, so test orders, test customers and test invoice numbers do not reach
   production. This deletes the database and the uploaded files for good; take a last backup first
   in case you want to look at it later:

   ```sh
   cd /opt/avn && bash scripts/vps/backup.sh
   dc down
   docker volume rm avn_postgres_data avn_media_files avn_private_files
   ```

7. **Deploy** (rebuilds the shop with the domain): `bash scripts/vps/deploy.sh`.
8. **you**: create the admin account again ([step 4](#4-your-admin-account)), fill in the seller
   details, turn on `courier_delhivery`, import the catalogue.
9. **you, in Razorpay Live mode** > *Webhooks*: `https://<domain>/api/v1/payments/webhook/` with the
   secret from `grep '^RAZORPAY_WEBHOOK_SECRET=' /opt/avn/.env`, events `payment.captured`,
   `payment.failed`, `refund.processed`, `refund.failed` (as in [Render, step 6](PRODUCTION_RENDER.md#6-connect-the-outside-services)).
10. Check: `dc exec backend python manage.py check --deploy` shows no `avn.W003` and no `avn.W005`;
    then the whole list in [VPS step 10](PRODUCTION_VPS.md#10-prove-it-works-before-customers-arrive).

## 9. Backups

Set up on 2026-12-22: `/var/backups/avn` (owner `avn`, mode 700) and this line in `avn`'s
`crontab -l`:

```cron
0 21 * * * bash /opt/avn/scripts/vps/backup.sh >> /var/backups/avn/backup.log 2>&1
```

The first run wrote a 988 KB database dump and the uploads archive. Until the off-server copy below
is set up, `backup.log` warns `no RCLONE_REMOTE, the copies are only on this server`: one lost disk
would then lose every order.

**Off the server, to Oracle Object Storage (20 GB free):**

1. **you**: <https://cloud.oracle.com/object-storage/buckets> > *Create Bucket* > `avn-backups`,
   private. In the bucket > *Lifecycle Policy Rules* > delete objects older than 30 days.
2. **you**: user menu (top right) > *My profile* > *Customer secret keys* > *Generate secret key*.
   Copy the secret at once (shown once only) and the *Access key*. Note the *Object Storage
   Namespace* from *Tenancy details*.
3. As `avn`, `rclone config` > `n` (new remote) > name `offsite` > storage `s3` > provider `Other` >
   the access key and secret > region `ap-hyderabad-1` > endpoint
   `https://<namespace>.compat.objectstorage.ap-hyderabad-1.oraclecloud.com` > defaults for the rest.
   Test: `rclone lsd offsite:` lists `avn-backups`.
4. As `ubuntu`: `echo 'RCLONE_REMOTE=offsite:avn-backups' | sudo tee /etc/default/avn-backup`.
5. As `avn`: `bash /opt/avn/scripts/vps/backup.sh` ends without the warning, and
   `rclone ls offsite:avn-backups` shows both files.

Restore drill (every 3 months, into a separate test database): [VPS step 10](PRODUCTION_VPS.md#10-prove-it-works-before-customers-arrive).

## 10. When something breaks

| You see | Look | Usually |
| --- | --- | --- |
| The shop does not open | `dc ps`; `dc logs --tail 100 nginx frontend backend` | A service stopped: `dc up -d`. After a restart of the server everything comes back by itself in about two minutes |
| `deploy: FAILED, /readyz did not answer` | `dc logs --tail 100 migrate backend` | A start-up check refused a setting (the log names it), or a migration failed. Fix the setting or roll back ([step 7](#7-roll-back)) |
| `backend` not healthy | `dc exec backend python manage.py check --deploy` | `avn.E...` lines name the missing or wrong setting |
| No emails | `dc logs --tail 100 celery_worker \| grep -i mail` | Wrong mailbox password, or the daily sending limit of the mailbox |
| Uploads rejected as unsafe or failing | `dc logs --tail 50 clamav` | The scanner is still loading its signatures after a restart (a few minutes) |
| Payments stay *pending* | Razorpay > *Webhooks* > the delivery log | Webhook address or secret differ from `.env` |
| Disk over 80 % | `docker system df`; `du -sh /var/backups/avn` | `docker image prune -f`; old local backups go after 14 days by themselves |
| Certificate warning in the browser | as `ubuntu`: `sudo certbot certificates` | Renewal failed; `sudo certbot renew` and look at its message |
| Cannot sign in by SSH | Oracle console > the instance > *Console connection* | Wrong key file, or fail2ban blocked your address for an hour |

## 11. Looking after it

| How often | What |
| --- | --- |
| By itself | Ubuntu security updates, certificate renewal (twice a day check), nightly backup, virus signatures |
| Every week | `df -h /`, `tail /var/backups/avn/backup.log`, the bucket has new files |
| Every month | as `ubuntu`: `sudo apt update && sudo apt upgrade -y`, then `sudo reboot` at a quiet hour; afterwards `dc ps` |
| Every 3 months | The restore drill |

## Done on the server so far

On 2026-12-22, all checked on the server:

- Rehearsal deploy of `e68b954` at the sslip.io address: every service up, `migrate` exited 0,
  `/readyz` 200 over HTTPS, plain http redirects to https.
- `check --deploy` shows only the two rehearsal warnings: `avn.W003` (test courier) and `avn.W005`
  (Razorpay test keys).
- Virus scanner on ARM: signatures loaded, answers `PONG` from the API. Worker ready, scheduler
  started. Mail login to the rehearsal mailbox succeeded (no mail sent).
- Let's Encrypt certificate issued, renewal hooks stop and start nginx, `certbot renew --dry-run`
  succeeded and the shop was back afterwards.
- Nightly backup scheduled; the first backup ran. Not yet: off-server copy, restore drill, test
  order, emails received, reboot test, rollback test, admin account, the real domain.
