import { StatusBadge } from "@/components/shared/status-badge"
import type { Product } from "@/lib/types"

export function Availability({ a }: { a: Product["availability"] }) {
  if (a.status === "out_of_stock") return <StatusBadge tone="danger">Out of stock · {a.lead_time_days} d lead time</StatusBadge>
  if (a.status === "low_stock") return <StatusBadge tone="warning">Low stock · {a.available} left</StatusBadge>
  return <StatusBadge tone="success">In stock · {a.available}</StatusBadge>
}

export function PriceSource({ p }: { p: Pick<Product, "price_source" | "contract_name"> }) {
  if (p.price_source === "contract") return <StatusBadge tone="info">Contract price{p.contract_name ? ` · ${p.contract_name}` : ""}</StatusBadge>
  if (p.price_source === "list_tier") return <StatusBadge tone="neutral">Volume price</StatusBadge>
  return <StatusBadge tone="muted">List price</StatusBadge>
}
