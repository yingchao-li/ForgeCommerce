import { expect, test } from "@playwright/test"

import { STOREFRONT } from "../support/env"
import { fillAddress, resetDemo, signInStorefront } from "../support/helpers"

test.beforeAll(async ({ request }) => resetDemo(request))

test("checkout validates the address, places one order, and shows it in order history", async ({ page }) => {
  await signInStorefront(page, /Buyer · Company Alpha/)
  await page.goto(`${STOREFRONT}/catalog?q=KD-FC-0750`)
  await page.getByRole("button", { name: /Add/ }).first().click()
  await page.goto(`${STOREFRONT}/cart`)
  await page.getByLabel("Street and number").fill("")
  await page.getByRole("button", { name: /Place order/ }).click()
  await expect(page.getByText("Enter a street and number")).toBeVisible()
  await fillAddress(page)
  await page.getByLabel(/PO reference/).fill("PO-E2E-1")
  await page.getByRole("button", { name: /Place order/ }).click()
  await expect(page.getByText(/Order .* placed/).first()).toBeVisible()
  await page.goto(`${STOREFRONT}/orders`)
  await expect(page.getByRole("table", { name: "Orders" }).getByText("PO-E2E-1")).toBeVisible()
})
