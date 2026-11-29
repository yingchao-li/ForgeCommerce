const nf = new Map<string, Intl.NumberFormat>()
export function money(value: string | number | null | undefined, currency = "EUR", compact = false): string {
  if (value === null || value === undefined) return "—"
  const key = `${currency}|${compact}`
  if (!nf.has(key)) nf.set(key, new Intl.NumberFormat("en-IE", { style: "currency", currency, ...(compact ? { notation: "compact", maximumFractionDigits: 1 } : {}) }))
  return nf.get(key)!.format(Number(value))
}
export const num = (v: number) => new Intl.NumberFormat("en-IE").format(v)
export function dateTime(iso: string | null | undefined): string {
  if (!iso) return "—"
  return new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso))
}
export function date(iso: string | null | undefined): string {
  if (!iso) return "—"
  return new Intl.DateTimeFormat("en-GB", { dateStyle: "medium" }).format(new Date(iso))
}
export const label = (s: string) => s.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase())
