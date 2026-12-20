# Windows pilot checklist (one PC, one printer)

Purpose: turn the things that could only be *compiled*, not *run*, into **pass/fail results**. Do it on a test PC
and a spare roll before any shop uses it. Record the result of every line. A "fail" means do not go live.

Prepare: a Windows 10/11 PC, one thermal printer (note the exact model and its dpi), a staging copy of the site
with `label_management` on and `LABEL_JOB_SIGNING_KEY` set, a barcode scanner, the signed or unsigned
`printagent.exe` (`go build`, see `print-agent/README.md`).

## A. Install and key protection (never run before)
| # | Step | Expected | Result |
| --- | --- | --- | --- |
| A1 | Create a limited Windows account `label-agent`. Sign in as it. | Not an administrator | |
| A2 | In the admin, Printers and agents > Create agent. Run `printagent.exe enrol ...` as `label-agent`. | "Enrolled as agent N" | |
| A3 | Open `%ProgramData%\AVNPrintAgent\config.json`. | `key_protection` is `dpapi`; `private_key` is not 32 readable bytes | |
| A4 | Sign in as a **different** Windows account and run `printagent.exe selftest -dir <that folder>`. | "private key unlocks" **fails** (DPAPI works) | |
| A5 | As `label-agent`: `printagent.exe selftest`. | Every line `ok` (queue opens, clock within 2 min) | |
| A6 | Re-run `enrol` with the same code. | Refused ("not valid, or ... used") | |

## B. Printing (never run before)
| # | Step | Expected | Result |
| --- | --- | --- | --- |
| B1 | `run -once -dry-run-dir C:\temp\labels` after queueing a job in the web app. | A `.zpl` file appears; the order shows "printed" | |
| B2 | Queue the seven starter templates, one job each; `printagent.exe run`. | All seven labels print | |
| B3 | Measure each label against its template size (50x30 etc.). | Within 1 mm; text not clipped | |
| B4 | Scan every barcode with the shop's scanner; compare with the label text. | All scan the right value, first time | |
| B5 | Print a job of 100 copies. | 100 labels, no skips or blanks | |
| B6 | Print on the 300 dpi setting if the printer supports it (set the printer to 300). | Same layout, sharper | |
| B7 | Run the printer out of media mid-job. | Order reported **failed** with the printer error; no automatic retry | |

## C. Failure behaviour
| # | Step | Expected | Result |
| --- | --- | --- | --- |
| C1 | Disconnect the network after queueing. Reconnect after 1 minute. | Agent recovers by itself; no duplicate label | |
| C2 | Kill `printagent.exe` in Task Manager while a 100-label job is printing, then restart it. | The order is reported failed ("not retried"); **nothing prints twice** | |
| C3 | Set the PC clock 10 minutes wrong. `selftest`. | "PC clock differs ..." and the agent is refused until fixed | |
| C4 | Revoke the agent in the admin. | Within a poll it is refused; waiting orders cancelled; `selftest` says revoked | |
| C5 | Reboot; confirm the scheduled task starts the agent under `label-agent`. | Agent runs without anyone signed in | |
| C6 | Unplug the printer. Queue a job. | Failed with a printer error; next job works once plugged back in | |

## E. Rotation (thermal output skips rotated elements today)
| # | Step | Expected | Result |
| --- | --- | --- | --- |
| E1 | Make a test template with one text, one Code 128 and one QR element at each rotation (0, 90, 180, 270). Preview it, then send it to the thermal printer. | The preview shows all of them; the print order shows a warning for each rotated element and prints only the 0° ones | |
| E2 | Take the agent's dry-run `.zpl` of the E1 template (B1 method). By hand, change the 0° text to `^A0R`, `^A0I`, `^A0B` and the Code 128 to `^BCR`, `^BCI`, `^BCB` (orientation letters only: commands already on the allow list). Run `printagent.exe check-zpl` on it. The agent prints only orders from the server, so send this test file to the printer with the printer maker's own utility (for example Zebra Setup Utilities, "Send file"), as a person, on the printer model noted below. Compare position and reading direction with the PDF preview. | `check-zpl` says safe. Record, per rotation, whether text and barcodes land where the preview shows them and still scan. QR rotation needs `^FW`, which is not allowed: record that QR stays unrotated | |
| E3 | Send the result of E2 back. | Rotation on thermal output is enabled only after this passes on the shop's printer model | |

## D. Security spot checks
| # | Step | Expected | Result |
| --- | --- | --- | --- |
| D1 | Try `printagent.exe check-zpl` on a file containing `~JR`. | "NOT SAFE" | |
| D2 | Netstat on the PC while the agent runs: `netstat -ano \| findstr printagent`. | Outbound HTTPS only; **no listening port** | |
| D3 | Check the agent console output (it logs to stderr; redirect it to a file in the scheduled task if you want to keep it) after a job. | Order ids and statuses only; no label content | |
| D4 | Antivirus / SmartScreen on the exe. | Note the warnings; sign the exe if any | |

Sign-off: model of printer __________  dpi ______  Windows version ______  date ______  by ______

Anything that fails: keep the output of `selftest`, the agent console log and the order's status screen, and
send them back. Do not "work around" a failed safety check (D1, C2, A4).
