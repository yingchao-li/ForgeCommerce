import { beforeEach, describe, expect, it } from "vitest"

import { MAX_COMPARE, useCompare } from "@/lib/compare-store"

describe("compare store", () => {
  beforeEach(() => useCompare.getState().clear())
  it("adds, removes and caps the selection", () => {
    const s = useCompare.getState()
    for (let i = 0; i < MAX_COMPARE; i++) expect(s.toggle(`p${i}`)).toBe("added")
    expect(s.toggle("extra")).toBe("full")
    expect(useCompare.getState().ids).toHaveLength(MAX_COMPARE)
    expect(s.toggle("p0")).toBe("removed")
    expect(useCompare.getState().ids).not.toContain("p0")
  })
})
