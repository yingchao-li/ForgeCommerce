# Third-party notices

ForgeCommerce is an independent demonstration project. It is **not affiliated with, endorsed by or derived from any real company's products or branding**; all data is synthetic.

## Templates and references

| Component | Used for | Licence | How it is used |
|---|---|---|---|
| **Chronicle** – `shadcnstore/shadcn-dashboard-landing-template` (ShadcnStore) | Foundation of `apps/admin` (app shell, data-table kit, shadcn/ui on Base UI) | **MIT**, © 2025-2026 ShadcnStore. The unmodified licence text is kept in `apps/admin/LICENSE`. | Copied and heavily modified: unrelated demo apps/pages, dark theme, template branding and the template's own CI workflows were removed; ForgeCommerce pages, shell, nav and API client were added. |
| **Epic E-commerce Starter** – `Epic-Design-Labs/nextjs-ecommerce-starter` | UI primitives and layout patterns for `apps/storefront` | Declared MIT by the upstream project, **but the copy inspected did not ship a `LICENSE` file**. | Only generic UI primitives/patterns were reused; all pages, data access and logic are original. **Action before public redistribution:** confirm the licence with the upstream authors or replace the reused primitives with freshly generated shadcn/ui components. |
| **Spree storefront** (`spree/storefront`) | Study reference for B2B/e-commerce UX flows only | Not applicable | **No code, assets or backend were used.** There is no Spree backend. |

Chronicle and Epic are both built on shadcn/ui (MIT) primitives. They use different primitive layers (base-ui vs. Radix slot patterns), so they were kept as **two separate apps** rather than merged (ADR-0008).

## Fonts
* **Inter Variable** and **JetBrains Mono Variable** via `@fontsource-variable/*` – SIL Open Font License 1.1, self-hosted (no requests to Google Fonts).

## Main runtime dependencies (direct)
Frontend (MIT unless noted): Next.js, React, TanStack Query/Table, React Hook Form, Zod, nuqs, Recharts, Zustand, Sonner, lucide-react (ISC), class-variance-authority, tailwind-merge, tw-animate-css, @base-ui/react.
Backend: FastAPI (MIT), Starlette (BSD), Uvicorn (BSD), SQLAlchemy (MIT), Alembic (MIT), Pydantic (MIT), psycopg (LGPL-3.0 – used as an unmodified library), HTTPX (BSD), PyJWT (MIT), bcrypt (Apache-2.0), email-validator (CC0).
Test tooling: pytest, pytest-cov, Playwright (Apache-2.0), Vitest, Testing Library (MIT), ruff, mypy.

This list is maintained by hand from `package.json` / `pyproject.toml`; regenerate it with a licence scanner before any redistribution. No Siemens names, logos or assets are used anywhere in this repository.
