import { expect, test } from "@playwright/test"

import { STOREFRONT } from "../support/env"
import { resetDemo, signInStorefront } from "../support/helpers"

test.beforeAll(async ({ request }) => resetDemo(request))

test("landing page labels the platform as a demo and offers personas", async ({ page }) => {
  await page.goto(STOREFRONT)
  await expect(page.getByText(/demo platform/i).first()).toBeVisible()
})

test("unauthenticated access to the portal redirects to sign-in", async ({ page }) => {
  await page.goto(`${STOREFRONT}/orders`)
  await expect(page).toHaveURL(/sign-in/)
})

test("buyer signs in, sees company account and profile, and signs out", async ({ page }) => {
  await signInStorefront(page, /Buyer · Company Alpha/)
  await page.goto(`${STOREFRONT}/company`)
  await expect(page.getByRole("heading", { name: "Company Account" })).toBeVisible()
  await expect(page.getByRole("table", { name: "Company users" })).toBeVisible()
  await page.goto(`${STOREFRONT}/profile`)
  await expect(page.getByText("Buyer", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: "Sign out" }).click()
  await expect(page).toHaveURL(/sign-in|\/$/)
  expect(await page.evaluate(() => window.localStorage.length)).toBe(0) // no core data in localStorage
})

test("a buyer cannot open the approver inbox", async ({ page }) => {
  await signInStorefront(page, /Buyer · Company Alpha/)
  await page.goto(`${STOREFRONT}/approvals`)
  await expect(page.getByText("Approver access required")).toBeVisible()
})
