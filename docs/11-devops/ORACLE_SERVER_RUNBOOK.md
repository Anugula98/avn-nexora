# Running the Oracle server, step by step

Written 2026-12-22 for the production server `avn-nexora-prod` on Oracle Cloud. How it was built is in
[Production on Oracle Cloud](../PRODUCTION_ORACLE_CLOUD.md); this page is for **using** it: signing
in, changing a setting, deploying and rolling back (also from a GitHub button), backups, the switch
from the rehearsal address to the real domain, and what to do when something breaks.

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
| Backups | `/var/backups/avn/` (`db-<time>.dump`, `files-<time>.tgz`, `backup.log`), every 4 hours: 02:30, 06:30, 10:30, 14:30, 18:30 and 22:30 India time |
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
| Anything else (mail, Razorpay, Delhivery, Sentry, Django) | `dc up -d` | Recreates every service whose settings changed; about 30 seconds of downtime for the API. Without a gap: deploy the live commit again (`bash scripts/vps/deploy.sh <commit>`) |

5. Check: `dc ps` (all Up) and `dc exec backend python manage.py check --deploy`.

To read one value without opening the file: `grep '^RAZORPAY_KEY_ID=' /opt/avn/.env`. Do not paste
secret values into chat, tickets or screenshots.

### The variables

The secrets marked *generated* were made on the server and must stay as they are (changing
`POSTGRES_PASSWORD` or `DATABASE_URL` locks the shop out of its own database).

| Variable | Rehearsal (now) | At launch | Who fills it in |
| --- | --- | --- | --- |
| `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `DATABASE_URL`, `METRICS_TOKEN`, `SHIPROCKET_WEBHOOK_TOKEN`, `SUPPORT_INBOUND_WEBHOOK_SECRET` | generated | unchanged | nobody |
| `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS`, `PUBLIC_API_ORIGIN`, `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_API_URL`, `INTERNAL_API_URL` | the sslip.io address | the domain ([step 8](#8-launch-day-from-the-rehearsal-address-to-the-real-domain)) | one `sed` command |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS` | `smtp.gmail.com`, `587`, `True` | `smtp.hostinger.com`, `587`, `True` | step 8 |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | the Gmail address and its app password | the Hostinger mailbox `info@avnnexora.com` and its password | you |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | `rzp_test_...` keys | `rzp_live_...` keys (Razorpay dashboard in Live mode > *API Keys*) | you |
| `RAZORPAY_WEBHOOK_SECRET` | generated; enter the same value in the Razorpay test webhook | enter it in the live webhook too (or set the live webhook's secret here) | you, in Razorpay |
| `DELHIVERY_API_KEY`, `DELHIVERY_PICKUP_LOCATION` | test key and test pickup name | live key and the pickup name exactly as in Delhivery's live panel | you |
| `DELHIVERY_TEST_MODE` | `true` | `false` | step 8 |
| `ALLOW_FAKE_COURIER` | `True` (needed while Delhivery is in test mode) | **delete the line** | step 8 |
| `SENTRY_DSN` | empty | the DSN from sentry.io (free plan) | you |
| `NEXT_PUBLIC_CONTACT_EMAIL`, `NEXT_PUBLIC_CONTACT_PHONE`, `NEXT_PUBLIC_CONTACT_CITY`, `NEXT_PUBLIC_FREE_SHIPPING_THRESHOLD` | empty | the shop's public contact details | you |
| `CLOUDINARY_URL`, `SHOP_PROXY_SECRET`, `LABEL_JOB_SIGNING_KEY`, Shiprocket | empty | empty (files stay on the server, no Cloudflare proxy, labels off, Shiprocket later) | nobody |

## 6. Deploy a new version

Once section 12 is set up, the **Deploy** button in GitHub does all of this without SSH.

1. Merge to `main` on GitHub and wait until CI is green.
2. Sign in as `avn` and run:

   ```sh
   cd /opt/avn && bash scripts/vps/deploy.sh
   ```

   It backs up first, builds the new images while the old ones keep serving, runs the database
   migrations, replaces the API and the shop without a gap and ends with `deploy: <commit> is live`. A deploy
   that changes the shop takes 5–15 minutes on this server. Deploy at a quiet hour.
3. Check: open the shop, sign in, `dc ps`, `dc logs --tail 50 backend celery_worker`.

A specific commit or tag: `bash scripts/vps/deploy.sh <commit>`.

## 7. Roll back

With section 12 set up: the **Rollback** button in GitHub.

The deploy prints `deploy: <previous> -> <new>`; the same lines are in `/opt/avn/deploy-history.log`.

```sh
cd /opt/avn && bash scripts/vps/deploy.sh <previous commit>
```

That puts the old code back but not the old database. If the bad version changed the database in a
way the old code cannot read, restore the backup the deploy took just before, as in
[VPS step 11](PRODUCTION_VPS.md#11-every-later-release).

## 8. Launch day: from the rehearsal address to the real domain

> **Do not run this list on the live server any more.** The shop moved to avnnexora.com on 2026-12-28,
> and its database holds the real products, stock, pages and accounts. What is left (the live keys, the
> last tests, opening the shop) is in [Final test and launch](FINAL_TEST_AND_LAUNCH.md). The list stays
> here for moving to another address or building a new server.

Do it in this order. Steps marked **you** need your accounts or passwords.

`<domain>` is `avnnexora.com`: the shop. `api.avnnexora.com` is the backend: staff sign in at
`https://api.avnnexora.com/admin/`.

1. **you, at Hostinger** (*Domains* > the domain > *DNS / Nameservers*): delete any existing `A`
   record for `@` and any record for `www` (Hostinger adds parking records), then add:

   | Type | Name | Points to | TTL |
   | --- | --- | --- | --- |
   | A | `@` | `<server IP>` | 3600 |
   | A | `www` | `<server IP>` | 3600 |
   | A | `api` | `<server IP>` | 3600 |

   Leave the mail records (MX, SPF, DKIM, DMARC) alone: they were in place on 2026-12-28. If they are
   ever lost: *Emails* > the domain > *DNS settings* shows the MX, SPF
   (`TXT`), DKIM (`CNAME` or `TXT`) and DMARC (`TXT`) records; Hostinger can add them for you with
   one button when the domain is in the same account.
2. **Wait** until the domain answers with the server's address. On your PC:
   `nslookup <domain>` and `nslookup api.<domain>` show `<server IP>`. Usually minutes, at most a day.
3. **Stop the rehearsal** (as `avn`): `dc stop nginx`.
4. **New certificate** (as `ubuntu`; port 80 must be free, which step 3 did). It replaces the
   rehearsal certificate under the same name:

   ```sh
   sudo certbot certonly --standalone --cert-name shop -d <domain> -d www.<domain> -d api.<domain>
   ```

   If it asks whether to change the names of the certificate, answer yes.
5. **Settings** (as `avn`): replace the address and switch off the rehearsal settings:

   ```sh
   cd /opt/avn
   sed -i 's/<server IP with dashes>\.sslip\.io/<domain>/g' .env
   # The backend's own address
   sed -i 's/^DJANGO_ALLOWED_HOSTS=.*/DJANGO_ALLOWED_HOSTS=<domain>,www.<domain>,api.<domain>,localhost/' .env
   sed -i 's#^CSRF_TRUSTED_ORIGINS=.*#CSRF_TRUSTED_ORIGINS=https://<domain>,https://api.<domain>#' .env
   sed -i 's#^CORS_ALLOWED_ORIGINS=.*#CORS_ALLOWED_ORIGINS=https://<domain>#' .env
   sed -i 's#^PUBLIC_API_ORIGIN=.*#PUBLIC_API_ORIGIN=https://api.<domain>#' .env
   sed -i 's#^WAGTAILADMIN_BASE_URL=.*#WAGTAILADMIN_BASE_URL=https://api.<domain>#' .env
   sed -i 's#^INTERNAL_API_URL=.*#INTERNAL_API_URL=https://api.<domain>/api/v1#' .env
   # Mail and rehearsal settings
   sed -i '/^ALLOW_FAKE_COURIER=/d; s/^DELHIVERY_TEST_MODE=.*/DELHIVERY_TEST_MODE=false/' .env
   sed -i 's/^EMAIL_HOST=.*/EMAIL_HOST=smtp.hostinger.com/' .env
   sed -i 's/^EMAIL_HOST_USER=.*/EMAIL_HOST_USER=info@<domain>/; s/^DEFAULT_FROM_EMAIL=.*/DEFAULT_FROM_EMAIL=info@<domain>/' .env
   sed -i 's/^NEXT_PUBLIC_CONTACT_EMAIL=.*/NEXT_PUBLIC_CONTACT_EMAIL=info@<domain>/' .env
   grep -c sslip .env      # 0
   grep -c 'api\.<domain>' .env   # 5; a missing line has to be added with nano
   ```

   Then **you** put in the live values with `nano .env` ([step 5](#5-change-a-setting-a-variable-in-env)):
   `EMAIL_HOST_PASSWORD` (of the mailbox `info@<domain>`), `RAZORPAY_KEY_ID` and
   `RAZORPAY_KEY_SECRET` (live), `DELHIVERY_API_KEY` and `DELHIVERY_PICKUP_LOCATION` (live),
   `SENTRY_DSN`, the other `NEXT_PUBLIC_CONTACT_*` values.
6. **Never delete the data of the live server.** During the rehearsal its database was emptied here,
   with commands that are no longer in this guide. Test orders are refunded or cancelled in Django admin
   instead ([final test, section 2](FINAL_TEST_AND_LAUNCH.md#2-the-full-test-with-test-keys)).
7. **Deploy** (rebuilds the shop with the domain): `bash scripts/vps/deploy.sh`.
8. **you**: create the admin account again ([step 4](#4-your-admin-account)), fill in the seller
   details (email `info@<domain>`: the shop, policies and invoices show the seller's email), turn on `courier_delhivery`, import the catalogue.
9. **you, in Razorpay Live mode** > *Webhooks*: `https://api.<domain>/api/v1/payments/webhook/` with the
   secret from `grep '^RAZORPAY_WEBHOOK_SECRET=' /opt/avn/.env`, events `payment.captured`,
   `payment.failed`, `refund.processed`, `refund.failed` (as in [Render, step 6](PRODUCTION_RENDER.md#6-connect-the-outside-services)).
10. Check: `dc exec backend python manage.py check --deploy` shows no `avn.W003` and no `avn.W005`;
    then the whole list in [VPS step 10](PRODUCTION_VPS.md#10-prove-it-works-before-customers-arrive).

## 9. Backups

Set up on 2026-12-22: `/var/backups/avn` (owner `avn`, mode 700) and this line in `avn`'s
`crontab -l`:

```cron
0 1-21/4 * * * bash /opt/avn/scripts/vps/backup.sh >> /var/backups/avn/backup.log 2>&1
```

It runs every 4 hours since 2026-12-30 (the server's clock is UTC); before that, once a night. If the
server is lost, up to 4 hours of data are lost with it.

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
| By itself | Ubuntu security updates, certificate renewal (twice a day check), a backup every 4 hours, virus signatures |
| Every week | `df -h /`, `tail /var/backups/avn/backup.log`, the bucket has new files |
| Every month | as `ubuntu`: `sudo apt update && sudo apt upgrade -y`, then `sudo reboot` at a quiet hour; afterwards `dc ps` |
| Every 3 months | The restore drill |

## 12. Deploy and roll back from GitHub (no SSH)

Two buttons in GitHub > *Actions*: **Deploy** ([`deploy.yml`](../../.github/workflows/deploy.yml))
and **Rollback** ([`rollback.yml`](../../.github/workflows/rollback.yml)). They run the same
`deploy.sh` as sections 6 and 7, and the whole deploy output shows in the run's log. A run that
fails on the server fails in GitHub too.

How it is kept safe:

- A **separate key** made only for GitHub, not your own `avn_oracle.key`. On the server this key
  can do nothing but run [`scripts/vps/deploy-gate.sh`](../../scripts/vps/deploy-gate.sh): no
  shell, no file copy, no tunnels. The gate accepts only `deploy <main, a tag or a commit on main>`
  and `rollback <a commit that was live before>`.
- **Deploy** checks first that the commit is on `main` and that CI passed on it.
- Both wait for **your approval click** (the GitHub environment `production`), and only one runs
  at a time.
- The server's identity is pinned (`DEPLOY_KNOWN_HOSTS`), so GitHub will not talk to an impostor.
- If GitHub loses the connection halfway, the deploy still finishes on the server; its log is in
  `~/deploy-logs/` (as `avn`).

### One-time setup

Do these once, in this order. PC steps are Windows PowerShell; replace `<server IP>` each time.

1. **Put the gate on the server.** Merge the change that added `scripts/vps/deploy-gate.sh` to
   `main`, wait for green CI, then deploy it once the old way (section 6). Check, signed in as
   `avn`: `ls /opt/avn/scripts/vps/deploy-gate.sh` shows the file.

2. **Make the GitHub key** (PC). When it asks for a passphrase, press Enter twice (GitHub cannot
   type one):

   ```powershell
   ssh-keygen -t ed25519 -C "github-actions-deploy" -f $HOME\.ssh\avn_github_deploy
   ```

   This makes `avn_github_deploy` (private, goes to GitHub) and `avn_github_deploy.pub` (public,
   goes to the server).

3. **Add it to the server, locked to the gate** (PC). This makes a backup of the key list
   (`authorized_keys.bak`) and adds one line with the lock in front of the key:

   ```powershell
   $pub = (Get-Content $HOME\.ssh\avn_github_deploy.pub -Raw).Trim()
   ```

   ```powershell
   $line = 'command="bash /opt/avn/scripts/vps/deploy-gate.sh",no-port-forwarding,no-agent-forwarding,no-pty,no-X11-forwarding,no-user-rc ' + $pub
   ```

   ```powershell
   $remote = 'cp ~/.ssh/authorized_keys ~/.ssh/authorized_keys.bak && sed -i -e ''$a\'' ~/.ssh/authorized_keys && tr -d ''\r'' >> ~/.ssh/authorized_keys'
   ```

   ```powershell
   $line | ssh -i $HOME\.ssh\avn_oracle.key avn@<server IP> $remote
   ```

4. **Check the lock** (PC). Your own sign-in must still work (section 2):

   ```powershell
   ssh -i $HOME\.ssh\avn_oracle.key avn@<server IP> "tail -n 1 ~/.ssh/authorized_keys"
   ```

   shows the line starting `command="bash /opt/avn/scripts/vps/deploy-gate.sh"`. And the new key
   must refuse anything else (this deploys nothing):

   ```powershell
   ssh -i $HOME\.ssh\avn_github_deploy avn@<server IP> hello
   ```

   must answer `deploy-gate: refused: unknown command 'hello'`. If it opens a shell or runs
   something, stop: the lock is not in place. Delete the line (step 8 of this list) and redo step 3.

5. **Copy the server's identity** (PC). This asks the server over your already-trusted sign-in, so
   the answer is genuine:

   ```powershell
   $hostkey = ssh -i $HOME\.ssh\avn_oracle.key avn@<server IP> "cat /etc/ssh/ssh_host_ed25519_key.pub"
   ```

   ```powershell
   "<server IP> $(($hostkey -split ' ')[0..1] -join ' ')" | Set-Clipboard
   ```

   The clipboard now holds one line like `203.0.113.7 ssh-ed25519 AAAA...`. Keep it for step 6.

6. **GitHub: the environment and the 3 secrets** (browser, on the repository):
   1. *Settings* > *Environments* > *New environment* > name `production` > *Configure
      environment*.
   2. Tick *Required reviewers*, add yourself, *Save protection rules*. (Leave *Prevent
      self-review* unticked, or you cannot approve your own runs.)
   3. *Deployment branches and tags* > *Selected branches and tags* > *Add deployment branch or tag
      rule* > `main`.
   4. Under *Environment secrets* > *Add environment secret*, three times (add them **here**, not
      under the repository's *Secrets and variables*, so only approved runs can read them):

      | Name | Value |
      | --- | --- |
      | `DEPLOY_HOST` | the server IP, nothing else |
      | `DEPLOY_KNOWN_HOSTS` | paste the line from step 5 |
      | `DEPLOY_SSH_KEY` | the private key: run `Get-Content $HOME\.ssh\avn_github_deploy -Raw \| Set-Clipboard` and paste, including the `-----BEGIN` and `-----END` lines |

7. **Keep the private key safe** (PC). Save `avn_github_deploy` in your password manager, then
   delete the file from the PC (GitHub has its copy; the `.pub` file can stay):

   ```powershell
   Remove-Item $HOME\.ssh\avn_github_deploy
   ```

8. **To take the key away later** (lost, leaked, or no longer wanted): signed in as `avn`, run
   `sed -i '/github-actions-deploy/d' ~/.ssh/authorized_keys`, then delete the 3 secrets in
   GitHub. Make a new key with steps 2–7.

### Deploy with the button

1. Merge to `main` and wait until CI is green.
2. GitHub > *Actions* > **Deploy** > *Run workflow*. Leave *Use workflow from* on `main` and the box
   on `main` (or type a tag or a commit hash) > *Run workflow*.
3. The first job checks the commit and CI. Then the run waits: open it > *Review deployments* >
   tick `production` > *Approve and deploy*.
4. Watch the log. It ends with `deploy: <commit> is live` and `deploy.sh exited with 0`, and the
   run turns green. Then check the shop as in section 6, step 3.

If it says *CI has not passed*, wait for CI to finish (or fix it) and run again. A red run after
the switch-over shows the same advice as section 10; you can roll back with the next button.

### Roll back with the button

GitHub > *Actions* > **Rollback** > *Run workflow*:

- **Empty box** = undo the last deploy (go back to the commit that was live before it).
- Or a commit from the *recent deploys* list the rollback prints, or from `deploy-history.log`
  (section 7). Only commits that were live before are accepted.

Approve it as above. As in section 7, this puts back the code, not the database.

Deploys from the server by hand (sections 6 and 7) still work, and a manual deploy and a button
deploy should not run at the same time.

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
- Nightly backup scheduled; the first backup ran.
- GitHub buttons (section 12) set up: deploy key added with the forced command, the key refuses
  anything but the gate (`hello` refused), environment `production` with the 3 secrets, private
  key removed from the PC. Manual deploy of `fb0f851` (the gate script), then **Deploy** run 1 on
  `fb0f851` and **Rollback** run 1 (empty box, back to `fb0f851`, the same commit) both green.

Restore drill 2026-12-26: 16 s, all 223 tables equal to the live database.

Reboot test 2026-12-26 (kernel update): shop and API back after 78 s, every service by itself.

Sentry 2026-12-26: `SENTRY_DSN` set, a test error arrived by email. The shop takes the DSN when it is
built, so after changing it press **Deploy**; the API and workers need `up -d` only.

Not yet: off-server copy, test order, emails received, a rollback to an
older commit (the button run above went back to the same commit), admin account, the real domain.
