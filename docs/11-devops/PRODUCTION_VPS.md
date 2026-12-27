# Production on one VPS

The whole shop on one rented Linux server: Django API and admin, Celery worker and scheduler, the 3D
file checker, ClamAV, PostgreSQL, Redis, the Next.js shop and nginx with HTTPS. It is the cheaper
alternative to [production on Render](PRODUCTION_RENDER.md): about ₹1,000–2,500 a month instead of
about $170.

What you take on in exchange: **security updates, backups and watching the server are yours.** Render
does these for you. Read [what you look after](#12-what-you-look-after) before choosing this.

Files that belong to this guide:

| File | What it does |
| --- | --- |
| `docker-compose.vps.yml` | Production overlay on `docker-compose.yml`: production settings, restarts, HTTPS, log rotation, Redis that keeps its queue, ClamAV that updates its signatures |
| `infrastructure/nginx/vps.conf` | nginx with HTTPS; same routes as `default.conf`. The shop answers at the host of `NEXT_PUBLIC_SITE_URL`, the backend at the host of `PUBLIC_API_ORIGIN`; any other address (the bare IP, `www.`) is redirected to the shop |
| `infrastructure/nginx/nginx-shop-host.envsh` | Works out those hosts for `vps.conf` when nginx starts |
| `scripts/vps/deploy.sh` | Back up, build, switch over, check `/readyz` |
| `scripts/vps/backup.sh` | Database and uploaded files, kept on the server and copied off it |

> **Status:** written 2026-12-21 and not yet run on a real server. The first deploy is also the
> test of [PROD-012](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-012) (3D file checks under Compose).
> Do every check in [step 10](#10-prove-it-works-before-customers-arrive) before customers arrive.

## 1. Choose the server

| | Minimum | Why |
| --- | --- | --- |
| Memory | **8 GB** | ClamAV alone needs 1.5–2.5 GB; API, worker, 3D checker, Postgres, Redis and the shop need about 3–4 GB more |
| Processor | 4 vCPU | Building the images, 3D checks |
| Disk | 100 GB NVMe | Database, uploads, Docker images, 14 days of backups |
| Place | Mumbai or Bangalore | Fast pages for Indian customers |
| System | Ubuntu 24.04 LTS | Security updates until 2029 |

Good-value choices: Hostinger VPS (KVM 2 or KVM 4, India), Contabo (Mumbai), DigitalOcean (Bangalore),
AWS Lightsail (Mumbai). Compare current prices; the low prices usually need a 12–24 month prepay.
Pay for the provider's **snapshot or backup add-on** if it costs little: it is a second safety net.

## 2. Accounts to have ready

The same as [Render, step 1](PRODUCTION_RENDER.md#1-accounts-to-have-ready-owner): the domain, a mail
provider that allows port 587, live Razorpay keys, the live Delhivery key and pickup location. Not
needed here: Render, Neon and Cloudinary.

Also: an off-site storage bucket for backups, for example Backblaze B2 or Cloudflare R2 (both cost a
few rupees a month for this size).

## 3. Point the domain at the server

At your domain's DNS:

| Type | Name | Value |
| --- | --- | --- |
| A | `@` | the server's IPv4 address |
| A | `www` | the same address |
| A | `api` | the same address |

The shop is `avnnexora.com`; the backend (Django admin, page editor, webhooks, large 3D uploads) is
`api.avnnexora.com`. Both run on this one server. The shop's own pages still call the API at
`avnnexora.com/api/v1`: only then do Safari and Firefox accept the sign-in cookie
([PROD-031](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-031)).

If the DNS is at Cloudflare, set all three to **DNS only (grey cloud)**. With the orange cloud every
customer would appear to come from Cloudflare's addresses, and sign-in limits and the audit log
would be wrong. Our servers tell browsers to use HTTPS for the domain and all its subdomains for a
year, so every subdomain you ever use needs HTTPS.

## 4. Make the server safe

Sign in as root with the password or key the provider gave you, then:

```sh
# A user of your own; root stops signing in over SSH below.
adduser avn
usermod -aG sudo avn
mkdir -p /home/avn/.ssh && cp ~/.ssh/authorized_keys /home/avn/.ssh/ 2>/dev/null
chown -R avn:avn /home/avn/.ssh && chmod 700 /home/avn/.ssh
```

If you signed in with a password, put your own public key in `/home/avn/.ssh/authorized_keys` now
(on Windows: `type $env:USERPROFILE\.ssh\id_ed25519.pub`; make one with `ssh-keygen -t ed25519`).
**Open a second window and sign in as `avn` with the key before going on.** Then:

```sh
# Keys only, no root over SSH.
sudo sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/; s/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
sudo systemctl restart ssh

# Firewall: SSH, http, https only.
sudo ufw allow OpenSSH && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw enable

# Security updates by themselves, and a block for anyone guessing SSH logins.
sudo apt update && sudo apt -y upgrade
sudo apt -y install unattended-upgrades fail2ban git curl
sudo dpkg-reconfigure -plow unattended-upgrades

# 4 GB swap: room for ClamAV while it reloads its signatures.
sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Docker opens the ports it publishes past `ufw`. That is why `docker-compose.vps.yml` publishes only
nginx (80 and 443) and closes the database port. Never add a `ports:` line for another service.

## 5. Install Docker and get the code

```sh
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker avn
exit   # sign in again so the docker group applies
```

```sh
docker compose version            # 2.24.4 or later
sudo install -d -o avn -g avn /opt/avn
git clone <repository URL> /opt/avn
cd /opt/avn
echo "alias dc='docker compose -f /opt/avn/docker-compose.yml -f /opt/avn/docker-compose.vps.yml'" >> ~/.bashrc
. ~/.bashrc
```

Every `dc` below means the production stack.

## 6. Write the production settings

On the server, `/opt/avn/.env` holds the **production** values. It never goes into git (`.env` is
git-ignored) and nowhere else. Start from the example and change the values below:

```sh
cp .env.example .env && chmod 600 .env && nano .env
openssl rand -base64 48            # run once per secret below
```

`shop.example.in` stands for the shop's address (`avnnexora.com`) and `api.example.in` for the
backend's (`api.avnnexora.com`). With the same address in both, one address serves everything.

| Setting | Value |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.production` |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | a new secret |
| `DJANGO_ALLOWED_HOSTS` | `shop.example.in,www.shop.example.in,api.example.in,localhost` (`localhost` is for the health check) |
| `CSRF_TRUSTED_ORIGINS` | `https://shop.example.in,https://api.example.in` |
| `CORS_ALLOWED_ORIGINS` | `https://shop.example.in` (the shop sends 3D files to the backend's address) |
| `PUBLIC_API_ORIGIN` | `https://api.example.in` (the backend's own address; 3D uploads go there) |
| `WAGTAILADMIN_BASE_URL` | `https://api.example.in` |
| `CLIENT_IP_HEADER` | `X-Real-IP` (nginx sets it; a visitor cannot) |
| `SHOP_PROXY_SECRET` | leave empty: on a VPS the shop does not pass API calls on |
| `POSTGRES_PASSWORD` | a new secret, letters and digits only |
| `DATABASE_URL` | `postgres://avn_nexora:<that password>@postgres:5432/avn_nexora` |
| `DB_CONN_MAX_AGE` | `600` |
| `REDIS_URL`, `CELERY_BROKER_URL` | `redis://redis:6379/0` (as in the example) |
| `CELERY_RESULT_BACKEND` | `redis://redis:6379/1` |
| `EMAIL_BACKEND` | **delete the line** (production then sends real mail) |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | your mail provider's; port `587`, TLS `True`. Sender: `info@avnnexora.com` |
| `NEXT_PUBLIC_SITE_URL` | `https://shop.example.in` (links in emails use it) |
| `NEXT_PUBLIC_API_URL` | `https://shop.example.in/api/v1` (the **shop's** address, not the backend's) |
| `INTERNAL_API_URL` | `https://api.example.in/api/v1`. The shop's security policy allows 3D uploads to this address. Not `http://backend:8000/api/v1` as in the example: production Django refuses the host `backend` and redirects plain http to https, so the shop's pages show "The shop is not available right now" |
| `NEXT_PUBLIC_GSTIN` | **empty** until you are GST registered |
| `NEXT_PUBLIC_CONTACT_*`, `NEXT_PUBLIC_SOCIAL_*` | your shop's details |
| `CLOUDINARY_URL` and `CLOUDINARY_*` | **empty**, see below |
| `ALLOW_LOCAL_FILE_STORAGE` | `True` |
| `CLAMAV_ENABLED` | `True` |
| `CLAMAV_HOST`, `CLAMAV_PORT` | `clamav`, `3310` |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | **live** keys |
| `RAZORPAY_WEBHOOK_SECRET` | a new secret; the same goes into Razorpay in step 9 |
| `DELIVERY_PROVIDER` | **empty** (the example says `fake`) |
| `DELHIVERY_API_KEY`, `DELHIVERY_PICKUP_LOCATION` | live key; pickup name exactly as at Delhivery |
| `DELHIVERY_TEST_MODE` | `false` |
| `SHIPROCKET_WEBHOOK_TOKEN` | a new secret (production refuses to start without one) |
| `SUPPORT_INBOUND_WEBHOOK_SECRET` | a new secret |
| `METRICS_TOKEN` | a new secret |
| `SENTRY_DSN`, `SENTRY_ENVIRONMENT` | from Sentry; `production` |
| `LABEL_JOB_SIGNING_KEY` | empty while label printing is off; later the output of `dc exec backend python manage.py make_label_signing_key` |

Never set on production: `ALLOW_FAKE_COURIER`, `ALLOW_UNSCANNED_UPLOADS`, `DELHIVERY_TEST_MODE=true`,
`DELIVERY_PROVIDER`, `EMAIL_BACKEND`.

**Why uploads stay on the server, not Cloudinary.** The 3D file checker runs on a closed network
with no way to the internet, so it can read uploads only from the shared Docker volume. With
Cloudinary set, customer 3D files would go there and every check would fail. Files on the server
are safe as long as [backups](#8-backups) run and are copied off the server.

`NEXT_PUBLIC_*` values are built into the shop. After changing one, deploy again (step 11); a
restart is not enough.

## 7. HTTPS certificate

Free, from Let's Encrypt. nginx is not running yet, so certbot can use port 80 itself:

```sh
sudo apt -y install certbot
sudo certbot certonly --standalone --cert-name shop \
  -d shop.example.in -d www.shop.example.in -d api.example.in -m <your email> --no-eff-email
```

Read and accept Let's Encrypt's terms when it asks. `--cert-name shop` keeps the path that
`vps.conf` reads (`/etc/letsencrypt/live/shop/`) the same whatever the domain.

Renewal runs by itself twice a day and renews 30 days before expiry. It needs port 80 for a moment,
so it stops nginx for a few seconds:

```sh
echo 'cd /opt/avn && docker compose -f docker-compose.yml -f docker-compose.vps.yml stop nginx' | sudo tee /etc/letsencrypt/renewal-hooks/pre/stop-nginx.sh
echo 'cd /opt/avn && docker compose -f docker-compose.yml -f docker-compose.vps.yml start nginx' | sudo tee /etc/letsencrypt/renewal-hooks/post/start-nginx.sh
sudo chmod +x /etc/letsencrypt/renewal-hooks/pre/stop-nginx.sh /etc/letsencrypt/renewal-hooks/post/start-nginx.sh
```

Try it after the first deploy: `sudo certbot renew --dry-run` must end with *Congratulations*.

## 8. Backups

Before the first deploy, so the deploy can back up too.

```sh
sudo install -d -o avn -g avn -m 700 /var/backups/avn
sudo apt -y install rclone
rclone config            # add your B2 or R2 bucket, for example under the name "offsite"
echo 'RCLONE_REMOTE=offsite:<bucket name>' | sudo tee /etc/default/avn-backup
crontab -e               # add the line below: every night at 02:30 India time (21:00 UTC)
```

```cron
0 21 * * * bash /opt/avn/scripts/vps/backup.sh >> /var/backups/avn/backup.log 2>&1
```

Each run writes `db-<time>.dump` (the database) and `files-<time>.tgz` (uploaded files), checks
that the dump can be read, copies both off the server and deletes local copies older than 14 days.
Set the bucket itself to delete files after 30 days (lifecycle rule) so it does not grow for ever.

Without `RCLONE_REMOTE` the backups are only on this server; one disk failure would lose every
order. The script then warns in `backup.log`.

## 9. First deploy

```sh
cd /opt/avn
bash scripts/vps/deploy.sh
```

The first build takes 10–20 minutes. The script ends with `deploy: <commit> is live` once
`https://localhost/readyz` answers. Then:

```sh
dc ps                                   # every service "running"; backend "healthy"; migrate "exited (0)"
dc exec backend python manage.py check --deploy
dc logs --tail 50 celery_beat           # "Scheduler: Sending due task" within five minutes
dc logs --tail 50 clamav                # signatures loaded, "socket found, clamd started"
```

What the warnings of `check --deploy` mean is in [Render, step 4](PRODUCTION_RENDER.md#4-first-deploy);
`avn.W002` about local storage does not appear because `ALLOW_LOCAL_FILE_STORAGE=True`.

Open `https://shop.example.in`. Then:

- **Fill in the shop**: [Render, step 5](PRODUCTION_RENDER.md#5-fill-in-the-shop), with
  `dc exec backend python manage.py createsuperuser` instead of the Render shell.
- **Outside services**: [Render, step 6](PRODUCTION_RENDER.md#6-connect-the-outside-services). The
  Razorpay webhook is `https://api.example.in/api/v1/payments/webhook/`.
- **Watching from outside**: a free UptimeRobot (or similar) check of `https://api.example.in/readyz`
  every 5 minutes, alerting your phone and email.

## 10. Prove it works before customers arrive

Do the whole list in [Render, step 7](PRODUCTION_RENDER.md#7-prove-it-works-before-customers-arrive)
and [step 8](PRODUCTION_RENDER.md#8-the-owners-checks-in-detail), with these differences:

| On Render | On the VPS |
| --- | --- |
| *Shell* of `avn-prod-api` | `dc exec backend <command>` |
| "deploy again" | `bash scripts/vps/deploy.sh` |
| Render > *Metrics* | `docker stats` while you test |
| Visitor address: Render passes `CF-Connecting-IP` | nginx sets `X-Real-IP`; the audit log must still show your own address, from Wi-Fi and from mobile data |
| `direct-upload` goes to the API's address | it goes to the shop's own address (`https://shop.example.in/api/...`): nginx sends it to the API, past the shop's server |
| Restore a Neon branch | the restore drill below |
| Render *Rollback* | [rolling back](#11-every-later-release) below |

Extra for the VPS:

- [ ] **Uploads survive** ([PROD-012](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-012)): upload a product
  picture and a 3D model; the model ends with *Analysis: ok*. Run `dc up -d --force-recreate backend
  celery_worker analysis_worker`, then open both again.
- [ ] **Restart survives**: `sudo reboot`. Two minutes later the shop opens and `dc ps` shows
  everything running.
- [ ] **Backup off the server**: run `bash scripts/vps/backup.sh` and see both files in the bucket.
- [ ] **Restore drill** ([PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)), into a separate test
  database, so the shop is not touched:

  ```sh
  dump=$(ls -t /var/backups/avn/db-*.dump | head -1)
  dc exec -T postgres sh -c 'createdb -U "$POSTGRES_USER" restore_test'
  dc exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d restore_test --no-owner' < "$dump"
  dc exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d restore_test -c "select count(*) from orders_order"'
  dc exec -T postgres sh -c 'dropdb -U "$POSTGRES_USER" restore_test'
  ```

  The count must match the number of orders in Django admin. Write the date into PROD-008.
- [ ] **Certificate renewal**: `sudo certbot renew --dry-run`.

## 11. Every later release

1. Push to `main`. Wait for CI to be green.
2. On the server: `cd /opt/avn && bash scripts/vps/deploy.sh`. It backs up first, builds while the
   old version keeps serving, migrates, restarts the workers, then replaces the API and the shop one
   at a time: the new container starts beside the old one, and the old one stops only once the new
   one is healthy. **The shop keeps answering.** Two exceptions: about a second when a file in
   `infrastructure/nginx/` changed, and a short gap when Postgres or Redis itself changes.
   A request that arrives in the instant the old API closes can still fail; nginx does not send an
   order or payment a second time.
3. Open the shop, sign in, look at `dc logs --tail 50 backend celery_worker` and Sentry.

**If the new version does not start**, the script removes it and stops with `FAILED`. The old API and
shop keep serving, but the workers and the database are already new (and the API, if only the shop
failed): roll back or fix it soon.

**Migrations must suit the old code too.** The old version runs on the migrated database until it is
replaced (a minute or two). Adding a table or an optional column is safe. Do these in two releases:

| Change | First release | Next release |
| --- | --- | --- |
| Remove a column or table | Stop using it | Remove it |
| Rename a column | Add the new one, write both | Remove the old one |
| New required column | Add it with a database default (`db_default`) or optional | Make it required |

If a change cannot be split, stop the shop first: `dc stop nginx`, then deploy by hand.

**Rolling back.** The script prints the last commit that went live. `bash scripts/vps/deploy.sh <that commit>`
puts the old code back. It does not undo database changes. If the new version changed the database
in a way the old code cannot read, restore the backup the deploy took:

```sh
dc stop nginx frontend backend celery_worker celery_beat analysis_worker
dump=<the db-....dump written just before the bad deploy>
dc exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < "$dump"
bash scripts/vps/deploy.sh <previous commit>
```

Orders placed between the backup and the restore are lost from the database (Razorpay still has
the payments). That is why the deploy backs up first, and why migrations are tried on staging.

Restoring uploaded files (only after losing the server or a volume):
`dc run --rm --no-deps -T backend tar -C /app -xzf - < /var/backups/avn/files-<time>.tgz`.

**Losing the whole server.** New server, steps 4–8 (the same `.env`, kept safe outside the server,
for example in a password manager), first deploy, then restore the newest database and files from
the bucket as above, then point the domain at the new address.

## 12. What you look after

| How often | What |
| --- | --- |
| By itself | Ubuntu security updates (unattended-upgrades), certificate renewal, nightly backup, ClamAV signatures |
| Every week | `df -h` (disk under 80 %), `tail /var/backups/avn/backup.log`, the bucket has new files, UptimeRobot quiet |
| Every month | `sudo apt upgrade` and `sudo reboot` at a quiet hour (some updates need a restart); `docker system df` |
| Every deploy | `--pull` in the deploy script fetches patched base images (Python, Node, Postgres, nginx) |
| Every 3 months | The restore drill above |

## Known limits

- **One server.** If it fails, the shop is down until it is restarted or rebuilt from backups. The
  provider's snapshot add-on shortens that.
- **Deploys pause the shop for about 30 seconds** (Render swaps without a pause).
- **No graphs and alerts inside the server.** UptimeRobot and Sentry cover "down" and "errors". For
  Prometheus and Grafana, see the services in `docker-compose.staging.yml` (they need more memory).
- **Capacity is not measured** ([PROD-013](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-013)): 3 API
  processes with 4 threads each, as on Render.
