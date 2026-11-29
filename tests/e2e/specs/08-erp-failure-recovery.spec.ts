import { expect, test } from "@playwright/test"

import { ADMIN, STOREFRONT } from "../support/env"
import { fillAddress, resetDemo, signInAdmin, signInStorefront } from "../support/helpers"

test.beforeAll(async ({ request }) => resetDemo(request))

test("scenario B: ERP outage is visible to the operator, the order is kept, and it syncs after recovery", async ({ browser }) => {
  const op = await (await browser.newContext()).newPage()
  await signInAdmin(op)
  await op.goto(`${ADMIN}/erp`)
  await op.getByLabel("Fault mode").selectOption("http_500")
  await op.getByRole("button", { name: "Apply fault" }).click()
  await expect(op.getByText(/Fault injected/).first()).toBeVisible()

  const buyer = await (await browser.newContext()).newPage()
  await signInStorefront(buyer, /Buyer · Company Alpha/)
  await buyer.goto(`${STOREFRONT}/catalog?q=KD-FC-0750`)
  await buyer.getByRole("button", { name: /Add/ }).first().click()
  await buyer.goto(`${STOREFRONT}/cart`)
  await fillAddress(buyer)
  await buyer.getByLabel(/PO reference/).fill("PO-E2E-ERP")
  await buyer.getByRole("button", { name: /Place order/ }).click()
  await expect(buyer.getByText(/Order .* placed/).first()).toBeVisible() // the customer is never blocked by the ERP

  await op.reload()
  await expect(op.getByText(/Retrying|Pending/).first()).toBeVisible({ timeout: 30_000 })

  await op.getByRole("button", { name: "Restore healthy ERP" }).click()
  await expect(op.getByText("ERP simulator is healthy again")).toBeVisible()
  await expect(async () => {
    await buyer.goto(`${STOREFRONT}/orders`)
    await expect(buyer.getByRole("table", { name: "Orders" }).getByRole("row", { name: /PO-E2E-ERP/ }).getByText("Synced")).toBeVisible({ timeout: 2_000 })
  }).toPass({ timeout: 90_000, intervals: [3_000] })
})
