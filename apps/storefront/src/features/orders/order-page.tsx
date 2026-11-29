"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { BanIcon, LoaderCircleIcon } from "lucide-react"
import Link from "next/link"
import { useParams } from "next/navigation"
import { useState } from "react"

import { ErrorState } from "@/components/shared/query-state"
import { PageHeader } from "@/components/shared/page-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { api, ApiError } from "@/lib/api"
import { useMe } from "@/lib/auth"
import { dateTime, label, money } from "@/lib/format"
import { notify } from "@/lib/notify"
import { ERP_TONE, ORDER_TONE } from "@/lib/status"
import type { OrderDetail } from "@/lib/types"

export function OrderPage() {
  const { id } = useParams<{ id: string }>()
  const me = useMe()
  const qc = useQueryClient()
  const [confirm, setConfirm] = useState(false)
  const q = useQuery({ queryKey: ["order", id], queryFn: () => api<OrderDetail>(`/orders/${id}`), refetchInterval: (query) => (query.state.data && ["pending", "retrying"].includes(query.state.data.erp_sync_status) ? 4000 : false) })
  const cancel = useMutation({
    mutationFn: () => api<OrderDetail>(`/orders/${id}/cancel`, { method: "POST" }),
    onSuccess: () => { notify.success("Order cancelled", "Reserved stock was released."); setConfirm(false); qc.invalidateQueries() },
    onError: (e) => { setConfirm(false); notify.error(e, "Could not cancel the order") },
  })
  if (q.isPending) return <Skeleton className="h-96 w-full" />
  if (q.isError) return <ErrorState error={q.error instanceof ApiError && q.error.status === 404 ? new Error("This order does not exist, or it belongs to another company.") : q.error} onRetry={() => q.refetch()} />
  const o = q.data
  const canCancel = o.status === "confirmed" && me.permissions.includes("order:create")
  const addr = o.shipping_address
  return (
    <>
      <nav aria-label="Breadcrumb" className="text-sm text-muted-foreground"><Link href="/orders" className="hover:text-foreground">Orders</Link> / {o.number}</nav>
      <PageHeader title={o.number} description={`Placed ${dateTime(o.created_at)}${o.po_reference ? ` · PO ${o.po_reference}` : ""}`}
        actions={<div className="flex items-center gap-2"><StatusBadge tone={ORDER_TONE[o.status] ?? "neutral"}>{label(o.status)}</StatusBadge><StatusBadge tone={ERP_TONE[o.erp_sync_status] ?? "neutral"}>ERP: {label(o.erp_sync_status)}</StatusBadge>{canCancel && <Button variant="outline" onClick={() => setConfirm(true)}><BanIcon />Cancel order</Button>}</div>} />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <Card>
          <CardHeader><CardTitle>Lines</CardTitle><CardDescription>Prices were computed by the server when the order was placed.</CardDescription></CardHeader>
          <CardContent className="overflow-x-auto">
            <Table aria-label="Order lines">
              <TableHeader><TableRow><TableHead>Item</TableHead><TableHead className="text-end">Qty</TableHead><TableHead className="text-end">Unit</TableHead><TableHead className="text-end">Total</TableHead></TableRow></TableHeader>
              <TableBody>
                {o.lines.map((l) => (
                  <TableRow key={l.product_id}><TableCell><div className="font-medium">{l.name}</div><div className="text-xs text-muted-foreground">{l.sku} · {label(l.price_source)} price</div></TableCell><TableCell className="text-end tabular-nums">{l.quantity}</TableCell><TableCell className="text-end tabular-nums">{money(l.unit_price, o.currency)}</TableCell><TableCell className="text-end tabular-nums">{money(l.line_total, o.currency)}</TableCell></TableRow>
                ))}
                <TableRow><TableCell colSpan={3} className="text-end font-medium">Total</TableCell><TableCell className="text-end font-semibold tabular-nums">{money(o.total, o.currency)}</TableCell></TableRow>
              </TableBody>
            </Table>
          </CardContent>
        </Card>
        <div className="flex flex-col gap-6">
          <Card>
            <CardHeader><CardTitle>Delivery & ERP</CardTitle></CardHeader>
            <CardContent className="flex flex-col gap-2 text-sm">
              <address className="not-italic">{[addr.company, addr.street, [addr.postal_code, addr.city].filter(Boolean).join(" "), addr.country].filter(Boolean).map((l, i) => <div key={i}>{l}</div>)}</address>
              <div className="pt-2 text-muted-foreground">ERP reference: <span className="text-foreground">{o.erp_reference ?? "not assigned yet"}</span></div>
              {o.quote_id && <Link className="text-primary underline" href={`/quotes/${o.quote_id}`}>Originating quotation</Link>}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Timeline</CardTitle></CardHeader>
            <CardContent>
              <ol className="flex flex-col gap-3 border-s ps-4 text-sm">
                {o.events.map((e, i) => (<li key={i}><div className="font-medium">{label(e.event_type.replace(/\./g, "_"))}</div><div className="text-xs text-muted-foreground">{dateTime(e.created_at)}{e.detail ? ` · ${e.detail}` : ""}</div></li>))}
              </ol>
            </CardContent>
          </Card>
        </div>
      </div>
      <Dialog open={confirm} onOpenChange={setConfirm}>
        <DialogContent>
          <DialogHeader><DialogTitle>Cancel {o.number}?</DialogTitle><DialogDescription>Reserved stock is released and the ERP is notified. This cannot be undone.</DialogDescription></DialogHeader>
          <DialogFooter><Button variant="outline" onClick={() => setConfirm(false)}>Keep order</Button><Button variant="destructive" disabled={cancel.isPending} onClick={() => cancel.mutate()}>{cancel.isPending && <LoaderCircleIcon className="animate-spin" />}Cancel order</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}
