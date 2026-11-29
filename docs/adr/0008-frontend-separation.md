# ADR-0008: Separate storefront and admin applications on separate template foundations
**Status:** Accepted

## Context
The brief reuses Chronicle (admin) and Epic E-commerce Starter (storefront). Chronicle uses shadcn **base-ui** primitives with its own kit; mixing them with the storefront's primitives risks conflicting APIs (`asChild` vs `render`).

## Decision
Two Next.js apps (`apps/admin`, `apps/storefront`) sharing only the design tokens (`packages/design-tokens`) and the API contract. No shared component package. Unrelated template demo apps/pages were removed. Light theme only.

## Alternatives considered
1. One app with route groups. 2. A shared UI package. 3. Vendor-neutral rewrite.

## Pros
Independent builds and deployments; no primitive conflicts; each app can follow its template's licence notice.

## Cons
Some duplication (formatters, badges, API client).

## Consequences
Token drift is guarded by `packages/design-tokens/check-tokens.mjs`.

## Validation evidence
Both apps pass `tsc`, `eslint`, `next build`; `check-tokens.mjs` reports consistent palettes and no `.dark` block.
