# Documentation standards

How documents in this repository are written, so that people can find and trust them.

## Where things go

| Subject | Folder |
| --- | --- |
| Why the business does something, rules, words | `01-business` |
| What the product must do | `02-product` |
| How it is built | `03-architecture`, `04-modules`, `06-database`, `07-api` |
| What happens step by step | `05-processes` |
| Screens | `08-ui-ux` |
| Security, tests | `09-security`, `10-testing` |
| Running it | `11-devops`, `12-operations` |
| Plans, open points, law | `13-project-management`, `14-compliance` |
| What stops the launch | Only [PRODUCTION_LAUNCH_BLOCKERS.md](PRODUCTION_LAUNCH_BLOCKERS.md) |
| Old documents | `archive`, with a line in the archive list |

**One fact, one place.** Other documents link to it.

## Status words

| Word | Meaning |
| --- | --- |
| Implemented | Code exists, is connected and has tests |
| Partially implemented | Some of it works; the text says what is missing |
| Not implemented | Needed or expected, but there is no code |
| Planned | Decided, not built |
| Proposed | An idea, not decided |

Never describe something planned as if it existed. Add *tested with a stand-in*, *tested on staging* or *live* when it matters.

## Writing

- The first sentences say what the document is for.
- Short sentences and common words. Explain special words in the [glossary](01-business/GLOSSARY.md).
- Dates as `2026-12-17`. Names of files, settings and commands in `code style`.
- Say how you know: code, test, measurement, or what somebody told you. Write "not verified" when you do not know.
- Tables for lists of equal things, diagrams (Mermaid) for flows.

## Numbers

| Number | For | Defined in |
| --- | --- | --- |
| `BR-001` | Business requirement | [BRD](01-business/BRD.md) |
| `BR-R01` | Business rule | [Business rules](01-business/BUSINESS_RULES.md) |
| `FR-001`, `NFR-001` | Functional, non-functional requirement | [Functional](02-product/FUNCTIONAL_REQUIREMENTS.md), [non-functional](02-product/NON_FUNCTIONAL_REQUIREMENTS.md) |
| `US-001`, `UC-001` | User story, use case | [User stories](02-product/USER_STORIES.md), [use cases](02-product/USE_CASES.md) |
| `PROC-001` | Process | [Processes](05-processes/END_TO_END_PROCESSES.md) |
| `MOD-001` | Module | [Module catalogue](04-modules/MODULE_CATALOG.md) |
| `DB-001`, `API-001` | Table, operation | Given by the generators, kept in `docs/_source/ids.json` |
| `SEC-001` | Security requirement | [Security requirements](09-security/SECURITY_REQUIREMENTS.md) |
| `TC-001` | Test case | [Test cases](10-testing/TEST_CASES.md) |
| `PROD-001` | Launch finding | [Launch blockers](PRODUCTION_LAUNCH_BLOCKERS.md) |

A number is never used again for something else.

## Never in a document

The repository is public: no passwords, keys, tokens, private names, addresses, phone numbers or email addresses. Use roles instead of names.

## Generated pages

Do not edit them by hand. They start with a note, or have a part between `generated:start` and `generated:end`. Change the code or the texts in `docs/_source/`, then run the generators ([commands](11-devops/BUILD_AND_RELEASE.md#generated-files)).

## With every change of the code

1. Change the document in the same commit.
2. Run the generators if models, routes or modules changed.
3. Run `python scripts/validate_docs.py` in `backend`.
4. New document: add it to the [index](DOCUMENTATION_INDEX.md). Old one: move it to the archive, add it to the archive list, and correct the links.
