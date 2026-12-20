# Design note: images (logos) on labels

Status: **design only. Nothing here is built.** Today a layout may contain only `text`, `barcode`, `qr`,
`line` and `rect` (`labels/schema.py` `ELEMENT_TYPES`).

## What is needed

A shop logo, an ISI/BIS mark or a "made in India" mark on MRP and warranty labels, the same on the PDF
preview, the PDF print and the thermal (ZPL) print.

## Proposal

1. **A small image library, not free URLs.** New table `labels_labelimage` (new table only): `code`, `name`,
   `file` (stored through the repo's existing storage, Cloudinary on production), `sha256`, `width_px`,
   `height_px`, `uploaded_by`, `created_at`, `is_active`. A layout refers to an image by `code`, never by URL,
   so the renderer never fetches anything from the internet (no SSRF, no surprise change of a printed label).
2. **Upload rules**: PNG only, at most 200 KB and 1200 × 1200 px, re-encoded on the server with Pillow (drops
   metadata and anything hidden in the file), scanned like other uploads (`printing/scanner.py`, ClamAV where
   `CLAMAV_ENABLED`). Upload needs `manage_labels`.
3. **New element type `image`**: `x`, `y`, `w`, `h` in mm, `image` (code), `fit` (`contain` only at first),
   `threshold` (0–255, for thermal). `validate_layout` checks the code exists and is active.
4. **Versions stay exact**: a published template version stores the image's `sha256`. Printing checks it and
   refuses if the image changed, so a reprint looks exactly like the first print. Replacing a logo means
   publishing a new template version.
5. **PDF** (`labels/renderer.py`): ReportLab `drawImage` from the stored bytes (cached by sha256).
6. **ZPL** (`labels/zpl.py`): convert to 1-bit at the printer's dpi with the element's threshold and send as
   `^GFA` inline graphic data in the same script. No `~DG`/`~DY`: every `~` command stays refused (they store
   files on the printer). Cap the graphic at, for example, 64 KB per label.
7. **Allow list change (security review needed)**: `^GF` is **not** on the ZPL allow list today, neither on the
   server (`labels/zpl.py` `ALLOWED_COMMANDS`) nor in the agent's copy (`print-agent/cmd/printagent`). Adding it
   changes both, with the agent's test vectors (`print-agent/testdata/vectors.json`), and `^GF` data must be
   checked to be hex only and within the size cap, so it cannot carry another command. Update
   `print_agent_threat_model.md` with it.

## Tests it would need

Upload refuses non-PNG, oversized and infected files; the re-encoded file has no metadata; layout validation
refuses an unknown or inactive image; PDF and ZPL contain the image; a changed image is refused for an old
version; the `^GFA` size cap; the server and the agent accept a well-formed `^GFA` and refuse one with non-hex data, an oversized one and
`~DG`.

## Questions for the owner

1. Which images are needed at launch (logo only, or certification marks too)?
2. Are certification marks allowed to be printed by the shop (licence)? This is a legal question, not code.
