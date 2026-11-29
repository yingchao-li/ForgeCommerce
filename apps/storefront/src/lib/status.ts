export type Tone = "neutral" | "success" | "warning" | "info" | "danger" | "muted"
export const ORDER_TONE: Record<string, Tone> = { confirmed: "info", processing: "info", shipped: "info", delivered: "success", cancelled: "muted" }
export const ERP_TONE: Record<string, Tone> = { pending: "warning", retrying: "warning", synced: "success", failed: "danger", cancelled: "muted" }
export const QUOTE_TONE: Record<string, Tone> = { draft: "muted", submitted: "info", under_review: "warning", approved: "success", rejected: "danger", converted: "success", expired: "muted" }
