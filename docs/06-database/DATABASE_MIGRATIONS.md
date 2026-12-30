# Database migrations

Migrations are Django migration files in `backend/<module>/migrations/`. They are the only way the schema changes.

## Rules

- A model change and its migration go in the same commit. CI fails when a migration is missing (`makemigrations --check`).
- A migration that adds a constraint first checks the existing rows (`common/migration_utils.py`) and stops with a clear message when a row breaks the rule.
- `python manage.py schema_precheck` lists rows that break a constraint or a foreign key. CI runs it after migrating an empty database.
- Old and new code must both work with the schema during a release, because Render starts the new version before it stops the old one.
- Never change a migration that has run anywhere else. Add a new one.

## Running them

| Place | When migrations run |
| --- | --- |
| Local | `python manage.py migrate` |
| Docker compose | At every start of the backend container ([PROD-086](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-086)) |
| Render | Once, before each deploy (`preDeployCommand`) |

## Undoing them

Every module's migrations were undone and applied again locally on 2026-12-11 ([evidence](../f4_evidence/rollback_rehearsal.md)), and a deploy with a new migration was rolled back on 2026-12-14 ([evidence](../a4_evidence/rollback_rehearsal.json)). On production, restore a backup instead of undoing a migration that changed data. Steps: [deployment guide](../11-devops/DEPLOYMENT_GUIDE.md).

## Migrations in the code

<!-- generated:start -->

**199 migrations** in 30 modules.

| Module | Migrations | Latest |
| --- | ---: | --- |
| accounting | 1 | `0001_initial` |
| accounts | 6 | `0006_user_mfa_last_used_step` |
| audit | 1 | `0001_initial` |
| b2b | 6 | `0006_f1_db_constraints` |
| banners | 2 | `0002_light_pictures` |
| cart | 4 | `0004_one_line_per_text` |
| catalog | 27 | `0027_maker_and_complaints` |
| checkout | 18 | `0018_maker_and_complaints` |
| cms | 2 | `0002_aboutsettings` |
| common | 9 | `0009_scheduled_jobs` |
| editorial | 14 | `0014_link_places_and_check` |
| events | 1 | `0001_initial` |
| inventory | 6 | `0006_f1_db_constraints` |
| invoices | 8 | `0008_seller_required` |
| labelprint | 1 | `0001_initial` |
| labels | 2 | `0002_print_event_output` |
| manufacturing | 9 | `0009_printjob_cancelled_status` |
| media_master | 7 | `0007_mediaasset_is_illustration` |
| notifications | 7 | `0007_failed_delivery_emails` |
| orders | 14 | `0014_personal_text` |
| payments | 8 | `0008_p15_backfill_captured_at` |
| pricing | 4 | `0004_f1_db_constraints` |
| printing | 9 | `0009_printinfilloption_note_printlayerheight_note_and_more` |
| promotions | 4 | `0004_f1_db_constraints` |
| quotations | 4 | `0004_f1_db_constraints` |
| returns | 9 | `0009_remove_warrantyclaim_support_ticket_id` |
| reviews | 1 | `0001_initial` |
| shipping | 7 | `0007_delivery_settings` |
| support | 5 | `0005_add_help_answers` |
| tax | 3 | `0003_f1_db_constraints` |

### Migrations that change data or run SQL

"Reversible" means that the migration can be undone. Undoing it may still not bring back changed data.

| Module | Migration | Runs | Reversible |
| --- | --- | --- | --- |
| accounts | `0002_seed_rbac` | Python | Yes |
| accounts | `0003_seed_admin_rbac_group` | Python | Yes |
| accounts | `0004_single_default_address` | Python | Yes |
| b2b | `0004_f1_prepare_foreign_keys` | Python | Yes |
| b2b | `0005_f1_foreign_key_constraints` | Python | Yes |
| b2b | `0006_f1_db_constraints` | Python | Yes |
| cart | `0002_f1_db_constraints` | Python | Yes |
| catalog | `0002_search_gin_index` | Python | Yes |
| catalog | `0009_seed_attribute_groups` | Python | Yes |
| catalog | `0011_seed_compatibility_types` | Python | Yes |
| catalog | `0013_f1_db_constraints` | Python | Yes |
| catalog | `0017_fill_3d_models` | Python | Yes |
| catalog | `0023_variant_price` | Python | Yes |
| catalog | `0026_ask_for_the_text` | Python | Yes |
| checkout | `0003_f1_prepare_foreign_keys` | Python | Yes |
| checkout | `0004_f1_foreign_key_constraints` | Python | Yes |
| checkout | `0005_f1_db_constraints` | Python | Yes |
| checkout | `0007_choose_default_seller` | Python | Yes |
| checkout | `0010_alter_seller_address_alter_seller_bank_details_and_more` | Python | Yes |
| checkout | `0011_short_number_prefixes` | Python | Yes |
| checkout | `0014_seller_details_from_about` | Python | Yes |
| common | `0002_seed_flags` | Python | Yes |
| common | `0004_f1_scope_flags` | Python | Yes |
| common | `0005_courier_flags` | Python | Yes |
| common | `0006_label_management_flag` | Python | Yes |
| common | `0007_notification_and_stock_flags` | Python | Yes |
| common | `0008_ordering_paused_flag` | Python | Yes |
| editorial | `0005_add_policy_and_about_pages` | Python | Yes |
| editorial | `0008_menu_services_social` | Python | Yes |
| editorial | `0010_longer_services` | Python | Yes |
| editorial | `0012_materials_we_print` | Python | Yes |
| editorial | `0013_social_links` | Python | Yes |
| inventory | `0003_seed_default_warehouse_and_policies` | Python | Yes |
| inventory | `0005_f1_merge_legacy_stock` | Python | Yes |
| inventory | `0006_f1_db_constraints` | Python | Yes |
| invoices | `0002_f1_prepare_foreign_keys` | Python | Yes |
| invoices | `0003_f1_foreign_key_constraints` | Python | Yes |
| invoices | `0004_f1_db_constraints` | Python | Yes |
| invoices | `0005_f1_credit_note_total_cap_trigger` | Python | Yes |
| invoices | `0007_backfill_seller` | Python | Yes |
| manufacturing | `0002_seed_bambu_lab_h2d` | Python | Yes |
| manufacturing | `0006_f1_prepare_foreign_keys` | Python | Yes |
| manufacturing | `0007_f1_foreign_key_constraints` | Python | Yes |
| manufacturing | `0008_f1_db_constraints` | Python | Yes |
| media_master | `0002_seed_folders_and_transformations` | Python | Yes |
| media_master | `0003_f1_db_constraints` | Python | Yes |
| media_master | `0005_copy_pictures_to_links` | Python | Yes |
| media_master | `0006_remove_old_media_tables` | Python | Yes |
| notifications | `0002_invoice_email_without_gst` | Python | Yes |
| notifications | `0004_order_emails_link_to_the_order` | Python | Yes |
| notifications | `0005_designed_emails` | Python | Yes |
| notifications | `0006_reminder_emails` | Python | Yes |
| notifications | `0007_failed_delivery_emails` | Python | Yes |
| orders | `0003_f1_prepare_foreign_keys` | Python | Yes |
| orders | `0004_f1_foreign_key_constraints` | Python | Yes |
| orders | `0005_f1_db_constraints` | Python | Yes |
| orders | `0007_backfill_order_seller` | Python | Yes |
| orders | `0010_seed_website_channel` | Python | Yes |
| payments | `0002_f1_prepare_foreign_keys` | Python | Yes |
| payments | `0003_f1_foreign_key_constraints` | Python | Yes |
| payments | `0004_f1_db_constraints` | Python | Yes |
| payments | `0005_f1_refund_total_cap_trigger` | Python | Yes |
| payments | `0006_l29_refund_status` | Python | Yes |
| payments | `0008_p15_backfill_captured_at` | Python | Yes |
| pricing | `0003_seed_inr_and_retail_prices` | Python | Yes |
| pricing | `0004_f1_db_constraints` | Python | Yes |
| printing | `0005_f1_db_constraints` | Python | Yes |
| printing | `0006_lower_3d_file_limit` | Python | Yes |
| printing | `0007_3d_file_limit_10_mb` | Python | Yes |
| printing | `0008_keep_uploads_30_days` | Python | Yes |
| promotions | `0002_f1_prepare_foreign_keys` | Python | Yes |
| promotions | `0003_f1_foreign_key_constraints` | Python | Yes |
| promotions | `0004_f1_db_constraints` | Python | Yes |
| quotations | `0002_f1_prepare_foreign_keys` | Python | Yes |
| quotations | `0003_f1_foreign_key_constraints` | Python | Yes |
| quotations | `0004_f1_db_constraints` | Python | Yes |
| returns | `0003_f1_prepare_foreign_keys` | Python | Yes |
| returns | `0004_f1_foreign_key_constraints` | Python | Yes |
| returns | `0005_f1_db_constraints` | Python | Yes |
| returns | `0008_return_all_goods_the_policy_covers` | Python | Yes |
| returns | `0009_remove_warrantyclaim_support_ticket_id` | Python | Yes |
| shipping | `0002_f1_prepare_foreign_keys` | Python | Yes |
| shipping | `0003_f1_foreign_key_constraints` | Python | Yes |
| shipping | `0004_f1_db_constraints` | Python | Yes |
| support | `0003_f1_db_constraints` | Python | Yes |
| support | `0005_add_help_answers` | Python | Yes |
| tax | `0002_seed_indian_jurisdictions_and_categories` | Python | Yes |
| tax | `0003_f1_db_constraints` | Python | Yes |

<!-- generated:end -->
