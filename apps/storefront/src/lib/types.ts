export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export type Role = "buyer" | "approver" | "company_admin" | "platform_admin"
export interface Me {
  user: { id: string; email: string; full_name: string; role: Role; job_title: string | null; is_active: boolean; company_id: string }
  company: { id: string; name: string; slug: string; country: string; currency: string; is_operator: boolean }
  permissions: string[]
}
export interface Persona { key: string; label: string; blurb: string; role: string; company: string }
export interface TokenOut { access_token: string; expires_in: number; me: Me }
export interface Category { id: string; parent_id: string | null; name: string; slug: string }
export interface Tier { min_qty: number; unit_price: string }
export interface Product {
  id: string; sku: string; name: string; brand: string; description: string; category: Category; unit: string
  specs: Record<string, string | number | boolean>; image_key: string; currency: string
  list_price: string; your_price: string; price_source: "list" | "list_tier" | "contract"; contract_name: string | null
  price_tiers: Tier[]
  availability: { status: "in_stock" | "low_stock" | "out_of_stock"; available: number; lead_time_days: number }
}
export interface CartLine { product_id: string; sku: string; name: string; image_key: string; quantity: number; unit_price: string; line_total: string; price_source: string; contract_name: string | null; available: number; in_stock: boolean }
export interface Cart { lines: CartLine[]; total: string; currency: string; item_count: number }
export interface OrderSummary { id: string; number: string; status: string; erp_sync_status: string; po_reference: string | null; currency: string; total: string; line_count: number; company_id: string; created_at: string }
export interface OrderLine { product_id: string; sku: string; name: string; quantity: number; unit_price: string; line_total: string; price_source: string }
export interface OrderDetail extends OrderSummary { erp_reference: string | null; quote_id: string | null; shipping_address: Record<string, string>; placed_by: string; lines: OrderLine[]; events: { event_type: string; detail: string | null; created_at: string }[] }
export interface QuoteSummary { id: string; number: string; title: string; status: string; total: string; currency: string; line_count: number; created_by: string; created_by_name: string; company_id: string; submitted_at: string | null; valid_until: string | null; order_id: string | null; created_at: string }
export interface QuoteDetail extends QuoteSummary {
  note: string; rejection_reason: string | null
  lines: { product_id: string; sku: string; name: string; quantity: number; unit_price: string; line_total: string; price_source: string }[]
  events: { from_status: string | null; to_status: string; actor_name: string; comment: string | null; created_at: string }[]
  allowed_actions: string[]
}
export interface Overview { spend_30d: string; orders_total: number; open_orders: number; pending_quotes: number; approved_quotes_awaiting_order: number; trend: { day: string; orders: number; value: string }[] }
export interface CompanyUser { id: string; email: string; full_name: string; role: Role; job_title: string | null; is_active: boolean; company_id: string }
export interface ContractRow { id: string; company_id: string; name: string; status: string; valid_from: string; valid_to: string | null; tier_count: number }
