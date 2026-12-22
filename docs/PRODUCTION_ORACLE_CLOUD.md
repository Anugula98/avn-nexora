# Production on Oracle Cloud's free server, click by click

**Launch status: NO-GO** until every check in step 10 passes. See the [launch blockers](PRODUCTION_LAUNCH_BLOCKERS.md).

Written 2026-12-22. The whole shop (API and admin, worker, scheduler, 3D file checker, virus
scanner, database, Redis, shop and nginx) runs on **one Oracle Cloud Always Free server**: ₹0 a
month for the server. It uses the repository's VPS setup (`docker-compose.vps.yml`, checked in Docker
Compose on a PC on 2026-12-21). This page adds what is particular to Oracle; the settings, HTTPS,
backups and deploy steps are in [Production on one VPS](11-devops/PRODUCTION_VPS.md), linked
step by step below.

**Why not Render's free plan:** it has no free background worker, its free web services have
512 MB (the virus scanner needs 2 to 4 GB) and sleep after 15 minutes, and its free database is
deleted after 30 days ([Render: Deploy for free](https://render.com/docs/free)). Production's
start-up checks refuse to run without the scanner (`avn.E001`).

What you take on: **server updates, backups and watching the server are yours.** Never paste a key or
password into a chat, a ticket or a file in git.

## Every address you need

| What | Address |
| --- | --- |
| Oracle sign-up | <https://signup.cloud.oracle.com/> |
| Oracle console | <https://cloud.oracle.com/> |
| Create the server | <https://cloud.oracle.com/compute/instances/create> |
| Your servers | <https://cloud.oracle.com/compute/instances> |
| Networks (to open ports 80 and 443) | <https://cloud.oracle.com/networking/vcns> |
| Backup storage (Object Storage, 20 GB free) | <https://cloud.oracle.com/object-storage/buckets> |
| Always Free limits | <https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm> |
| The code | <https://github.com/Anugula98/avn-nexora> |
| Razorpay dashboard | <https://dashboard.razorpay.com/> (API keys: *Account & Settings > API Keys*; webhooks: *Account & Settings > Webhooks*) |
| Delhivery | <https://one.delhivery.com/> (API key, pickup location, wallet) |
| Mail, for example Brevo (300 mails a day free) | <https://app.brevo.com/> (*SMTP & API > SMTP*) |
| Error alerts: Sentry | <https://sentry.io/signup/> |
| Is the shop up? UptimeRobot (free) | <https://uptimerobot.com/> |
| HTTPS certificate (free, used by `certbot` on the server) | <https://letsencrypt.org/> |

After the deploy, on your own domain (`shop.example.in` below):

| Page | Address |
| --- | --- |
| Shop | `https://shop.example.in/` |
| Django admin: orders, stock, sellers, staff | `https://shop.example.in/admin/` |
| Content pages (policies) | `https://shop.example.in/cms-admin/` |
| Health check (for UptimeRobot) | `https://shop.example.in/readyz` |
| Razorpay webhook (enter it at Razorpay) | `https://shop.example.in/api/v1/payments/webhook/` |

## What to download

| Where | What | Needed for |
| --- | --- | --- |
| Your PC | Nothing for SSH: Windows has `ssh` and `ssh-keygen` built in (PowerShell) | Signing in to the server |
| Your phone | An authenticator app, for example Google Authenticator or Microsoft Authenticator | Django admin asks for a six-digit code at every staff sign-in |
| The server | Docker, `certbot`, `rclone`, `netfilter-persistent`: installed by the commands below, nothing to download by hand | Running the shop, HTTPS, backups |
| Shop PC with the label printer, **later** | The AVN print agent, built from `print-agent/` with Go 1.22+ (<https://go.dev/dl/>), and the printer maker's Windows driver | Only once label printing (`label_management`) is switched on; see `print-agent/README.md` |

## 1. Oracle account

1. Open <https://signup.cloud.oracle.com/>. Oracle asks for a card to confirm who you are; Always
   Free resources are not charged.
2. **Home region:** choose **India South (Hyderabad)** or **India West (Mumbai)**. You cannot change it
   later, and Always Free servers exist only in the home region.
3. Recommended once the account works: *Billing > Upgrade and Manage Payment*, **Pay As You Go**.
   You still pay nothing while you stay inside the Always Free limits, and Oracle then does not
   reclaim an idle free server (see [Known limits](#known-limits)). Set a budget alert of ₹1 at
   *Billing > Budgets* so any charge is noticed at once.

## 2. Create the server

At <https://cloud.oracle.com/compute/instances/create>:

| Field | Choose |
| --- | --- |
| Name | `avn-prod` |
| Image | **Canonical Ubuntu 24.04** (*Change image*) |
| Shape | *Change shape* > **Ampere** > `VM.Standard.A1.Flex`, **4 OCPUs, 24 GB memory** (the whole free allowance) |
| Networking | *Create new virtual cloud network* with a new public subnet. The public IPv4 switch may be locked while the network is new: add the address after creating (below) |
| SSH keys | *Upload public key*: on your PC run `ssh-keygen -t ed25519` in PowerShell, then upload `C:\Users\<you>\.ssh\id_ed25519.pub` |
| Boot volume | *Specify a custom size*: **150 GB** (free up to 200 GB in total) |

*Create*. When it says **Running**, open the server > *Networking* > the VNIC > *IP administration*
> the private address > *Edit* > **Ephemeral public IP** (free) if it has no public address yet. Copy
the **Public IP address**.

If Oracle answers *Out of capacity for shape VM.Standard.A1.Flex in availability domain AD-1*, the
region has no free ARM room at that moment. Hyderabad and Mumbai have only one availability domain,
and a smaller size (2 OCPUs, 12 GB) was refused as well on 2026-12-22. What helps: Pay As You Go
(step 1), then try again; or try late at night. 2 OCPUs and 12 GB are enough to start (the VPS guide
needs 8 GB); grow the shape later with *Edit* on the server page.

## 3. Open the web ports

Oracle has two firewalls, and both must allow ports 80 and 443.

**Oracle's network.** <https://cloud.oracle.com/networking/vcns> > your network > *Security Lists* >
*Default Security List* > *Add Ingress Rules*, twice:

| Source CIDR | IP protocol | Destination port |
| --- | --- | --- |
| `0.0.0.0/0` | TCP | `80` |
| `0.0.0.0/0` | TCP | `443` |

**The server's own firewall.** Sign in from PowerShell: `ssh ubuntu@<public IP>`. Oracle's Ubuntu image
blocks every port except SSH with its own `iptables` rules. **Do not use `ufw` here** as the VPS guide
does; on this image it conflicts with those rules. Instead:

```sh
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

## 4. Make the server safe

Follow [VPS step 4](11-devops/PRODUCTION_VPS.md#4-make-the-server-safe) with these changes:

- Oracle signs you in as `ubuntu` with your key, not as `root`; run the `adduser avn` part with `sudo`.
- **Leave out the `ufw` line** (step 3 above did the firewall).
- Keep the rest: no password sign-in, no root over SSH, automatic security updates, `fail2ban`, swap.

## 5. Domain

At your domain's DNS, as in [VPS step 3](11-devops/PRODUCTION_VPS.md#3-point-the-domain-at-the-server):
an `A` record for `@` and one for `www`, both to the server's public IP. Wait until
`nslookup shop.example.in` on your PC shows that address.

## 6. Docker, the code and the settings

[VPS step 5](11-devops/PRODUCTION_VPS.md#5-install-docker-and-get-the-code) and
[VPS step 6](11-devops/PRODUCTION_VPS.md#6-write-the-production-settings) unchanged. The repository
address for `git clone` is `https://github.com/Anugula98/avn-nexora.git`.

**Virus scanner on ARM.** The server's processor is ARM. The `clamav/clamav:1.4` image has no ARM build;
`clamav/clamav-debian:1.4`, ClamAV's own image, does (checked with `docker manifest inspect` on
2026-12-22), so `docker-compose.vps.yml` uses it. It works on Intel/AMD servers too. Every other
image in the stack has an ARM build. The shop's own images are built on the server; that first build
is also the first ARM build, so watch it for errors.

## 7. HTTPS

[VPS step 7](11-devops/PRODUCTION_VPS.md#7-https-certificate) unchanged (Let's Encrypt, free).

## 8. Backups off the server

Oracle's Object Storage has **20 GB free**: enough for daily database backups and the uploaded files.

1. <https://cloud.oracle.com/object-storage/buckets> > *Create Bucket* > name `avn-backups`,
   **Private**.
2. Your user menu (top right) > *My profile* > *Customer secret keys* > *Generate secret key*. Copy the
   secret at once: Oracle shows it only once. Note the *Access key* too.
3. On the server: `sudo apt -y install rclone`, then `rclone config`: new remote `offsite`, type **S3**,
   provider **Other**, the access key and secret, endpoint
   `https://<namespace>.compat.objectstorage.<region>.oraclecloud.com` (the namespace is on the
   bucket's page; the region is for example `ap-hyderabad-1`).
4. Follow [VPS step 8](11-devops/PRODUCTION_VPS.md#8-backups) with `RCLONE_REMOTE=offsite:avn-backups`.

A backup kept only on the same server is lost with the server. Restore one to a test database once
before launch ([PROD-008](PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)).

## 9. First deploy and the outside services

[VPS step 9](11-devops/PRODUCTION_VPS.md#9-first-deploy) (`bash scripts/vps/deploy.sh`), then:

- **Razorpay (live mode) > Webhooks:** `https://shop.example.in/api/v1/payments/webhook/`, the
  `RAZORPAY_WEBHOOK_SECRET` from your `.env`, events `payment.captured`, `payment.failed`,
  `refund.processed`, `refund.failed`.
- **Mail DNS:** the SPF, DKIM and DMARC records your mail provider shows; without them mails land in spam.
- **Django admin:** `dc exec backend python manage.py createsuperuser`, sign in at `/admin/`, set up
  two-step sign-in, then fill in *Checkout > Sellers* (legal name, PAN, address, bank; **GSTIN empty**
  until registered), and turn on `courier_delhivery` in *Feature flags*.
- **UptimeRobot:** an HTTP check of `https://shop.example.in/readyz` every 5 minutes, with alerts to
  your phone. **Sentry:** alerts to a person.

## 10. Prove it works before customers arrive

[VPS step 10](11-devops/PRODUCTION_VPS.md#10-prove-it-works-before-customers-arrive): email, visitor
addresses, virus scanner, 3D files, one real payment, parcel, return and refund. Write the evidence
into the findings in the [launch blockers](PRODUCTION_LAUNCH_BLOCKERS.md).

## Known limits

- **Oracle may reclaim an idle free server.** For accounts on the free plan only, Oracle can take back
  a server that stays nearly idle for 7 days ([Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)).
  The virus scanner keeps memory use up, but Pay As You Go (step 1) removes the risk.
- **One server.** If it fails, the shop is down until it is restored from the off-site backup. Rehearse
  that once ([PROD-009](PRODUCTION_LAUNCH_BLOCKERS.md#prod-009)).
- **Not run on a real Oracle server yet.** The first try (2026-12-22, free trial account, Hyderabad)
  stopped at *Out of capacity*. The ARM build of the shop's own images is untested.
