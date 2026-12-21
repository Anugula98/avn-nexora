# CI/CD pipeline

`.github/workflows/ci.yml` runs on pushes and pull requests to `main`: 11 jobs. All must be green before a release.

```mermaid
flowchart LR
    P[Push or pull request] --> B[backend, PostgreSQL]
    P --> Q[backend-sqlite]
    P --> F[frontend]
    P --> E[e2e: 7 jobs]
    P --> D[docker-build]
    B --> G{All green}
    Q --> G
    F --> G
    E --> G
    D --> G
    G --> X[Production: by hand]
    P --> S[main: staging deploys by itself]
```

| Job | Checks |
| --- | --- |
| backend | Installed packages match `requirements.lock`; ruff, mypy; migrations match the models; an empty database migrates; API schema is current; `check --deploy` with production settings; ERD and documents are current; pytest with at least 80% coverage on PostgreSQL 16 and Redis 7; money tests in the second transaction mode; `pip-audit` |
| backend-sqlite | pytest on SQLite, a fast second opinion |
| frontend | Generated types are current; ESLint; TypeScript; Vitest with a coverage floor; production build; `npm audit` |
| e2e | Chromium in three parts, each journey three times; tablet and phone; Firefox; WebKit; Lighthouse |
| docker-build | Alert rules with `promtool`; images are built; Trivy fails on high findings that have a fix |

When a browser job fails, GitHub keeps traces, screenshots and videos for it.

**Deployment:** staging follows `main`. Production never deploys by itself.

Last recorded run: [50052152547](https://github.com/Anugula98/avn-nexora/actions/runs/50052152547) on 2026-12-17, commit `ef56d7a`, all 11 jobs passed. For the newest result look at the *Actions* page. Earlier runs are in the [test run history](../10-testing/TEST_RUN_HISTORY.md).

A push that changes the workflow file needs a token with the `workflow` scope: `gh auth refresh -h github.com -s workflow`.
