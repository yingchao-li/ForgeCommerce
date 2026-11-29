"use client"

import { useQuery } from "@tanstack/react-query"
import { ClipboardCheckIcon, InfoIcon } from "lucide-react"

import { Alert, AlertDescription } from "@/components/ui/alert"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { DetailSkeleton, Dd, Dl, Dt, Section } from "@/features/common/detail"
import { FilterSelect } from "@/features/common/filter-select"
import { ServerTable } from "@/features/common/server-table"
import { useListParams } from "@/features/common/use-list-params"
import type { DataColumn } from "@/kit/data-table/data-table"
import { EmptyState, ErrorState } from "@/kit/ui-patterns/query-state"
import { PageHeader } from "@/kit/ui-patterns/page-header"
import { StatusBadge } from "@/kit/ui-patterns/status-badge"
import { api } from "@/lib/api"
import { date, dateTime, label, money } from "@/lib/format"
import { QUOTE_TONE } from "@/lib/status"
import type { Page, QuoteDetail, QuoteSummary } from "@/lib/types"

const COLUMNS: DataColumn<QuoteSummary>[] = [
  { id: "number", header: "Quote", cell: (x) => <span className="font-medium">{x.number}</span> },
  { id: "title", header: "Title", cell: (x) => x.title || "—" },
  { id: "company", header: "Customer", cell: (x) => x.company_name },
  { id: "by", header: "Requested by", cell: (x) => x.created_by_name },
  { id: "status", header: "Status", cell: (x) => <StatusBadge tone={QUOTE_TONE[x.status] ?? "neutral"}>{label(x.status)}</StatusBadge> },
  { id: "total", header: "Total", className: "text-end", cell: (x) => <span className="tabular-nums">{money(x.total, x.currency)}</span> },
  { id: "submitted", header: "Submitted", cell: (x) => dateTime(x.submitted_at) },
]

function QuoteSheet({ id, onClose }: { id: string | null; onClose: () => void }) {
  const q = useQuery({ queryKey: ["quote", id], queryFn: () => api<QuoteDetail>(`/admin/quotes/${id}`), enabled: !!id })
  const x = q.data
  return (
    <Sheet open={!!id} onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-xl">
        <SheetHeader>
          <SheetTitle>{x ? x.number : "Quote"}</SheetTitle>
          <SheetDescription>{x ? `${x.company_name} · ${x.title || "Untitled request"}` : "Quote details"}</SheetDescription>
        </SheetHeader>
        {q.isPending && <DetailSkeleton />}
        {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} className="m-4 border" />}
        {x && (
          <div className="flex flex-col gap-6 p-4 pt-0">
            <Dl>
              <Dt>Status</Dt>
              <Dd><StatusBadge tone={QUOTE_TONE[x.status] ?? "neutral"}>{label(x.status)}</StatusBadge></Dd>
              <Dt>Requested by</Dt>
              <Dd>{x.created_by_name}</Dd>
              <Dt>Valid until</Dt>
              <Dd>{date(x.valid_until)}</Dd>
              {x.rejection_reason && (<><Dt>Rejected because</Dt><Dd>{x.rejection_reason}</Dd></>)}
              {x.note && (<><Dt>Note</Dt><Dd>{x.note}</Dd></>)}
            </Dl>
            <Section title="Lines (prices frozen at creation)">
              <Table aria-label="Quote lines">
                <TableHeader>
                  <TableRow>
                    <TableHead>Item</TableHead>
                    <TableHead className="text-end">Qty</TableHead>
                    <TableHead className="text-end">Unit</TableHead>
                    <TableHead className="text-end">Total</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {x.lines.map((l) => (
                    <TableRow key={l.product_id}>
                      <TableCell>
                        <div className="font-medium">{l.sku}</div>
                        <div className="text-xs text-muted-foreground">{l.name} · {label(l.price_source)} price</div>
                      </TableCell>
                      <TableCell className="text-end tabular-nums">{l.quantity}</TableCell>
                      <TableCell className="text-end tabular-nums">{money(l.unit_price, x.currency)}</TableCell>
                      <TableCell className="text-end tabular-nums">{money(l.line_total, x.currency)}</TableCell>
                    </TableRow>
                  ))}
                  <TableRow>
                    <TableCell colSpan={3} className="text-end font-medium">Total</TableCell>
                    <TableCell className="text-end font-medium tabular-nums">{money(x.total, x.currency)}</TableCell>
                  </TableRow>
                </TableBody>
              </Table>
            </Section>
            <Section title="Audit trail">
              <ol className="flex flex-col gap-2 border-s ps-4 text-sm">
                {x.events.map((e, i) => (
                  <li key={i}>
                    <div className="font-medium">{e.from_status ? `${label(e.from_status)} → ${label(e.to_status)}` : label(e.to_status)}</div>
                    <div className="text-xs text-muted-foreground">{e.actor_name} · {dateTime(e.created_at)}{e.comment ? ` · “${e.comment}”` : ""}</div>
                  </li>
                ))}
              </ol>
            </Section>
          </div>
        )}
      </SheetContent>
    </Sheet>
  )
}

export function QuotesPage() {
  const { params, set } = useListParams(["status"])
  const q = useQuery({
    queryKey: ["quotes", params.status, params.page, params.size],
    queryFn: () => api<Page<QuoteSummary>>("/admin/quotes", { query: { status: params.status as string, page: params.page as number, page_size: params.size as number } }),
    placeholderData: (prev) => prev,
  })
  return (
    <>
      <PageHeader title="Quotations & Approvals" description="Oversight of every customer's RFQ workflow, with its full audit trail." />
      <Alert>
        <InfoIcon aria-hidden />
        <AlertDescription>Approving and rejecting is done by the customer&apos;s own Approver in the storefront, never by the platform operator. Self-approval is blocked by the API. This view is read-only.</AlertDescription>
      </Alert>
      <ServerTable
        label="Quotations"
        columns={COLUMNS}
        getRowId={(x) => x.id}
        data={q.data}
        loading={q.isPending}
        error={q.error}
        onRetry={() => q.refetch()}
        page={params.page as number}
        pageSize={params.size as number}
        onPage={(page) => set({ page })}
        onPageSize={(size) => set({ size, page: 1 })}
        onRowClick={(x) => set({ open: x.id })}
        filters={<FilterSelect label="Status" value={(params.status as string) ?? ""} onChange={(v) => set({ status: v || null, page: 1 })} options={["draft", "submitted", "under_review", "approved", "rejected", "converted", "expired"].map((v) => ({ value: v, label: label(v) }))} />}
        empty={<EmptyState icon={ClipboardCheckIcon} title="No quotations" description="Quotes appear when customers request them." />}
      />
      <QuoteSheet id={params.open as string | null} onClose={() => set({ open: null })} />
    </>
  )
}
