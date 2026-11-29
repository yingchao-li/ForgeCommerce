// Fails (exit 1) when an app's CSS variables drift from tokens.json. Run: node packages/design-tokens/check-tokens.mjs
import { readFileSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const here = dirname(fileURLToPath(import.meta.url))
const tokens = JSON.parse(readFileSync(join(here, "tokens.json"), "utf8"))
const files = { admin: "../../apps/admin/app/globals.css", storefront: "../../apps/storefront/src/app/globals.css" }
let bad = 0
for (const [app, rel] of Object.entries(files)) {
  const css = readFileSync(join(here, rel), "utf8")
  const root = css.slice(css.indexOf(":root"))
  for (const [name, variable] of Object.entries(tokens.css)) {
    const m = root.match(new RegExp(`${variable}:\\s*(#[0-9A-Fa-f]{6})`))
    const ok = m && m[1].toUpperCase() === tokens.color[name].toUpperCase()
    if (!ok) { bad++; console.error(`[${app}] ${variable} should be ${tokens.color[name]}, found ${m ? m[1] : "nothing"}`) }
  }
  if (/\.dark\s*\{/.test(css)) { bad++; console.error(`[${app}] contains a .dark theme block`) }
}
console.log(bad ? `${bad} token problem(s)` : "design tokens consistent across admin and storefront (light only)")
process.exit(bad ? 1 : 0)
