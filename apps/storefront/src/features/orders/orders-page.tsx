"use client"

import { useQuery } from "@tanstack/react-query"
import { PackageIcon, SearchIcon } from "lucide-react"
import Link from "next/link"
import { parseAsInteger, parseAsString, useQueryStates } from "nuqs"
import { useEffect, useState } from "react"

import { EmptyState, ErrorState } from "@/components/shared/query-state"
import { NativeSelect } from "@/components/shared/native-select"
import { PageHeader } from "@/components/shared/page-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Pager } from "@/features/common/simple-list"
import { api } from "@/lib/api"
import { dateTime, label, money } from "@/lib/format"
import { ERP_TONE, ORDER_TONE } from "@/lib/status"
import type { OrderSummary, Page } from "@/lib/types"

export function OrdersPage() {
  const [p, setP] = useQueryStates({ status: parseAsString.withDefault(""), q: parseAsString.withDefault(""), page: parseAsInteger.withDefault(1) }, { history: "replace" })
  const [text, setText] = useState(p.q)
  useEffect(() => { const t = setTimeout(() => { if (text !== p.q) setP({ q: text || null, page: 1 }) }, 300); return () => clearTimeout(t) }, [text, p.q, setP])
  const q = useQuery({ queryKey: ["orders", p], placeholderData: (prev) => prev, queryFn: () => api<Page<OrderSummary>>("/orders", { query: { status: p.status, q: p.q, page: p.page, page_size: 15 } }) })
  return (
    <>
      <PageHeader title="Order History" description="All orders placed by your company." />
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative w-64">
          <SearchIcon className="pointer-events-none absolute start-2.5 top-2.5 size-4 text-muted-foreground" aria-hidden />
          <Input aria-label="Search orders" placeholder="Order or PO number" className="ps-8" value={text} onChange={(e) => setText(e.target.value)} />
        </div>
        <NativeSelect aria-label="Status" className="w-48" value={p.status} onChange={(e) => setP({ status: e.target.value || null, page: 1 })}>
          <option value="">Status: all</option>
          {["confirmed", "processing", "shipped", "delivered", "cancelled"].map((s) => <option key={s} value={s}>{label(s)}</option>)}
        </NativeSelect>
      </div>
      {q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : q.isPending ? <Skeleton className="h-64 w-full" /> : q.data.items.length === 0 ? (
        <EmptyState icon={PackageIcon} title="No orders found" description={p.q || p.status ? "No order matches the current filters." : "Orders appear here once you check out the cart or convert an approved quote."} actionLabel="Browse the catalog" actionHref="/catalog" />
      ) : (
        <>
          <div className="overflow-x-auto rounded-xl border bg-card">
            <Table aria-label="Orders">
              <TableHeader><TableRow><TableHead>Order</TableHead><TableHead>PO reference</TableHead><TableHead>Status</TableHead><TableHead>ERP</TableHead><TableHead className="text-end">Lines</TableHead><TableHead className="text-end">Total</TableHead><TableHead>Placed</TableHead></TableRow></TableHeader>
              <TableBody>
                {q.data.items.map((o) => (
                  <TableRow key={o.id}>
                    <TableCell><Link href={`/orders/${o.id}`} className="font-medium text-primary hover:underline">{o.number}</Link></TableCell>
                    <TableCell>{o.po_reference || "—"}</TableCell>
                    <TableCell><StatusBadge tone={ORDER_TONE[o.status] ?? "neutral"}>{label(o.status)}</StatusBadge></TableCell>
                    <TableCell><StatusBadge tone={ERP_TONE[o.erp_sync_status] ?? "neutral"}>{label(o.erp_sync_status)}</StatusBadge></TableCell>
                    <TableCell className="text-end tabular-nums">{o.line_count}</TableCell>
                    <TableCell className="text-end tabular-nums">{money(o.total, o.currency)}</TableCell>
                    <TableCell>{dateTime(o.created_at)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <Pager page={p.page} size={15} total={q.data.total} onPage={(page) => setP({ page })} />
        </>
      )}
    </>
  )
}
