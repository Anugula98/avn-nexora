# Starter data to import

Import these in Django admin instead of running seed commands: open the screen, choose
**Import CSV**, pick the file. Importing a file again updates the same rows; it never adds
copies. Rows are matched by `code` (or by `name` / `label` where a screen has no code).

| Order | File | Admin screen |
| --- | --- | --- |
| 1 | `printing_01_materials.csv` | Printing → Print materials |
| 2 | `printing_02_colours.csv` | Printing → Print colours |
| 3 | `printing_03_layer_heights.csv` | Printing → Print layer heights |
| 4 | `printing_04_infill.csv` | Printing → Print infill options |
| 5 | `printing_05_finishes.csv` | Printing → Print finish options |
| 6 | `printing_06_delivery_options.csv` | Printing → Print delivery options |
| 7 | `printing_07_printers.csv` | Printing → Printer profiles |
| 8 | `printing_08_personalised_types.csv` | Printing → Personalised product types |
| any | `label_templates.csv` | Labels → Label templates |
| any | `godowns.csv` | Inventory → Warehouses (an example: fill in the [brackets] first) |

Materials come first: colours, layer heights, infill and finishes name the materials they fit
in their `materials` column, as codes separated by `|` (for example `pla|petg`).

`label_templates.csv` holds seven of the eight starter templates (not `legal-100x150`, which `prepare_launch` adds) and five more (two A4 sheets, a shelf
price tag, a QR label and a batch label). Each row is checked like a template saved in the
Label Studio and published when `publish` is `yes`; a changed layout becomes a new version.

In any import file, a link to another record may hold that record's code, SKU, slug or name
instead of its number, for example `warehouse` = `AVN-WH-001`.
