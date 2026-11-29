import { describe, expect, it } from "vitest"

import { label, money } from "@/lib/format"

describe("format", () => {
  it("formats decimal strings from the API without recomputing them", () => {
    expect(money("1234.50", "EUR")).toContain("1,234.50")
    expect(money(null)).toBe("—")
  })
  it("humanises enum values", () => {
    expect(label("under_review")).toBe("Under review")
  })
})
