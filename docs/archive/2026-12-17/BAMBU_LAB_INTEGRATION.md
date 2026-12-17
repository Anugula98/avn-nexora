> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Bambu Lab Printer Integration Policy

AVN Nexora uses `ManualPrinterConnector` as the default `PrinterConnector` implementation so all scheduling, job execution, spool deduction, and QC workflows operate with zero direct printer network dependency.

## Supported Integration Options & Terms

1. **Bambu Connect / Bambu Farm Manager (Official Software):**
   - Official desktop/on-premise management tools provided by Bambu Lab for local fleet dispatch and status monitoring.
   - Use only in accordance with Bambu Lab's published software license and terms of use for the facility's registered printers.
2. **LAN Developer Mode (Local Network MQTT/FTPS):**
   - Available only when explicitly enabled per printer on an isolated local VLAN, subject to Bambu Lab's firmware and Developer Mode terms.
   - No proprietary cloud APIs or undocumented endpoints may be called without written authorization.

## Feature Flag Control

- Any automated Bambu Lab connector must remain gated behind the `bambu_lab_connector` feature flag (`common.flags.is_enabled("bambu_lab_connector")`), which is **disabled by default**.
