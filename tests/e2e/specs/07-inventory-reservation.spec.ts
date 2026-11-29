import { expect, test } from "@playwright/test"

import { STOREFRONT } from "../support/env"
import { fillAddress, resetDemo, signInStorefront } from "../support/helpers"

test.beforeAll(async ({ request }) => resetDemo(request))

test("scenario A: only one of two buyers gets the last unit; the other sees a clear stock error", async ({ browser }) => {
  const alpha = await (await browser.newContext()).newPage()
  const beta = await (await browser.newContext()).newPage()
  for (const [page, who] of [[alpha, /Buyer · Company Alpha/], [beta, /Buyer · Company Beta/]] as const) {
    await signInStorefront(page, who)
    await page.goto(`${STOREFRONT}/catalog?q=FC-DEMO-LAST-UNIT`)
    await expect(page.getByText(/Low stock · 1 left/).first()).toBeVisible()
    await page.getByRole("button", { name: /Add/ }).first().click()
    await page.goto(`${STOREFRONT}/cart`)
    await fillAddress(page)
  }
  // both forms are ready: submit at (nearly) the same time
  await Promise.all([alpha, beta].map((p) => p.getByRole("button", { name: /Place order/ }).click()))
  const outcomes = await Promise.all([alpha, beta].map(async (p) => {
    const ok = p.getByText(/Order .* placed/).first()
    const err = p.getByText(/Not enough stock/).first()
    await expect(ok.or(err)).toBeVisible()
    return (await ok.isVisible()) ? "placed" : "rejected"
  }))
  expect(outcomes.sort()).toEqual(["placed", "rejected"])
})
