import { expect, test } from "@playwright/test"

import { STOREFRONT } from "../support/env"
import { resetDemo, signInStorefront } from "../support/helpers"

test.beforeAll(async ({ request }) => resetDemo(request))

test("buyer creates an RFQ from the cart and submits it; approver reviews and approves; author cannot self-approve", async ({ browser }) => {
  const buyer = await (await browser.newContext()).newPage()
  await signInStorefront(buyer, /Buyer · Company Alpha/)
  await buyer.goto(`${STOREFRONT}/catalog?q=KD-FC-0750`)
  await buyer.getByRole("button", { name: /Add/ }).first().click()
  await buyer.goto(`${STOREFRONT}/cart`)
  await buyer.getByRole("button", { name: "Create RFQ from cart" }).click()
  await expect(buyer).toHaveURL(/\/quotes\//)
  await expect(buyer.getByText("Draft").first()).toBeVisible()
  await expect(buyer.getByRole("button", { name: "Approve" })).toHaveCount(0)
  await buyer.getByRole("button", { name: "Submit for approval" }).click()
  await expect(buyer.getByText("Submitted").first()).toBeVisible()
  const quoteUrl = buyer.url()

  const approver = await (await browser.newContext()).newPage()
  await signInStorefront(approver, /Approver · Company Alpha/)
  await approver.goto(`${STOREFRONT}/approvals`)
  await expect(approver.getByRole("table", { name: "Quotations" })).toBeVisible()
  await approver.goto(quoteUrl)
  await approver.getByRole("button", { name: "Start review" }).click()
  await approver.getByLabel("Comment (optional)").fill("Approved for the e2e run")
  await approver.getByRole("button", { name: "Approve" }).click()
  await expect(approver.getByText("Approved").first()).toBeVisible()
  await expect(approver.getByText("Approved for the e2e run")).toBeVisible()
})

test("rejection requires a reason of at least 3 characters", async ({ browser }) => {
  const buyer = await (await browser.newContext()).newPage()
  await signInStorefront(buyer, /Buyer · Company Alpha/)
  await buyer.goto(`${STOREFRONT}/catalog?q=KD-FC-0750`)
  await buyer.getByRole("button", { name: /Add/ }).first().click()
  await buyer.goto(`${STOREFRONT}/cart`)
  await buyer.getByRole("button", { name: "Create RFQ from cart" }).click()
  await buyer.getByRole("button", { name: "Submit for approval" }).click()
  const url = buyer.url()
  const approver = await (await browser.newContext()).newPage()
  await signInStorefront(approver, /Approver · Company Alpha/)
  await approver.goto(url)
  await approver.getByRole("button", { name: "Start review" }).click()
  await approver.getByRole("button", { name: /Reject/ }).click()
  await approver.getByRole("button", { name: "Reject", exact: true }).click()
  await expect(approver.getByText(/at least 3 characters/)).toBeVisible()
  await approver.getByLabel("Reason").fill("Over budget")
  await approver.getByRole("button", { name: "Reject", exact: true }).click()
  await expect(approver.getByText("Rejected").first()).toBeVisible()
})
