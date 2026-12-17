# Deployment architecture

Where each part runs. The steps are in the [deployment guide](../11-devops/DEPLOYMENT_GUIDE.md).

## Environments

| Environment | Where | State |
| --- | --- | --- |
| Development | Own computer, or `docker-compose.yml` | In use |
| CI | GitHub Actions | In use |
| Staging | Render and Neon, from `render.yaml` | Running, without worker, real mail, scanner or courier |
| Production | Render and Neon, from `render.production.yaml` | **Does not exist yet** ([PROD-060](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-060)) |

## Production as planned

```mermaid
flowchart TB
    U[Browser] -->|TLS at Render| W[avn-prod-web: Next.js, starter]
    U -->|api address: staff, 3D files| A[avn-prod-api: Django, standard]
    W --> A
    A --> N[(Neon PostgreSQL)]
    A --> R[(avn-prod-redis, starter)]
    K[avn-prod-worker: Celery and scheduler, standard, 1 instance] --> R
    K --> N
    K --> C[avn-prod-clamav, private, pro]
    A --> C
    A --> L[Cloudinary]
    K --> L
```

- Render ends TLS. Nginx is not used there.
- Migrations run once before each deploy, not at start.
- Production does not deploy by itself. Somebody presses the button.
- Staging deploys when `main` changes.
- The API's disk is lost at each deploy, so files go to Cloudinary. Invoice PDFs are built again when needed.

## Docker Compose

`docker-compose.yml` starts Nginx, the shop, the API, two workers, the scheduler, PostgreSQL, Redis and ClamAV on one computer. It suits development. Known gaps for use as a server: custom-print checks cannot read files ([PROD-012](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-012)), and migrations run at each start ([PROD-086](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-086)).

## Scaling

| Part | More load means | Limit |
| --- | --- | --- |
| Shop | More instances | None known |
| API | More instances or threads | Database connections |
| Worker | First split off the scheduler | Today exactly one instance |
| Database | Larger Neon plan | — |

No load test has run on a server ([PROD-013](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-013)).
