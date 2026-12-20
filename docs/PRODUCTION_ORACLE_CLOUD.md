# Production Deployment Guide: Oracle Cloud Always Free Tier

This guide covers deploying the full **AVN Nexora** stack (`postgres`, `redis`, `backend`, `celery_worker`, `celery_beat`, `clamav`, `analysis_worker`, `frontend`, `nginx`) from `docker-compose.yml` onto **Oracle Cloud Infrastructure (OCI) Always Free Tier**, along with low-cost domain and business email setup. Replace `example.com` with your own domain everywhere.

> **Status (2026-12-20): a plan, not used yet.** The live services run on Render: see
> [Staging on Render](11-devops/STAGING_RENDER.md). Nothing here has been tried on an Oracle server.
> The start-up checks were run locally with the settings in step 5: without `CLAMAV_ENABLED` and a
> courier login, Django refuses to start (`avn.E001`, `avn.E003`); with them, the checks pass.

**Solve these before using this guide for real customers:**

- `infrastructure/nginx/production.conf` has no rules for `/admin/`, `/cms-admin/`, `/static/`, `/media/`
  and `/documents/` (`default.conf` has them). Without them, Django admin cannot be opened on the domain.
- 3D file checks do not work in Docker Compose yet:
  [PROD-012](PRODUCTION_LAUNCH_BLOCKERS.md#prod-012).
- `docker-compose.yml` has no volume for uploaded files and invoices, so a rebuilt container loses the ones
  kept on its own disk. Add a volume for `/app/private_storage` to `backend` and `celery_worker`, and back it up.

---

## 1. Choosing the Right OCI Always Free Compute Shape

Because the stack runs ClamAV (`clamav`), 3D analysis (`analysis_worker`), Django + Celery, PostgreSQL, Redis, and Next.js, **do not** use `VM.Standard.E2.1.Micro` (1 GB RAM).

Use **Ampere A1 Compute (`VM.Standard.A1.Flex`, ARM64)**:
- **Always Free Allowance:** Up to **4 OCPUs**, **24 GB RAM**, and **200 GB** total block/boot volume storage across your tenancy.
- **Architecture:** `aarch64` (ARM64). All base Docker images in `docker-compose.yml` (`postgres:16-alpine`, `redis:7-alpine`, `nginx:1.27-alpine`, `clamav/clamav:1.4`, Python, Node) support ARM64 natively when built on the VM.

---

## 2. Step-by-Step OCI Setup

### Step 1: Create the VM Instance
1. Sign up for an [Oracle Cloud Free Tier](https://www.oracle.com/cloud/free/) account (choose a home region close to your users, e.g., **Mumbai** or **Hyderabad**).
   > **Capacity tip:** Always Free A1 capacity can occasionally report *"Out of host capacity"* in high-demand regions. If this happens, try another Availability Domain, retry at off-peak hours, or upgrade to Pay-As-You-Go while staying strictly within the Always Free limits (≤ 4 OCPUs, ≤ 24 GB RAM, ≤ 200 GB storage).
2. Navigate to **Compute → Instances → Create Instance**:
   - **Image:** Ubuntu 24.04 Minimal (`aarch64`) or Ubuntu 22.04 (`aarch64`)
   - **Shape:** `VM.Standard.A1.Flex` → **4 OCPUs, 24 GB RAM** (or 2 OCPUs / 12 GB RAM if you want to reserve resources for a second VM)
   - **Networking:** Select/create a VCN with **Assign a public IPv4 address** enabled
   - **Boot Volume:** Set custom size to **100–200 GB**
   - **SSH Keys:** Generate and download the private key (`oci-prod.key`)
3. *(Recommended)* **Reserve a Static Public IP:**
   - Go to **Networking → IP Management → Reserved Public IPs**, reserve an IP, and attach it to your instance's primary VNIC so the IP never changes on reboot.

### Step 2: Open Ports 80 & 443 (Cloud + OS Firewalls)
Oracle Cloud blocks HTTP/HTTPS in **two** separate layers—both must be opened:

1. **OCI VCN Security List:**
   - Go to **Networking → Virtual Cloud Networks → `<your-vcn>` → Security Lists → Default Security List → Add Ingress Rules**:
     - Source CIDR: `0.0.0.0/0` | IP Protocol: `TCP` | Destination Port Range: `80`
     - Source CIDR: `0.0.0.0/0` | IP Protocol: `TCP` | Destination Port Range: `443`
2. **Ubuntu OS Firewall (`iptables`):**
   SSH into your VM and run:
   ```bash
   ssh -i oci-prod.key ubuntu@<YOUR_PUBLIC_IP>

   sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
   sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
   sudo netfilter-persistent save
   ```

### Step 3: Install Docker & Docker Compose
```bash
sudo apt-get update && sudo apt-get upgrade -y
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker
docker compose version
```

### Step 4: Configure DNS Records
In your domain registrar's DNS panel, add:
- `A` record: `@` → `<YOUR_PUBLIC_IP>`
- `A` record: `www` → `<YOUR_PUBLIC_IP>`

### Step 5: Clone the Repository & Configure `.env`
```bash
git clone <YOUR_REPO_URL> avn-nexora
cd avn-nexora
cp .env.example .env
```

Update `.env` for production (see `backend/config/settings/production.py` for enforced checks):

```env
# Django Core
DJANGO_SETTINGS_MODULE=config.settings.production
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=<generate-50-char-random-secret>
DJANGO_ALLOWED_HOSTS=example.com,www.example.com,backend,nginx
CSRF_TRUSTED_ORIGINS=https://example.com,https://www.example.com
CORS_ALLOWED_ORIGINS=https://example.com,https://www.example.com
CLIENT_IP_HEADER=X-Real-IP

# Database
POSTGRES_DB=avn_nexora
POSTGRES_USER=avn_nexora
POSTGRES_PASSWORD=<strong-random-password>
DATABASE_URL=postgres://avn_nexora:<strong-random-password>@postgres:5432/avn_nexora

# Frontend & Site URLs
NEXT_PUBLIC_SITE_URL=https://example.com
NEXT_PUBLIC_API_URL=https://example.com/api/v1
INTERNAL_API_URL=http://backend:8000/api/v1

# Virus scanner: required, or Django refuses to start (avn.E001)
CLAMAV_ENABLED=True
CLAMAV_HOST=clamav
CLAMAV_PORT=3310

# Storage (use Cloudinary OR set ALLOW_LOCAL_FILE_STORAGE=True with backed-up volumes)
CLOUDINARY_URL=
ALLOW_LOCAL_FILE_STORAGE=False

# Email (OCI blocks outbound port 25; always use port 587 or 465)
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp-relay.brevo.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=<your-smtp-user>
EMAIL_HOST_PASSWORD=<your-smtp-password>
DEFAULT_FROM_EMAIL=noreply@example.com

# Payments (Razorpay Live Keys)
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
RAZORPAY_WEBHOOK_SECRET=

# Shipping (leave DELIVERY_PROVIDER empty in production; configure via Django Admin flags)
# One courier login is required, or Django refuses to start (avn.E003)
DELIVERY_PROVIDER=
DELHIVERY_API_KEY=
DELHIVERY_PICKUP_LOCATION=
SHIPROCKET_WEBHOOK_TOKEN=<long-random-value>
```

`NEXT_PUBLIC_SITE_URL` is the shop's address without `/api/v1`. Links in emails use it, so the backend and the
worker need it as well as the shop.

Generate `DJANGO_SECRET_KEY` on the server with:
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

### Step 6: Obtain Free SSL Certificate (Let's Encrypt)
Your repository includes `infrastructure/nginx/production.conf`, which expects SSL certificates at `/etc/nginx/certs/fullchain.pem` and `/etc/nginx/certs/privkey.pem`.

1. Install Certbot and issue certificates before starting Nginx:
   ```bash
   sudo apt-get install -y certbot
   sudo certbot certonly --standalone -d example.com -d www.example.com
   ```
2. Create a `docker-compose.prod.yml` override file so `nginx` exposes port `443` and uses `production.conf` + your Let's Encrypt certs. It also gives the shop's build its own address, which `docker-compose.yml` does not pass on, and lets the backend reach the virus scanner:
   ```yaml
   services:
     backend:
       networks:
         - default
         - analysis_internal
     frontend:
       build:
         args:
           NEXT_PUBLIC_SITE_URL: ${NEXT_PUBLIC_SITE_URL}
     nginx:
       ports:
         - "80:80"
         - "443:443"
       volumes:
         - ./infrastructure/nginx/production.conf:/etc/nginx/conf.d/default.conf:ro
         - /etc/letsencrypt/live/example.com/fullchain.pem:/etc/nginx/certs/fullchain.pem:ro
         - /etc/letsencrypt/live/example.com/privkey.pem:/etc/nginx/certs/privkey.pem:ro
   ```
   > **Note:** If users upload large 3D files (`.stl`, `.obj`, `.3mf`), add `client_max_body_size 50M;` inside `server { ... }` in `infrastructure/nginx/production.conf`.

### Step 7: Build, Migrate & Launch
```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml build
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

Verify container health and run Django's deployment checks:
```bash
docker compose ps
docker compose exec backend python manage.py check --deploy
docker compose exec backend python manage.py createsuperuser
```

### Step 8: Automate SSL Renewal & Database Backups
1. **SSL Auto-Renewal (`sudo crontab -e`):**
   ```cron
   0 3 1 */2 * certbot renew --pre-hook "docker compose -f /home/ubuntu/avn-nexora/docker-compose.yml stop nginx" --post-hook "docker compose -f /home/ubuntu/avn-nexora/docker-compose.yml -f /home/ubuntu/avn-nexora/docker-compose.prod.yml start nginx"
   ```
2. **Daily PostgreSQL Backup (`crontab -e`):**
   ```cron
   0 2 * * * docker compose -f /home/ubuntu/avn-nexora/docker-compose.yml exec -T postgres pg_dump -U avn_nexora avn_nexora | gzip > /home/ubuntu/backups/db_$(date +\%F).sql.gz
   ```
   *(OCI Always Free also includes **20 GB of Object Storage** for off-server backup copies.)*

---

## 3. Low-Cost Domain & Business Email Recommendations

### Domain Registrars (Transparent, Low Renewal Cost)
Avoid registrars with cheap first-year promos that spike on renewal:
- **Cloudflare Registrar** *(best for `.com`, `.org`, `.net`)*: At-cost wholesale pricing (~\$10–\$11/yr for `.com`), free WHOIS privacy, and integrated DNS/DDoS protection. *(Does not currently support `.in`.)*
- **Porkbun** *(best for `.in`, `.co.in`, `.io`, `.com`)*: Low transparent pricing (~\$6–\$8/yr for `.in`, ~\$11/yr for `.com`) with free WHOIS privacy.
- **Namecheap / Spaceship**: Good alternative for `.in` domains (~₹500–₹700/yr).

### Business Email (`you@example.com`)
Separate **team inbox email** (`support@`, `hello@`) from **automated transactional email** (`noreply@` sent by Django):

#### A. Team Business Inbox
1. **Zoho Mail** *(Best value, especially in India)*:
   - **Forever Free Plan:** Up to **5 users**, 5 GB/user, webmail + custom domain (**\$0/month**). *(No IMAP/SMTP client access on the free tier.)*
   - **Mail Lite:** ~**₹59 / \$1 per user/month** (adds IMAP/POP/SMTP access).
2. **Cloudflare Email Routing + Gmail** *(Free)*:
   - Forward `support@example.com` → your Gmail for free if using Cloudflare DNS.
3. **Namecheap Private Email / Titan / Hostinger**:
   - ~\$1–\$1.50/user/month with standard IMAP/SMTP.

#### B. Transactional Email for Django (`EMAIL_HOST`)
Use a dedicated transactional SMTP provider on **port 587** (since OCI blocks port 25):
- **Brevo (formerly Sendinblue):** **300 emails/day free** forever.
- **Resend:** **3,000 emails/month free** (100/day).
- **Zoho ZeptoMail:** Pay-as-you-go (~\$2.50 per 10,000 emails, no monthly fee).

### Recommended Low-Cost Stack
- **Domain:** Porkbun (`.in`) or Cloudflare Registrar (`.com`)
- **Team Inbox:** Zoho Mail Free (or Mail Lite at ₹59/mo)
- **Django App SMTP:** Brevo or Resend free tier on port `587`
