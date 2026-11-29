import { describe, expect, it } from "vitest"

import { label, money } from "@/lib/format"
import { ERP_TONE, OUTBOX_TONE } from "@/lib/status"

describe("admin formatting + status mapping", () => {
  it("formats decimal strings without recomputing", () => {
    expect(money("42000.10", "EUR")).toContain("42,000.10")
    expect(money(undefined)).toBe("—")
  })
  it("humanises enums", () => expect(label("dead_letter")).toBe("Dead letter"))
  it("maps failure states to the danger tone", () => {
    expect(ERP_TONE.failed).toBe("danger")
    expect(OUTBOX_TONE.dead).toBe("danger")
    expect(ERP_TONE.synced).toBe("success")
  })
})
