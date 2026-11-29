import { expect, test } from "@playwright/test"

import { STOREFRONT } from "../support/env"
import { resetDemo, signInStorefront } from "../support/helpers"

test.beforeAll(async ({ request }) => resetDemo(request))

async function priceOf(page: import("@playwright/test").Page): Promise<string> {
  await page.goto(`${STOREFRONT}/catalog?q=KD-FC-0750`)
  const label = await page.getByLabel(/^Your price/).first().getAttribute("aria-label")
  return label ?? ""
}

test("two tenants see different server-computed prices for the same SKU", async ({ browser }) => {
  const alpha = await (await browser.newContext()).newPage()
  const beta = await (await browser.newContext()).newPage()
  await signInStorefront(alpha, /Buyer · Company Alpha/)
  await signInStorefront(beta, /Buyer · Company Beta/)
  const a = await priceOf(alpha)
  const b = await priceOf(beta)
  expect(a).toMatch(/Your price/)
  expect(a).not.toEqual(b)
  await expect(alpha.getByText(/Contract price/).first()).toBeVisible()
})
