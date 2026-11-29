import type { Tone } from "@/kit/ui-patterns/status-badge"

export const ORDER_TONE: Record<string, Tone> = { confirmed: "info", processing: "info", shipped: "info", delivered: "success", cancelled: "muted" }
export const ERP_TONE: Record<string, Tone> = { pending: "warning", synced: "success", failed: "danger", retrying: "warning", cancelled: "muted" }
export const QUOTE_TONE: Record<string, Tone> = {
  draft: "muted", submitted: "info", under_review: "warning", approved: "success", rejected: "danger", converted: "success", expired: "muted",
}
export const OUTBOX_TONE: Record<string, Tone> = { pending: "warning", in_progress: "info", delivered: "success", dead: "danger", cancelled: "muted" }
export const CONTRACT_TONE: Record<string, Tone> = { active: "success", draft: "muted", expired: "muted", suspended: "warning" }
