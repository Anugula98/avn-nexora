# Print agent protocol v1 (server side and the Go agent are built; see `print-agent/`)

Everything here is enforced by `backend/labelprint` and exercised by `backend/labelprint/tests/test_queue.py`,
whose `Agent` class is a working reference implementation of the agent's side.
Base path `/api/v1/labelprint/`. All routes answer 404 while the `label_management` flag is off.

## Server setup (once)
1. `python manage.py make_label_signing_key` and store the output as the secret `LABEL_JOB_SIGNING_KEY`
   (32 random bytes, base64). Without it no order can be queued (staff see an explanation).
   Optional: `LABEL_TASK_TTL_SECONDS` (default 600) = how long an order may wait before it expires.
2. In the API (or later the admin screen): create an agent (`POST agents/ {"name"}`). The answer contains a
   one-time `enrolment_code` (valid 15 minutes, shown once). Create a printer (`POST printers/`) with the
   Windows queue name, dpi, media width and the agent.

## Agent, first run
Generate an Ed25519 key pair; keep the private key in a DPAPI-protected file readable only by the
service account. `POST agent/enrol/ {"code", "public_key" (raw 32 bytes, base64), "version"}` returns
`{"agent_id", "server_public_key", "poll_seconds"}`. Pin `server_public_key`. The code works once.
(Limit: 10 attempts per hour per address.)

## Every later request: signed headers
`X-Agent-Id`, `X-Agent-Timestamp` (unix seconds, within 5 minutes of server time), `X-Agent-Nonce`
(16 to 64 chars of `A-Za-z0-9_-`, never reused), `X-Agent-Signature` = base64 of the Ed25519 signature over

    avn-agent-v1\n<METHOD>\n<path including ?query>\n<timestamp>\n<nonce>\n<sha256 hex of the body bytes>

(joined with `\n`, no trailing newline; an empty body hashes the empty string).

## Polling
`GET agent/tasks/` every `poll_seconds`. Each order in the answer is marked *sent* by the server in the
same step and is **never delivered again**: if the agent crashes after receiving one, it appears as "stuck"
in `GET tasks/` after 5 minutes and staff queue a new order (a reprint, with a reason).

    {"task_id", "printer_code", "windows_queue", "dpi", "expires_at" (UTC, "YYYY-MM-DDTHH:MM:SSZ"),
     "zpl", "zpl_sha256", "signature"}

## What the agent must check before printing (all of it, in order)
1. `sha256(zpl)` equals `zpl_sha256`.
2. `signature` (base64) verifies with the pinned server key over the bytes
   `avn-print-v1\n<task_id>\n<printer_code>\n<windows_queue>\n<dpi>\n<expires_at>\n<zpl_sha256>`.
3. `expires_at` is in the future; `task_id` was not seen before (keep a seen-list on disk).
4. `printer_code`/`windows_queue` are a printer this agent is configured for, and `dpi` matches it.
5. **Command allow-list.** Every `^` or `~` in the script starts a command. Refuse the whole order if any
   `~` command appears, or any `^` command other than
   `XA XZ PW LL LH FO FB FH FD FS BY BE BC BQ GB PQ` and `^A` (font, e.g. `^A0N`). Refuse non-ASCII or
   control characters (other than CR/LF) and scripts over 4,000,000 bytes. Field data cannot hide a command: the
   server writes `^` and `~` inside data as `_5E` and `_7E` (see `labels/zpl.py: find_disallowed`).
Only then send the bytes to `windows_queue` as raw data. Never print anything the checks refused.

## Reporting
Write `sent` state to local disk **before** writing to the printer. Then
`POST agent/tasks/{task_id}/result/ {"outcome": "printed"|"failed", "error": "<=255 chars"}`.
Repeating the same outcome is harmless; a conflicting one answers 409. Do not log label content.

## Staff side
`GET/POST agents/`, `POST agents/{id}/revoke/` (cancels waiting orders, cuts the agent off at once),
`GET signing-key/`, `GET/POST printers/`, `PATCH printers/{id}/`, `GET/POST tasks/`
(`{"label_job_id","printer_id","reason"}`; a job printed before needs a reason), `POST tasks/{id}/cancel/`.
Queue refusals (400): printer off or without an active agent, A4 sheet template, label wider than the
printer's media, job already waiting on that printer, signing key missing, script fails the allow-list.
A refused order leaves no print history behind.
