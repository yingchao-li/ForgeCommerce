# Architecture documentation
* [c4.md](c4.md) – context, container, component (+ `workspace.dsl` for Structurizr)
* [module-dependencies.md](module-dependencies.md) · [erd.md](erd.md) · [integration-flow.md](integration-flow.md) · [deployment.md](deployment.md)
* API: `packages/api-contracts/openapi.json` (served live at `/docs` and `/openapi.json`)
* Decisions: [../adr](../adr)

Regenerate the ERD: `cd apps/api && JWT_SECRET=x .venv/bin/python -c "from forge_api.db_models import *; from forge_api.core.db import Base; ..."` (see git history of `erd.mmd`), and the OpenAPI file with `JWT_SECRET=x python -m forge_api.export_openapi ../../packages/api-contracts/openapi.json` (a contract test fails when it drifts).
