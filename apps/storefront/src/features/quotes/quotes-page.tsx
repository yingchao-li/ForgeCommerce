"use client"

import { useQuery } from "@tanstack/react-query"
import { FileTextIcon } from "lucide-react"
import Link from "next/link"
import { parseAsBoolean, parseAsInteger, parseAsString, useQueryStates } from "nuqs"

import { EmptyState, ErrorState } from "@/components/shared/query-state"
import { NativeSelect } from "@/components/shared/native-select"
import { PageHeader } from "@/components/shared/page-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Pager } from "@/features/common/simple-list"
import { api } from "@/lib/api"
import { date, label, money } from "@/lib/format"
import { QUOTE_TONE } from "@/lib/status"
import type { Page, QuoteSummary } from "@/lib/types"

export function QuotesTable({ data }: { data: Page<QuoteSummary> }) {
  return (
    <div className="overflow-x-auto rounded-xl border bg-card">
      <Table aria-label="Quotations">
        <TableHeader>
          <TableRow><TableHead>Quote</TableHead><TableHead>Title</TableHead><TableHead>Requested by</TableHead><TableHead>Status</TableHead><TableHead className="text-end">Total</TableHead><TableHead>Created</TableHead></TableRow>
        </TableHeader>
        <TableBody>
          {data.items.map((q) => (
            <TableRow key={q.id}>
              <TableCell><Link href={`/quotes/${q.id}`} className="font-medium text-primary hover:underline">{q.number}</Link></TableCell>
              <TableCell>{q.title || "—"}</TableCell>
              <TableCell>{q.created_by_name}</TableCell>
              <TableCell><StatusBadge tone={QUOTE_TONE[q.status] ?? "neutral"}>{label(q.status)}</StatusBadge></TableCell>
              <TableCell className="text-end tabular-nums">{money(q.total, q.currency)}</TableCell>
              <TableCell>{date(q.created_at)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

export function QuotesPage() {
  const [p, setP] = useQueryStates({ status: parseAsString.withDefault(""), mine: parseAsBoolean.withDefault(false), page: parseAsInteger.withDefault(1) }, { history: "replace" })
  const q = useQuery({ queryKey: ["quotes", p], placeholderData: (prev) => prev, queryFn: () => api<Page<QuoteSummary>>("/quotes", { query: { status: p.status, mine: p.mine || undefined, page: p.page, page_size: 15 } }) })
  return (
    <>
      <PageHeader title="Requests for Quotation" description="Draft, submit, and follow approval of your company's RFQs." actions={<Button asChild><Link href="/cart"><FileTextIcon />New RFQ from cart</Link></Button>} />
      <div className="flex flex-wrap items-center gap-3">
        <NativeSelect aria-label="Status" className="w-48" value={p.status} onChange={(e) => setP({ status: e.target.value || null, page: 1 })}>
          <option value="">Status: all</option>
          {["draft", "submitted", "under_review", "approved", "rejected", "converted", "expired"].map((s) => <option key={s} value={s}>{label(s)}</option>)}
        </NativeSelect>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="size-4 accent-[#2563EB]" checked={p.mine} onChange={(e) => setP({ mine: e.target.checked || null, page: 1 })} />Only mine</label>
      </div>
      {q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : q.isPending ? <Skeleton className="h-64 w-full" /> : q.data.items.length === 0 ? (
        <EmptyState icon={FileTextIcon} title="No quotations" description="Add products to the cart and choose “Create RFQ from cart”." actionLabel="Browse the catalog" actionHref="/catalog" />
      ) : (<><QuotesTable data={q.data} /><Pager page={p.page} size={15} total={q.data.total} onPage={(page) => setP({ page })} /></>)}
    </>
  )
}
