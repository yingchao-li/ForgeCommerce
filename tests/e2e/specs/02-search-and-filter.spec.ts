import { expect, test } from "@playwright/test"

import { STOREFRONT } from "../support/env"
import { resetDemo, signInStorefront } from "../support/helpers"

test.beforeAll(async ({ request }) => resetDemo(request))

test("search narrows results, the URL keeps the state, clearing restores the list", async ({ page }) => {
  await signInStorefront(page, /Buyer · Company Alpha/)
  await page.goto(`${STOREFRONT}/catalog`)
  const results = page.getByRole("region", { name: "Results" })
  await expect(results.getByRole("link", { name: /details/ }).first()).toBeVisible()
  await page.getByLabel("Search the catalog").fill("KD-FC-0750")
  await expect(page).toHaveURL(/q=KD-FC-0750/)
  await expect(results.getByRole("link", { name: /details/ })).toHaveCount(1)
  await page.getByRole("button", { name: "Clear filters" }).click()
  await expect(page).not.toHaveURL(/q=/)
})

test("an impossible query shows the empty state, and a price filter validates input", async ({ page }) => {
  await signInStorefront(page, /Buyer · Company Alpha/)
  await page.goto(`${STOREFRONT}/catalog?q=zzzz-no-such-product`)
  await expect(page.getByText(/no products/i).first()).toBeVisible()
  await page.goto(`${STOREFRONT}/catalog`)
  await page.getByLabel("Minimum list price").fill("abc")
  await expect(page.getByLabel("Minimum list price")).toHaveAttribute("aria-invalid", "true")
})

test("compare two products side by side", async ({ page }) => {
  await signInStorefront(page, /Buyer · Company Alpha/)
  await page.goto(`${STOREFRONT}/catalog`)
  const boxes = page.getByRole("checkbox", { name: /^Compare / })
  await boxes.nth(0).check()
  await boxes.nth(1).check()
  await page.getByRole("link", { name: /^Compare/ }).first().click()
  await expect(page).toHaveURL(/\/compare/)
})
