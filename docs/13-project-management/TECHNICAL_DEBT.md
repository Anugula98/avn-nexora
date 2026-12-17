# Technical debt

Parts of the code that work, but cost time or carry a risk. Faults are in [known issues](KNOWN_ISSUES.md).

| Debt | Why it matters | Way out | Size |
| --- | --- | --- | --- |
| Two permission systems (named permissions and Django's table permissions) | Roles do not work in Django admin | One source for both ([PROD-080](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-080)) | Medium |
| Two price sources (variant; price master) | Staff change the wrong one | Connect or remove ([PROD-093](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-093)) | Large |
| Two tax sources (variant's rate; tax master) | Same | Same | Medium |
| Two content systems (Wagtail; `cms` in Django admin) | Editors need two places | Move legal pages and banners to Wagtail | Medium |
| Frozen stock tables (`StockLevel`, `StockMovement`, `StockReservation`) | Confusion in admin and code | Export, then remove | Small |
| Hidden API of `media_master` | Code without use | Decide after launch | Small |
| Seven staff pages in the shop next to Django admin | Two places for staff | Keep only the operator console and quotes, or move all | Medium |
| No Python lock file | Builds differ | [PROD-090](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-090) | Small |
| Free-form API answers on older routes | No types in the shop | Add serializers when touched | Medium |
| Coverage does not count `tax`, `support`, `cms`, `media_master`; packaging lists miss apps | The 80% is not for all code | [PROD-098](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-098) | Small |
| Statuses that no code uses (*received*, *inspected* of returns) | Misleading | Use or remove | Small |
| Compose files behind the code | Nobody can trust them as a server | [PROD-012](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-012), [PROD-096](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-096) | Medium |
| API answers one request per thread | No live updates, uploads block threads | Asynchronous service for streams | Large |
| One worker for everything, with the scheduler inside | A heavy file check delays emails; no second instance possible | Own scheduler and own worker for checks | Small |
| Comments that still name the old 50 MB limit for 3D files | Wrong hints | Correct when the file is changed (`frontend/next.config.ts`) | Small |
| Three load test scripts | Which one is right? | Keep `scripts/load/locustfile.py` | Small |

Rule: when you touch a listed part, leave it a little better. Add new debt here with the reason.
