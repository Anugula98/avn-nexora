# Print agent: threat model and design (for approval, no agent code written yet)

Status: **server side built and tested** (`backend/labelprint`, protocol in `print_agent_protocol.md`) using the recommended
defaults below (design A, 10-minute expiry, signing key as a server secret). **The Windows agent is written** (`print-agent/`) with
the recommended defaults (Go; standard library only; console program started by a scheduled task). Decisions 2 to 4 below are still open, and
the agent is easy to change if you decide differently. What is and is not proven is in `print-agent/README.md`. The label side it will serve is built and tested
(`labels`: PDF and ZPL output, print history). Approve or change the decisions in section 7 first.

## 1. What the agent is for
Browsers cannot reliably print to a thermal printer without a dialog, and cannot print at all when the
shop is offline. A small Windows program next to the printer takes print work from AVN Nexora and sends it
to the printer. It must never become a way to attack the shop PC, the printer or the business.

Assets: the shop PC; the printer (and what it prints: wrong labels are a Legal Metrology and stock
risk); the device credential; product and price data in label jobs (not secret, but integrity matters);
later, receipts with customer data (higher sensitivity; out of scope for labels).

## 2. Two designs

| | A. Server-pull (recommended first) | B. Local listener on 127.0.0.1 |
| --- | --- | --- |
| How | Agent calls the server over HTTPS and asks for its jobs | Browser or POS app sends jobs to `http://127.0.0.1:port` |
| Inbound ports | **None** | One local port |
| Works offline | No | Yes |
| Main risk | Stolen device credential | **Any website can try to reach localhost** (CSRF, DNS rebinding), other local users and programs |
| Needed for | Label printing online | Offline POS receipts (phase O1) |

Recommendation: build **A first**. Add B later only for offline receipts, with the controls in section 5.

## 3. Trust model (design A)
1. **Enrolment.** An administrator creates a device in the admin and gets a one-time code (15 minutes, single use).
   The agent generates its own key pair on the PC and sends the public key with the code. The private key
   never leaves the PC (Windows DPAPI-protected file, readable only by the service account).
2. **Requests.** The agent signs each request with its key (short-lived, with a timestamp and nonce). A
   stolen network capture cannot be replayed.
3. **Jobs are signed by the server** (Ed25519, public key built into the agent). Each job has an id, an
   expiry (default 10 minutes), the printer it targets and the exact bytes to print. The agent refuses
   unsigned, expired or already-seen ids. A hijacked network path or a compromised proxy cannot inject prints.
4. **Revocation.** Revoking the device in the admin stops job delivery at once; the agent also refuses
   jobs when it cannot reach the server for longer than a configured time (default 24 h).

## 4. Threats and controls (STRIDE)

| # | Threat | Control |
| --- | --- | --- |
| 1 | Fake server sends harmful jobs | TLS with certificate checks; signed jobs; pinned signing key |
| 2 | Replay of an old job (wrong price on a label) | Job id seen-list, expiry, nonce |
| 3 | **Malicious ZPL**: `~DG`/`~DY` (store data on the printer), `^JU`/`^JW` (change printer settings), `~JR` (reset), `^SX`/`^SZ` (change alerts and language) | The agent **allow-lists commands**. Our generator only emits `^XA ^PW ^LL ^LH ^FO ^A0 ^FB ^FH ^FD ^FS ^BY ^BE ^BC ^BQ ^GB ^PQ ^XZ`; anything else, and any `~` command, is rejected and reported. Field data is `^FH_`-escaped by the server (tested), so a product name cannot add commands |
| 4 | Print flooding (wasting media, hiding a bad print) | Per-job label cap (5,000, already enforced) and a per-device rate limit on the server |
| 5 | Stolen device key | DPAPI storage, service account only, revocation, short request lifetimes, last-seen alerts in admin |
| 6 | Tampered agent or update | Code-signed installer and updates; update only from a signed manifest; version shown in admin |
| 7 | Agent runs with too much power | Windows service under a limited account; no admin rights; only the printer queue it is allowed to use |
| 8 | Wrong printer / wrong media | Job names the printer profile (dpi, width); the agent checks it against the installed printer and refuses a mismatch |
| 9 | Duplicate print after a crash | Job state machine: `queued, sent, printed, failed`; the agent records `sent` before writing and the server never re-sends a `sent` job without an operator choosing "retry" |
| 10 | Denial of service by killing the agent | Admin shows last-seen; jobs expire instead of piling up; the operator can print the PDF manually from `/admin/labels` |
| 11 | Logs leak data | Agent logs job ids and status only, never label content; rotating files with a size cap |

## 5. Extra controls for design B (offline receipts, later)
Bind to `127.0.0.1` only; reject any request whose `Origin` or `Host` is not on an allow-list (blocks
browser CSRF and DNS rebinding); require a per-device bearer token that is not stored in browser
storage; one request size limit; no CORS wildcard; the same command allow-list; the same signed-job rule
for anything that did not originate on this PC. Never accept raw printer commands from the page.

## 6. What must be built
Backend (**done**): `LabelPrinter` and `PrintAgent` (a *new* name: `manufacturing.Printer` and `printing.PrinterProfile`
already exist for 3D printing), `PrintTask` queue with the state machine, enrolment and signed-job
endpoints, a "Printers" admin screen. Agent (**written, partly proven**): console program (Windows service wrapper not done) (language: see decision 3), spooler raw
printing, ZPL allow-list, local queue, signed installer. Tests: signature, replay, expiry,
allow-list (including every dangerous command above), duplicate protection.

**Hardware certification.** ZPL output has not run on a real printer. Before go-live, print the seven starter
templates on each printer model at its real dpi and check: size, margins, gap calibration, barcode
scanning with the shop's own scanner, and 100 consecutive labels. Do not promise Bluetooth until a specific
model and its vendor protocol have passed the same checks.

## 7. Decisions needed from you
1. Approve design A first, B only for offline receipts?
2. Which printer models (and Windows versions) must be supported first? (Zebra ZD/GK series are the most common ZPL targets.)
3. Agent language: **Go** (one signed `.exe`, small, easy service) or **Python** (faster to write, larger installer)? Recommendation: Go.
4. Who holds the code-signing certificate and the job-signing key, and where is the signing key stored (cloud KMS or an encrypted server secret)?
5. Is a 10-minute job expiry and a 24-hour offline grace acceptable?
