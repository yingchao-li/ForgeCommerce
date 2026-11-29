export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}
export interface Me {
  user: { id: string; email: string; full_name: string; role: string; job_title: string | null; is_active: boolean; company_id: string }
  company: { id: string; name: string; slug: string; country: string; currency: string; is_operator: boolean }
  permissions: string[]
}
export interface Persona { key: string; label: string; blurb: string; role: string; company: string }
export interface TokenOut { access_token: string; expires_in: number; me: Me }

export interface Kpis {
  total_orders: number
  procurement_value: string
  pending_approvals: number
  low_stock_items: number
  failed_erp_syncs: number
  erp_retrying: number
  erp_queue_depth: number
  active_contracts: number
  orders_by_status: Record<string, number>
  orders_by_erp_status: Record<string, number>
  trend: { day: string; orders: number; value: string }[]
  [k: string]: unknown
}
export interface OrderSummary {
  id: string; number: string; status: string; erp_sync_status: string; po_reference: string | null; currency: string
  total: string; line_count: number; company_id: string; company_name: string; created_at: string
}
export interface OrderLine { product_id: string; sku: string; name: string; quantity: number; unit_price: string; line_total: string; price_source: string }
export interface OrderEvent { event_type: string; detail: string | null; created_at: string }
export interface OrderDetail extends OrderSummary {
  erp_reference: string | null
  quote_id: string | null
  shipping_address: Record<string, string>
  placed_by: string
  lines: OrderLine[]
  events: OrderEvent[]
}
export interface ProductRow { id: string; sku: string; name: string; brand: string; category: string; base_price: string; currency: string; lead_time_days: number; is_active: boolean }
export interface StockRow { product_id: string; sku: string; name: string; category: string; on_hand: number; reserved: number; available: number; reorder_level: number; low_stock: boolean }
export interface Reservation { id: string; sku: string; company: string; quantity: number; status: string; expires_at: string | null; order_id: string | null; created_at: string }
export interface CompanyRow { id: string; name: string; slug: string; country: string; is_operator: boolean; is_active: boolean; users: number; orders: number; spend: string; active_contracts: number }
export interface ContractRow { id: string; company_id: string; name: string; status: string; valid_from: string; valid_to: string | null; tier_count: number }
export interface QuoteSummary {
  id: string; number: string; title: string; status: string; total: string; currency: string; line_count: number
  created_by_name: string; company_id: string; company_name: string; submitted_at: string | null; valid_until: string | null; order_id: string | null; created_at: string
}
export interface AuditRow { id: string; created_at: string; actor: string | null; company: string | null; action: string; entity_type: string; entity_id: string; detail: Record<string, unknown> }
export interface OutboxRow {
  id: string; order_id: string; order_number: string | null; company_name: string | null; event_type: string; status: string; attempts: number
  next_attempt_at: string | null; last_error: string | null; created_at: string; delivered_at: string | null; total: string | null; erp_reference: string | null
}
export interface Attempt { attempt_no: number; outcome: string; http_status: number | null; error: string | null; duration_ms: number | null; created_at: string }
export interface Faults { mode: string; delay_ms: number; remaining: number | null; probability: number; [k: string]: unknown }
export interface QuoteLine { product_id: string; sku: string; name: string; quantity: number; unit_price: string; line_total: string; price_source: string }
export interface QuoteEvent { from_status: string | null; to_status: string; actor_name: string; comment: string | null; created_at: string }
export interface QuoteDetail extends QuoteSummary { note: string; rejection_reason: string | null; lines: QuoteLine[]; events: QuoteEvent[]; allowed_actions: string[] }
export interface Tier { product_id?: string; sku: string; product_name?: string; min_qty: number; unit_price: string; list_price?: string }
export interface ContractDetail extends ContractRow { tiers: Tier[] }
export interface Category { id: string; parent_id: string | null; name: string; slug: string }
