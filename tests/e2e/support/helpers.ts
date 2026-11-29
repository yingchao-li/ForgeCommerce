import { expect, type APIRequestContext, type Page } from "@playwright/test"

import { ADMIN, API, STOREFRONT } from "./env"

export const PERSONAS = { buyerAlpha: "alpha-buyer", approverAlpha: "alpha-approver", adminAlpha: "alpha-admin", buyerBeta: "beta-buyer", operator: "platform-operator" } as const

/** API login used for set-up and for resetting demo data; the UI paths are tested through the sign-in pages. */
export async function apiToken(request: APIRequestContext, persona: string): Promise<string> {
  const r = await request.post(`${API}/auth/demo-login`, { data: { persona } })
  expect(r.ok()).toBeTruthy()
  return (await r.json()).access_token as string
}

export async function resetDemo(request: APIRequestContext) {
  const token = await apiToken(request, PERSONAS.operator)
  const r = await request.post(`${API}/admin/demo/reset`, { headers: { Authorization: `Bearer ${token}` } })
  expect(r.ok()).toBeTruthy()
}

export async function signInStorefront(page: Page, personaLabel: RegExp) {
  await page.goto(`${STOREFRONT}/sign-in`)
  await page.getByRole("list", { name: "Demo personas" }).getByRole("button", { name: personaLabel }).click()
  await expect(page).toHaveURL(/\/overview/)
}

export async function signInAdmin(page: Page) {
  await page.goto(`${ADMIN}/sign-in`)
  await page.getByRole("button", { name: /Platform Operator/ }).click()
  await expect(page).toHaveURL(`${ADMIN}/`)
  await expect(page.getByRole("heading", { name: "Executive Overview" })).toBeVisible()
}

export const ADDRESS = { company: "E2E GmbH", street: "Teststraße 1", postal: "90402", city: "Nürnberg", country: "DE" }

export async function fillAddress(page: Page) {
  await page.getByLabel("Ship to: company").fill(ADDRESS.company)
  await page.getByLabel("Street and number").fill(ADDRESS.street)
  await page.getByLabel(/Postal code/i).fill(ADDRESS.postal)
  await page.getByLabel(/City/i).fill(ADDRESS.city)
  await page.getByLabel(/Country/i).fill(ADDRESS.country)
}
