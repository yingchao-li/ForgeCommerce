# Design system (light theme only)

Tokens live in `packages/design-tokens/tokens.json` and are mirrored in each app's `globals.css`; `node packages/design-tokens/check-tokens.mjs` fails when they drift or a `.dark` block appears.

| Token | Value | Use |
|---|---|---|
| background | `#F8FAFC` | page |
| surface | `#FFFFFF` | cards, popovers |
| primary | `#2563EB` | actions, links, focus ring |
| text | `#0F172A` | body |
| text secondary | `#64748B` | hints, table meta |
| border | `#E2E8F0` | dividers |
| success / warning / error | `#16A34A` / `#D97706` / `#DC2626` | status badges, alerts |

Typography: Inter Variable (self-hosted); tabular numerals for money and quantities.

## UX rules applied to every page
* Loading → skeletons; empty → explanatory empty state with a next action; failure → error state with *Retry* and the API's `request_id`.
* Every mutation reports through a toast (`sonner`); forms use React Hook Form + Zod with field-level, `aria-describedby`-linked messages.
* Keyboard: all controls are native or ARIA-labelled buttons/links; dialogs trap focus; the admin sidebar has shortcuts.
* Status is never colour-only: badges carry a text label.
* Server owns business values: prices, totals, availability and statuses are rendered, never computed, in the browser.
* A visible *Demo platform* indicator is shown on the landing page, the admin sign-in and in the portal header.
