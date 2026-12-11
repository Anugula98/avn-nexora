# Schema rollback rehearsal (local), 2026-12-11

Database: `avn_nexora_restore_drill`, a pg_restore of `avn_nexora_e2e` taken after the
Chromium journeys and security specs ran (13 users, 8 orders, 7 payments, 8 invoices, 1 credit
note, 1 return, 1 print job, 1 B2B organisation). PostgreSQL 17.4, settings `config.settings.ci`.

| Step | Result |
| --- | --- |
| Every `RunPython` migration has a reverse function (static check over all `*/migrations`) | yes; no `RunSQL` migrations |
| Roll back the latest migration of each of the 24 local apps (`migrate <app> <previous>`, or `zero` for single-migration apps) | 24 / 24 succeeded |
| Re-apply everything (`migrate`) | succeeded |
| `migrate --check` afterwards | nothing unapplied |

Not covered (externally blocked, see `docs/LAUNCH_GATE.md`): rolling back a *deployment* on
staging (previous container images, previous frontend build, traffic switch), which needs a
staging environment this session does not have.
