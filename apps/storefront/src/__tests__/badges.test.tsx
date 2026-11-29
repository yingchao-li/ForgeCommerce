import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { Availability, PriceSource } from "@/features/catalog/availability"

describe("availability + price source badges", () => {
  it("shows lead time for out-of-stock items", () => {
    render(<Availability a={{ status: "out_of_stock", available: 0, lead_time_days: 14 }} />)
    expect(screen.getByText(/Out of stock · 14 d lead time/)).toBeInTheDocument()
  })
  it("warns on low stock", () => {
    render(<Availability a={{ status: "low_stock", available: 3, lead_time_days: 5 }} />)
    expect(screen.getByText(/Low stock · 3 left/)).toBeInTheDocument()
  })
  it("names the contract when a contract price applies", () => {
    render(<PriceSource p={{ price_source: "contract", contract_name: "Framework 2026" }} />)
    expect(screen.getByText(/Contract price · Framework 2026/)).toBeInTheDocument()
  })
  it("falls back to list price", () => {
    render(<PriceSource p={{ price_source: "list", contract_name: null }} />)
    expect(screen.getByText("List price")).toBeInTheDocument()
  })
})
