const nf = new Map<string, Intl.NumberFormat>()
export function money(value: string | number | null | undefined, currency = "EUR"): string {
  if (value === null || value === undefined) return "—"
  if (!nf.has(currency)) nf.set(currency, new Intl.NumberFormat("en-IE", { style: "currency", currency }))
  return nf.get(currency)!.format(Number(value))
}
export const num = (v: number) => new Intl.NumberFormat("en-IE").format(v)
export const dateTime = (iso: string | null | undefined) => (iso ? new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso)) : "—")
export const date = (iso: string | null | undefined) => (iso ? new Intl.DateTimeFormat("en-GB", { dateStyle: "medium" }).format(new Date(iso)) : "—")
export const label = (s: string) => s.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase())
