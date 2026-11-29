"use client"

import { useQuery } from "@tanstack/react-query"
import { ShoppingCartIcon } from "lucide-react"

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
import { dateTime, label, money } from "@/lib/format"
import { ERP_TONE, ORDER_TONE } from "@/lib/status"
import type { OrderDetail, OrderSummary, Page } from "@/lib/types"

const COLUMNS: DataColumn<OrderSummary>[] = [
  { id: "number", header: "Order", cell: (o) => <span className="font-medium">{o.number}</span> },
  { id: "company", header: "Customer", cell: (o) => o.company_name },
  { id: "po", header: "PO reference", cell: (o) => o.po_reference ?? "—" },
  { id: "status", header: "Status", cell: (o) => <StatusBadge tone={ORDER_TONE[o.status] ?? "neutral"}>{label(o.status)}</StatusBadge> },
  { id: "erp", header: "ERP sync", cell: (o) => <StatusBadge tone={ERP_TONE[o.erp_sync_status] ?? "neutral"}>{label(o.erp_sync_status)}</StatusBadge> },
  { id: "total", header: "Total", className: "text-end", cell: (o) => <span className="tabular-nums">{money(o.total, o.currency)}</span> },
  { id: "created", header: "Placed", cell: (o) => dateTime(o.created_at) },
]

function OrderSheet({ id, onClose }: { id: string | null; onClose: () => void }) {
  const q = useQuery({ queryKey: ["order", id], queryFn: () => api<OrderDetail>(`/admin/orders/${id}`), enabled: !!id })
  const o = q.data
  return (
    <Sheet open={!!id} onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-xl">
        <SheetHeader>
          <SheetTitle>{o ? o.number : "Order"}</SheetTitle>
          <SheetDescription>{o ? `${o.company_name} · placed ${dateTime(o.created_at)}` : "Order details"}</SheetDescription>
        </SheetHeader>
        {q.isPending && <DetailSkeleton />}
        {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} className="m-4 border" />}
        {o && (
          <div className="flex flex-col gap-6 p-4 pt-0">
            <Dl>
              <Dt>Status</Dt>
              <Dd><StatusBadge tone={ORDER_TONE[o.status] ?? "neutral"}>{label(o.status)}</StatusBadge></Dd>
              <Dt>ERP sync</Dt>
              <Dd><StatusBadge tone={ERP_TONE[o.erp_sync_status] ?? "neutral"}>{label(o.erp_sync_status)}</StatusBadge></Dd>
              <Dt>ERP reference</Dt>
              <Dd>{o.erp_reference ?? "Not yet acknowledged"}</Dd>
              <Dt>PO reference</Dt>
              <Dd>{o.po_reference ?? "—"}</Dd>
              <Dt>Ship to</Dt>
              <Dd>{[o.shipping_address.company, o.shipping_address.street, `${o.shipping_address.postal_code ?? ""} ${o.shipping_address.city ?? ""}`, o.shipping_address.country].filter(Boolean).join(", ")}</Dd>
              {o.quote_id && (<><Dt>From quote</Dt><Dd>Converted from an approved quote</Dd></>)}
            </Dl>
            <Section title="Lines">
              <Table aria-label="Order lines">
                <TableHeader>
                  <TableRow>
                    <TableHead>Item</TableHead>
                    <TableHead className="text-end">Qty</TableHead>
                    <TableHead className="text-end">Unit</TableHead>
                    <TableHead className="text-end">Total</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {o.lines.map((l) => (
                    <TableRow key={l.product_id}>
                      <TableCell>
                        <div className="font-medium">{l.sku}</div>
                        <div className="text-xs text-muted-foreground">{l.name} · {label(l.price_source)} price</div>
                      </TableCell>
                      <TableCell className="text-end tabular-nums">{l.quantity}</TableCell>
                      <TableCell className="text-end tabular-nums">{money(l.unit_price, o.currency)}</TableCell>
                      <TableCell className="text-end tabular-nums">{money(l.line_total, o.currency)}</TableCell>
                    </TableRow>
                  ))}
                  <TableRow>
                    <TableCell colSpan={3} className="text-end font-medium">Total</TableCell>
                    <TableCell className="text-end font-medium tabular-nums">{money(o.total, o.currency)}</TableCell>
                  </TableRow>
                </TableBody>
              </Table>
            </Section>
            <Section title="Timeline">
              <ol className="flex flex-col gap-2 border-s ps-4 text-sm">
                {o.events.map((e, i) => (
                  <li key={i}>
                    <div className="font-medium">{label(e.event_type)}</div>
                    <div className="text-xs text-muted-foreground">{dateTime(e.created_at)}{e.detail ? ` · ${e.detail}` : ""}</div>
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

export function OrdersPage() {
  const { params, set } = useListParams(["status", "erp"])
  const q = useQuery({
    queryKey: ["orders", params.q, params.status, params.erp, params.page, params.size],
    queryFn: () => api<Page<OrderSummary>>("/admin/orders", { query: { q: params.q as string, status: params.status as string, erp_status: params.erp as string, page: params.page as number, page_size: params.size as number } }),
    placeholderData: (prev) => prev,
  })
  return (
    <>
      <PageHeader title="Orders" description="Every order across customer accounts, with live ERP hand-off state." />
      <ServerTable
        label="Orders"
        columns={COLUMNS}
        getRowId={(o) => o.id}
        data={q.data}
        loading={q.isPending}
        error={q.error}
        onRetry={() => q.refetch()}
        page={params.page as number}
        pageSize={params.size as number}
        onPage={(page) => set({ page })}
        onPageSize={(size) => set({ size, page: 1 })}
        search={params.q as string}
        onSearch={(text) => set({ q: text || null, page: 1 })}
        searchPlaceholder="Order no., PO or customer"
        onRowClick={(o) => set({ open: o.id })}
        filters={
          <>
            <FilterSelect label="Status" value={(params.status as string) ?? ""} onChange={(v) => set({ status: v || null, page: 1 })} options={["confirmed", "processing", "shipped", "delivered", "cancelled"].map((v) => ({ value: v, label: label(v) }))} />
            <FilterSelect label="ERP sync" value={(params.erp as string) ?? ""} onChange={(v) => set({ erp: v || null, page: 1 })} options={["pending", "retrying", "synced", "failed", "cancelled"].map((v) => ({ value: v, label: label(v) }))} />
          </>
        }
        empty={<EmptyState icon={ShoppingCartIcon} title="No orders match" description="Change the filters or search, or place an order in the storefront." />}
      />
      <OrderSheet id={params.open as string | null} onClose={() => set({ open: null })} />
    </>
  )
}
