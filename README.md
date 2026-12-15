# AVN Nexora

**Print • Innovate • Explore**

AVN Nexora is a 3D printing e-commerce and custom manufacturing platform for India.

## Tech Stack

- **Backend:** Django 6.1, Django REST Framework, PostgreSQL, Redis, Celery
- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui-style components
- **Infrastructure:** Docker Compose, Nginx, GitHub Actions

## Quick Start (Under 10 Minutes)

### Prerequisites

- Docker & Docker Compose v2+
- (Optional for local dev without Docker): Python 3.12+, Node.js 20+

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

## Architecture Overview

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/SECURITY.md](docs/SECURITY.md), and [docs/IMPLEMENTATION_TRACKER.md](docs/IMPLEMENTATION_TRACKER.md).

## Documentation and launch status

All documentation lives in [`docs/`](docs/README.md); start with the index there. Launch status:
**NO-GO** — see [docs/LAUNCH_GATE.md](docs/LAUNCH_GATE.md). Third-party services and the credentials
they need: [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md). Deployment, backups and rollback:
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Going live on Render:
[docs/PRODUCTION_RENDER.md](docs/PRODUCTION_RENDER.md).
#
