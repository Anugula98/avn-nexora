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
| The server's stack (`avn-nexora-prod`) | <https://cloud.oracle.com/resourcemanager/stacks> |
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
   reclaim an idle free server (see [Known limits](#known-limits)). Then *Billing > Budgets* >
   *Create Budget*: the root compartment, monthly, amount 1. **A budget alone sends nothing:** open it >
   *Budget Alert Rules* > *Create Budget Alert Rule*: *Actual Spend*, *Percentage of Budget*, `100`,
   your email. Any charge is then noticed at once.

## 2. Create the server with the `avn-nexora-prod` stack

The server is already written down as a Resource Manager stack, `avn-nexora-prod`. It was saved from
the *Create instance* page on 2026-12-19. A *Plan* job on 2026-12-22 succeeded and lists what
*Apply* creates (5 resources, nothing changed or deleted):

| What | Value in the stack |
| --- | --- |
| Server | `avn-nexora-prod`, `VM.Standard.A1.Flex` (Ampere ARM), **2 OCPUs, 12 GB memory**, availability domain AD-1 |
| Image | Canonical Ubuntu **22.04** for ARM (`Canonical-Ubuntu-22.04-aarch64-2026.11.05-0`). The commands in this guide and the VPS guide work on it unchanged |
| Boot disk | 100 GB |
| Network | `vcn-20261219-1301` (10.0.0.0/16), subnet `subnet-20261219-1301` (10.0.0.0/24), an internet gateway and a route to the internet |
| Public IP | **None.** The stack says `assign_public_ip = false`, so you add one after Apply (below) |
| SSH key | The RSA key `ssh-key-2026-12-19` that Oracle made on 2026-12-19. Only the private key file you downloaded then can sign in (usually `ssh-key-2026-12-19.key` in *Downloads*) |

2 OCPUs and 12 GB are enough: the VPS guide needs 8 GB. The free allowance goes up to 4 OCPUs and
24 GB; grow later with *Edit* on the server page (the server restarts).

**Before Apply, find the private key file.** Without it nobody can sign in to the server. If it is
lost, do not apply: the stack's Terraform files must first get a new public key.

**Apply.** <https://cloud.oracle.com/resourcemanager/stacks> > `avn-nexora-prod` > *Actions* >
**Apply** > *Apply*. The job takes 2 to 5 minutes; its *Logs* end with `Apply complete! Resources: 5 added`.

If the job fails with *Out of host capacity* for `VM.Standard.A1.Flex`, Hyderabad has no free ARM room
at that moment (it has only one availability domain). The network may already be created; that is
fine. Press *Apply* again later, for example late at night, until it succeeds. Pay As You Go (step 1)
usually gets room sooner and still costs nothing inside the free limits: on 2026-12-22 the Apply
right after the upgrade succeeded, where the one before it had failed.

**Add the public address.** <https://cloud.oracle.com/compute/instances> > `avn-nexora-prod` >
*Networking* > the VNIC > *IP administration* > the private address > *Edit* > **Ephemeral public IP**
(free). Copy the **Public IP address**.

**Sign in once to check** (PowerShell on your PC; the key file must be readable by you alone):

```powershell
icacls "$env:USERPROFILE\Downloads\ssh-key-2026-12-19.key" /inheritance:r /grant:r "$($env:USERNAME):R"
ssh -i "$env:USERPROFILE\Downloads\ssh-key-2026-12-19.key" ubuntu@<public IP>
```

**After the server exists, never press *Destroy* on this stack**: it deletes the server, the shop and
its database. Do not press *Apply* again either: the server now has a public address the stack does
not know about, and Terraform may try to rebuild the server to undo it. Change the server on its own
page instead.

## 3. Open the web ports

Oracle has two firewalls, and both must allow ports 80 and 443.

**Oracle's network.** <https://cloud.oracle.com/networking/vcns> > `vcn-20261219-1301` > *Security Lists* >
*Default Security List* > *Add Ingress Rules*, twice:

| Source CIDR | IP protocol | Destination port |
| --- | --- | --- |
| `0.0.0.0/0` | TCP | `80` |
| `0.0.0.0/0` | TCP | `443` |

**The server's own firewall.** Sign in from PowerShell: `ssh ubuntu@<public IP>`. Oracle's Ubuntu image
blocks every port except SSH with its own `iptables` rules. **Do not use `ufw` here** as the VPS guide
does; on this image it conflicts with those rules. Instead:

```sh
# The new rules must come before the REJECT rule, whose number differs between images
# (5 on Canonical-Ubuntu-22.04-aarch64-2026.11.05-0), so look it up.
n=$(sudo iptables -L INPUT -n --line-numbers | awk '$2=="REJECT" {print $1; exit}')
sudo iptables -I INPUT "$n" -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo iptables -I INPUT "$n" -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo netfilter-persistent save
sudo iptables -L INPUT -n --line-numbers
```

The last command must show `dpt:80` and `dpt:443` **above** the `REJECT` line. A rule below it never
takes effect.

## 4. Make the server safe

Done on `avn-nexora-prod` on 2026-12-22. Two accounts, both signing in with the same key:

| Account | Used for | Admin rights (`sudo`) |
| --- | --- | --- |
| `ubuntu` | Oracle's own account: updates, firewall, certificates, anything with `sudo` | Yes, no password |
| `avn` | Owns and runs the shop: `/opt/avn`, Docker, deploys, backups | **No**, and no password |

A mistake or a leak in the shop's account then cannot change the system. Where the VPS guide runs a
`sudo` command as `avn`, run it as `ubuntu` instead.

Sign in as `ubuntu` and run these in order.

**1. The shop's account**, with the same key as `ubuntu`:

```sh
sudo adduser --disabled-password --gecos "AVN Nexora shop" avn
sudo install -d -o avn -g avn -m 700 /home/avn/.ssh
sudo install -o avn -g avn -m 600 /home/ubuntu/.ssh/authorized_keys /home/avn/.ssh/authorized_keys
```

From your PC, `ssh -i <key file> avn@<public IP>` must work **before** you go on.

**2. SSH: keys only, no root, at most 3 tries per connection.** sshd uses the first value it reads,
and it reads `sshd_config.d` in name order, so `00-` wins over Oracle's own `60-` file:

```sh
printf '%s\n' 'PermitRootLogin no' 'PasswordAuthentication no' 'KbdInteractiveAuthentication no' \
  'PubkeyAuthentication yes' 'MaxAuthTries 3' 'X11Forwarding no' \
  | sudo tee /etc/ssh/sshd_config.d/00-avn-hardening.conf
sudo sshd -t && sudo systemctl reload ssh
```

`sshd -t` checks the file first; if it reports an error, nothing is reloaded. Keep your SSH window
open and test a new sign-in from another window before closing it.

**3. Updates, automatic security updates and fail2ban.** Right after the server's first start,
Ubuntu's own update run holds the package lock for a while; `Lock::Timeout` makes `apt-get` wait for
it instead of failing:

```sh
export DEBIAN_FRONTEND=noninteractive
APT="sudo -E apt-get -y -o DPkg::Lock::Timeout=900 -o Dpkg::Options::=--force-confold"
$APT update && $APT upgrade && $APT install fail2ban unattended-upgrades
printf '%s\n' 'APT::Periodic::Update-Package-Lists "1";' 'APT::Periodic::Unattended-Upgrade "1";' \
  | sudo tee /etc/apt/apt.conf.d/20auto-upgrades
printf '%s\n' '[DEFAULT]' 'bantime = 1h' 'findtime = 10m' 'maxretry = 5' '' '[sshd]' 'enabled = true' \
  | sudo tee /etc/fail2ban/jail.local
sudo systemctl enable --now fail2ban && sudo systemctl restart fail2ban
```

fail2ban then blocks an address for an hour after 5 wrong SSH sign-ins within 10 minutes. A few
kernel packages may be *kept back*: Ubuntu releases them gradually, and the automatic updates
install them later.

**4. 4 GB swap**, used only when memory is really short:

```sh
sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-avn-swap.conf && sudo sysctl -p /etc/sysctl.d/99-avn-swap.conf
```

**5. Restart** if the updates ask for it: `[ -f /var/run/reboot-required ] && sudo reboot`. Sign in
again after a minute.

**Do not turn on `ufw`.** Oracle's image has it installed but inactive. Step 3's `iptables` rules are
the server's firewall, and `ufw` would conflict with them.

**Check**, from your PC: signing in as `ubuntu` and as `avn` works, while `root@<IP>` and any
password sign-in answer *Permission denied (publickey)*. On the server, after the restart:

```sh
sudo sshd -T | grep -Ei '^(permitrootlogin|passwordauthentication|maxauthtries) '   # no, no, 3
sudo iptables -L INPUT -n --line-numbers   # 80 and 443 above REJECT
swapon --show                              # /swapfile 4G
sudo fail2ban-client status sshd
sudo ufw status                            # inactive
```

## 5. Domain

At your domain's DNS, as in [VPS step 3](11-devops/PRODUCTION_VPS.md#3-point-the-domain-at-the-server):
an `A` record for `@` and one for `www`, both to the server's public IP. Wait until
`nslookup shop.example.in` on your PC shows that address.

## 6. Docker, the code and the settings

[VPS step 5](11-devops/PRODUCTION_VPS.md#5-install-docker-and-get-the-code) and
[VPS step 6](11-devops/PRODUCTION_VPS.md#6-write-the-production-settings) unchanged. The repository
address for `git clone` is `https://github.com/Anugula98/avn-nexora.git`.

Run the `sudo` commands of those steps as `ubuntu` (installing Docker, `sudo usermod -aG docker avn`,
`sudo install -d -o avn -g avn /opt/avn`) and everything else as `avn` (`git clone`, `.env`, deploys).

**Virus scanner on ARM.** The server's processor is ARM. The `clamav/clamav:1.4` image has no ARM build;
`clamav/clamav-debian:1.4`, ClamAV's own image, does (checked with `docker manifest inspect` on
2026-12-22), so `docker-compose.vps.yml` uses it. It works on Intel/AMD servers too. Every other
image in the stack has an ARM build. The shop's own images are built on the server.

**Done on `avn-nexora-prod` on 2026-12-22:**

- Docker 29.10 and Compose 5.8 from Docker's own apt repository (`download.docker.com`, signed with
  its key) instead of the `get.docker.com` script; `avn` is in the `docker` group.
- `/opt/avn` holds the code (`git clone` as `avn`) and the `dc` alias for the production stack.
- `/opt/avn/.env` (mode 600, owner `avn`) was written from `.env.example` with the values of VPS step 6.
  Its secrets (Django key, database password, Razorpay webhook secret, Shiprocket and support
  webhook tokens, metrics token) were generated on the server with Python's `secrets` and never
  shown or copied anywhere. The six address settings hold `CHANGE-ME-DOMAIN` until the domain exists:
  `sed -i 's/CHANGE-ME-DOMAIN/shop.example.in/g' /opt/avn/.env`. Still empty: mail login, contact
  details, Razorpay live keys, Delhivery key and pickup name, Sentry.
- **The first ARM build worked:** `dc build` built backend, worker, scheduler, migrate (766 MB each,
  one image), the 3D checker (729 MB) and the shop (357 MB) with no error. The shop image contains
  the address, so `deploy.sh` rebuilds it after the domain is set.

**Mail from this server.** Oracle blocks outgoing port 25; ports 587 and 465 are open. Checked on
2026-12-22: `smtp.hostinger.com:587` answers and STARTTLS gives TLS 1.3. For Hostinger mail:
`EMAIL_HOST=smtp.hostinger.com`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=True`, the mailbox address and its
password as `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD`, and that address in `DEFAULT_FROM_EMAIL`.
Hostinger limits how many mails one mailbox sends a day, by plan; check the figure in hPanel against
the expected orders. Add Hostinger's SPF, DKIM and DMARC records so the mails do not land in spam.

## 7. HTTPS

[VPS step 7](11-devops/PRODUCTION_VPS.md#7-https-certificate) unchanged (Let's Encrypt, free).

Before the domain exists, `<IP with dashes>.sslip.io` (a free name that always points to that IP)
gets a certificate the same way, for a rehearsal with test keys. The switch to the real domain is in
[Running the Oracle server, step 8](11-devops/ORACLE_SERVER_RUNBOOK.md#8-launch-day-from-the-rehearsal-address-to-the-real-domain).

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
- **One server.** If it fails, the shop is down until it is restored from the off-site backup. The
  database was restored from there on 2026-12-29; setting up a whole new server was never rehearsed, and
  it needs the safe copy of the settings ([PROD-008](PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)).
- **Rehearsal running, not launched.** The first try by hand (2026-12-22, free trial account,
  Hyderabad) stopped at *Out of capacity*. The `avn-nexora-prod` stack's Plan succeeded on 2026-12-22.
  Its first Apply (2026-12-22, 09:55 UTC) created the network, subnet, internet gateway and route
  table, then stopped at *500-InternalError, Out of host capacity* for the server. After the upgrade
  to Pay As You Go, the second Apply (2026-12-22, 11:35 UTC) created the server in 34 seconds: running,
  2 OCPUs, 12 GB, Ubuntu 22.04. The same day it got an ephemeral public IP and the account a budget
  of 1 a month with an email alert at 100 % of actual spend, and the Default Security List the
  ingress rules for TCP 80 and 443. The server's own firewall allows 80 and 443 too (saved in
  `/etc/iptables/rules.v4`): from outside, both ports now answer "connection refused" (nothing listens
  yet) instead of timing out. Step 4 (accounts, SSH, updates, fail2ban, swap) was done the same day and survives a restart.
  Step 6 the same day: Docker, the code, `.env` without the domain and outside accounts, and a
  successful first ARM build. Later that day a rehearsal at the free `<IP with dashes>.sslip.io`
  address, with test keys and a test mailbox: Let's Encrypt certificate (renewal dry run passed),
  first deploy of `e68b954` with every service up and `/readyz` 200, nightly local backups. Using
  the server from now on, and the switch to the real domain:
  [Running the Oracle server](11-devops/ORACLE_SERVER_RUNBOOK.md). Still to do: the domain (step 5),
  live keys, off-server backups, the step 10 checks.
