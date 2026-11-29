"use client"

import { useQuery } from "@tanstack/react-query"
import { ArrowRightIcon } from "lucide-react"
import Link from "next/link"
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { ErrorState } from "@/components/shared/query-state"
import { PageHeader } from "@/components/shared/page-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import { useMe } from "@/lib/auth"
import { date, label, money, num } from "@/lib/format"
import { ORDER_TONE, QUOTE_TONE } from "@/lib/status"
import type { OrderSummary, Overview, Page, QuoteSummary } from "@/lib/types"

function Kpi({ title, value, hint, href, loading }: { title: string; value: string; hint: string; href?: string; loading: boolean }) {
  const body = (
    <Card className="h-full transition-colors hover:border-primary/50">
      <CardHeader>
        <CardDescription>{title}</CardDescription>
        <CardTitle className="text-2xl tabular-nums">{loading ? <Skeleton className="h-8 w-24" /> : value}</CardTitle>
      </CardHeader>
      <CardContent className="text-xs text-muted-foreground">{hint}</CardContent>
    </Card>
  )
  return href ? <Link href={href} className="rounded-xl focus-visible:outline-2 focus-visible:outline-ring">{body}</Link> : body
}

export function OverviewPage() {
  const me = useMe()
  const canReview = me.permissions.includes("quote:review")
  const ov = useQuery({ queryKey: ["overview"], queryFn: () => api<Overview>("/company/overview") })
  const orders = useQuery({ queryKey: ["orders", "recent"], queryFn: () => api<Page<OrderSummary>>("/orders", { query: { page_size: 5 } }) })
  const quotes = useQuery({ queryKey: ["quotes", "recent"], queryFn: () => api<Page<QuoteSummary>>("/quotes", { query: { page_size: 5 } }) })
  const o = ov.data
  return (
    <>
      <PageHeader title="Procurement Overview" description={`${me.company.name} · last 30 days`} actions={<Button asChild><Link href="/catalog">Browse catalog <ArrowRightIcon /></Link></Button>} />
      {ov.isError ? <ErrorState error={ov.error} onRetry={() => ov.refetch()} /> : (
        <section aria-label="Key figures" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Kpi title="Spend (30 days)" value={o ? money(o.spend_30d, me.company.currency) : ""} hint="Excl. cancelled orders" loading={ov.isPending} />
          <Kpi title="Open orders" value={o ? num(o.open_orders) : ""} hint={o ? `${num(o.orders_total)} orders in total` : ""} href="/orders" loading={ov.isPending} />
          <Kpi title="Quotes in review" value={o ? num(o.pending_quotes) : ""} hint={canReview ? "Waiting for an approver" : "Submitted or under review"} href={canReview ? "/approvals" : "/quotes"} loading={ov.isPending} />
          <Kpi title="Approved, not ordered" value={o ? num(o.approved_quotes_awaiting_order) : ""} hint="Ready to convert into an order" href="/quotes?status=approved" loading={ov.isPending} />
        </section>
      )}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Order value per day</CardTitle><CardDescription>From your company&apos;s placed orders.</CardDescription></CardHeader>
          <CardContent>
            {ov.isPending ? <Skeleton className="h-56 w-full" /> : !o || o.trend.length === 0 ? <p className="py-12 text-center text-sm text-muted-foreground">No orders in the last 30 days.</p> : (
              <div className="h-56 w-full" role="img" aria-label="Bar chart of order value per day">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={o.trend.map((t) => ({ day: t.day.slice(5), value: Number(t.value) }))}>
                    <CartesianGrid vertical={false} stroke="#E2E8F0" />
                    <XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fill: "#64748B", fontSize: 12 }} />
                    <YAxis tickLine={false} axisLine={false} width={44} tick={{ fill: "#64748B", fontSize: 12 }} />
                    <Tooltip formatter={(v) => money(Number(v), me.company.currency)} cursor={{ fill: "#EFF6FF" }} />
                    <Bar dataKey="value" fill="#2563EB" radius={4} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Recent quotes</CardTitle></CardHeader>
          <CardContent>
            {quotes.isPending ? <Skeleton className="h-40 w-full" /> : quotes.isError ? <ErrorState error={quotes.error} onRetry={() => quotes.refetch()} /> : quotes.data.items.length === 0 ? <p className="text-sm text-muted-foreground">No quotes yet. Add items to the cart and request a quote.</p> : (
              <ul className="flex flex-col divide-y">
                {quotes.data.items.map((q) => (
                  <li key={q.id}><Link href={`/quotes/${q.id}`} className="flex items-center justify-between gap-2 py-2 text-sm hover:text-primary"><span className="min-w-0 truncate">{q.number}</span><StatusBadge tone={QUOTE_TONE[q.status] ?? "neutral"}>{label(q.status)}</StatusBadge></Link></li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader><CardTitle>Recent orders</CardTitle></CardHeader>
        <CardContent>
          {orders.isPending ? <Skeleton className="h-32 w-full" /> : orders.isError ? <ErrorState error={orders.error} onRetry={() => orders.refetch()} /> : orders.data.items.length === 0 ? <p className="text-sm text-muted-foreground">No orders yet.</p> : (
            <ul className="flex flex-col divide-y">
              {orders.data.items.map((x) => (
                <li key={x.id}>
                  <Link href={`/orders/${x.id}`} className="grid grid-cols-[1fr_auto] items-center gap-2 py-2.5 text-sm hover:text-primary sm:grid-cols-[1fr_8rem_8rem_8rem]">
                    <span className="font-medium">{x.number}</span>
                    <span className="hidden text-muted-foreground sm:block">{date(x.created_at)}</span>
                    <span className="hidden sm:block"><StatusBadge tone={ORDER_TONE[x.status] ?? "neutral"}>{label(x.status)}</StatusBadge></span>
                    <span className="text-end tabular-nums">{money(x.total, x.currency)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </>
  )
}
