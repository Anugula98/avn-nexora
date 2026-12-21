# AVN Nexora

**Print • Innovate • Explore**

AVN Nexora is a 3D printing e-commerce and custom manufacturing platform for India.

## Tech Stack

- **Backend:** Django 6.1, Django REST Framework, PostgreSQL, Redis, Celery
- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui-style components
- **Infrastructure:** Docker Compose, Nginx, GitHub Actions

**Status:** not live yet, launch decision **NO-GO** ([why](docs/PRODUCTION_LAUNCH_BLOCKERS.md)).

## Quick Start (Under 10 Minutes)

### Prerequisites

- Docker & Docker Compose v2+
- (Optional for local dev without Docker): Python 3.12+, Node.js 22

### 1. Clone and Configure Environment

```bash
cp .env.example .env
```

### 2. Start the Full Stack

```bash
docker compose up --build
```

Or using shortcuts:
- Linux/macOS: `make up`
- Windows PowerShell: `.\scripts\up.ps1`

### 3. Access Services

- **Storefront (via Nginx):** http://localhost
- **Backend API:** http://localhost/api/v1/
- **Health Check:** http://localhost/healthz
- **Readiness Check:** http://localhost/readyz

### 4. Local Virtual Environment (`venv`) & Running Tests

To set up a local Python virtual environment (`venv`) for running backend tests and linters outside Docker:

```powershell
# Windows PowerShell
.\scripts\setup-venv.ps1
.\venv\Scripts\Activate.ps1
```

```bash
# Linux / macOS
make venv
source venv/bin/activate
```

- All tests & checks: `make test` (or `.\scripts\test.ps1`)
- Linters & type checks: `make lint` (or `.\scripts\lint.ps1`)

Checking uploaded 3D files does not work in the Docker setup yet ([PROD-012](docs/PRODUCTION_LAUNCH_BLOCKERS.md#prod-012)). More ways to run the project: [development setup](docs/11-devops/DEVELOPMENT_SETUP.md).

## Documentation

Everything is in [`docs/`](docs/README.md).

| Subject | Document |
| --- | --- |
| How the system is built | [System architecture](docs/03-architecture/SYSTEM_ARCHITECTURE.md) |
| Modules, tables, API routes | [Modules](docs/04-modules/MODULE_CATALOG.md), [database](docs/06-database/DATABASE_SCHEMA.md), [API](docs/07-api/API_CATALOG.md) |
| Tests | [Testing strategy](docs/10-testing/TESTING_STRATEGY.md) |
| Outside services and their settings | [Integrations](docs/03-architecture/INTEGRATION_ARCHITECTURE.md), [settings](docs/11-devops/ENVIRONMENT_CONFIGURATION.md) |
| Deployment, backups, rollback | [Deployment guide](docs/11-devops/DEPLOYMENT_GUIDE.md), [backup and recovery](docs/11-devops/BACKUP_AND_RECOVERY.md) |
| Going live | [Production on Render](docs/11-devops/PRODUCTION_RENDER.md), or [on one VPS](docs/11-devops/PRODUCTION_VPS.md) (cheaper) |
| Working in the shop every day | [Administration guide](docs/12-operations/ADMINISTRATION_GUIDE.md) |
| What stops the launch | [Production launch blockers](docs/PRODUCTION_LAUNCH_BLOCKERS.md) |
