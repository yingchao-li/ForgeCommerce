"use client"

import { useQuery } from "@tanstack/react-query"
import { ArrowRightIcon, RefreshCwIcon } from "lucide-react"
import Link from "next/link"
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Skeleton } from "@/components/ui/skeleton"
import { EmptyState, ErrorState } from "@/kit/ui-patterns/query-state"
import { PageHeader } from "@/kit/ui-patterns/page-header"
import { StatCard } from "@/kit/ui-patterns/stat-card"
import { StatusBadge } from "@/kit/ui-patterns/status-badge"
import { api } from "@/lib/api"
import { label, money, num } from "@/lib/format"
import { ERP_TONE, ORDER_TONE } from "@/lib/status"
import type { Kpis } from "@/lib/types"
import { ChartNoAxesColumnIcon } from "lucide-react"

const chartConfig = { value: { label: "Procurement value (EUR)", color: "var(--chart-1)" } } satisfies ChartConfig

function Attention({ kpis }: { kpis: Kpis }) {
  const items = [
    { n: kpis.pending_approvals, text: "quotes waiting for an approver", href: "/quotes?status=submitted" },
    { n: kpis.failed_erp_syncs, text: "ERP hand-offs dead-lettered", href: "/erp?status=dead" },
    { n: kpis.erp_retrying, text: "ERP hand-offs retrying", href: "/erp?status=pending" },
    { n: kpis.low_stock_items, text: "products at or below reorder level", href: "/inventory?low=1" },
  ].filter((i) => i.n > 0)
  return (
    <Card>
      <CardHeader>
        <CardTitle>Needs attention</CardTitle>
        <CardDescription>Live from the database. Nothing here is hardcoded.</CardDescription>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nothing needs attention right now.</p>
        ) : (
          <ul className="flex flex-col divide-y">
            {items.map((i) => (
              <li key={i.href}>
                <Link href={i.href} className="flex items-center justify-between gap-3 py-2.5 text-sm hover:text-primary focus-visible:rounded focus-visible:outline-2 focus-visible:outline-ring">
                  <span>
                    <strong className="tabular-nums">{num(i.n)}</strong> {i.text}
                  </span>
                  <ArrowRightIcon className="size-4 text-muted-foreground" aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}

function Breakdown({ title, data, tone }: { title: string; data: Record<string, number>; tone: Record<string, "info" | "success" | "warning" | "danger" | "muted" | "neutral"> }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1])
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {entries.length === 0 ? (
          <p className="text-sm text-muted-foreground">No data yet.</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {entries.map(([k, v]) => (
              <li key={k} className="flex items-center justify-between text-sm">
                <StatusBadge tone={tone[k] ?? "neutral"}>{label(k)}</StatusBadge>
                <span className="font-medium tabular-nums">{num(v)}</span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}

export function OverviewPage() {
  const q = useQuery({ queryKey: ["kpis"], queryFn: () => api<Kpis>("/admin/kpis"), refetchInterval: 15_000 })
  const k = q.data
  return (
    <>
      <PageHeader
        title="Executive Overview"
        description="Live platform metrics across all customer accounts."
        actions={
          <Button variant="outline" onClick={() => q.refetch()} disabled={q.isFetching}>
            <RefreshCwIcon className={q.isFetching ? "animate-spin" : undefined} data-icon="inline-start" />
            Refresh
          </Button>
        }
      />
      {q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : (
        <>
          <section aria-label="Key figures" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Total orders" value={k ? num(k.total_orders) : ""} loading={q.isPending} hint="All customer accounts" />
            <StatCard label="Procurement value" value={k ? money(k.procurement_value, "EUR", true) : ""} loading={q.isPending} hint="Excl. cancelled orders" />
            <StatCard label="Pending approvals" value={k ? num(k.pending_approvals) : ""} loading={q.isPending} hint="Submitted or under review" />
            <StatCard label="Low-stock items" value={k ? num(k.low_stock_items) : ""} loading={q.isPending} hint="Available ≤ reorder level" />
            <StatCard label="Failed ERP syncs" value={k ? num(k.failed_erp_syncs) : ""} loading={q.isPending} hint={k ? `${num(k.erp_retrying)} retrying · ${num(k.erp_queue_depth)} queued` : undefined} />
            <StatCard label="Active contracts" value={k ? num(k.active_contracts) : ""} loading={q.isPending} hint="Within validity window" />
          </section>
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Order trend</CardTitle>
                <CardDescription>Procurement value per day, from placed orders.</CardDescription>
              </CardHeader>
              <CardContent>
                {q.isPending ? (
                  <Skeleton className="h-64 w-full" />
                ) : !k || k.trend.length === 0 ? (
                  <EmptyState icon={ChartNoAxesColumnIcon} title="No orders yet" description="The trend appears once customers place orders." />
                ) : (
                  <ChartContainer config={chartConfig} className="h-64 w-full" role="img" aria-label="Bar chart of procurement value per day">
                    <BarChart data={k.trend.map((t) => ({ day: t.day.slice(5), value: Number(t.value), orders: t.orders }))} margin={{ left: 4, right: 4 }}>
                      <CartesianGrid vertical={false} />
                      <XAxis dataKey="day" tickLine={false} axisLine={false} tickMargin={8} />
                      <YAxis tickLine={false} axisLine={false} width={48} tickFormatter={(v: number) => (v >= 1000 ? `${Math.round(v / 1000)}k` : String(v))} />
                      <ChartTooltip content={<ChartTooltipContent />} />
                      <Bar dataKey="value" fill="var(--color-value)" radius={4} />
                    </BarChart>
                  </ChartContainer>
                )}
              </CardContent>
            </Card>
            {q.isPending || !k ? <Skeleton className="h-64 w-full" /> : <Attention kpis={k} />}
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            {k && <Breakdown title="Orders by status" data={k.orders_by_status} tone={ORDER_TONE} />}
            {k && <Breakdown title="ERP sync status" data={k.orders_by_erp_status} tone={ERP_TONE} />}
          </div>
        </>
      )}
    </>
  )
}
