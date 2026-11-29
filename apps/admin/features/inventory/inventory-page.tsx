"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { BoxesIcon, LoaderCircleIcon } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Checkbox } from "@/components/ui/checkbox"
import { ServerTable } from "@/features/common/server-table"
import { useListParams } from "@/features/common/use-list-params"
import type { DataColumn } from "@/kit/data-table/data-table"
import { EmptyState, ErrorState } from "@/kit/ui-patterns/query-state"
import { PageHeader } from "@/kit/ui-patterns/page-header"
import { StatusBadge } from "@/kit/ui-patterns/status-badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import { dateTime, label, num } from "@/lib/format"
import { notify } from "@/lib/notify"
import type { Page, Reservation, StockRow } from "@/lib/types"

const schema = z.object({
  delta: z.coerce.number({ message: "Enter a whole number" }).int("Enter a whole number").refine((n) => n !== 0, "Cannot be zero"),
  reason: z.string().trim().min(3, "Give a short reason (3+ characters)").max(200),
})
type Values = z.input<typeof schema>

function AdjustDialog({ row, onClose }: { row: StockRow | null; onClose: () => void }) {
  const qc = useQueryClient()
  const form = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { delta: 0, reason: "" } })
  const m = useMutation({
    mutationFn: (v: z.output<typeof schema>) => api<StockRow>(`/admin/inventory/${row!.product_id}/adjust`, { method: "POST", body: v }),
    onSuccess: (r) => {
      notify.success(`Stock adjusted for ${r.sku}`, `On hand is now ${num(r.on_hand)}, available ${num(r.available)}.`)
      qc.invalidateQueries({ queryKey: ["inventory"] })
      qc.invalidateQueries({ queryKey: ["kpis"] })
      form.reset()
      onClose()
    },
    onError: (e) => notify.error(e, "Adjustment rejected"),
  })
  const e = form.formState.errors
  return (
    <Dialog open={!!row} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Adjust stock · {row?.sku}</DialogTitle>
          <DialogDescription>{row ? `${row.name}. On hand ${num(row.on_hand)}, reserved ${num(row.reserved)}.` : ""}</DialogDescription>
        </DialogHeader>
        <form id="adjust-form" onSubmit={form.handleSubmit((v) => m.mutate(schema.parse(v)))} noValidate>
          <FieldGroup>
            <Field data-invalid={!!e.delta}>
              <FieldLabel htmlFor="delta">Change (+ receipt, − write-off)</FieldLabel>
              <Input id="delta" type="number" aria-invalid={!!e.delta} {...form.register("delta")} />
              <FieldDescription>The API refuses any change that would drop on-hand below reserved units.</FieldDescription>
              <FieldError errors={[e.delta]} />
            </Field>
            <Field data-invalid={!!e.reason}>
              <FieldLabel htmlFor="reason">Reason</FieldLabel>
              <Input id="reason" aria-invalid={!!e.reason} {...form.register("reason")} />
              <FieldError errors={[e.reason]} />
            </Field>
          </FieldGroup>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="adjust-form" disabled={m.isPending}>
            {m.isPending && <LoaderCircleIcon className="animate-spin" data-icon="inline-start" />}
            Apply adjustment
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function Reservations() {
  const q = useQuery({ queryKey: ["reservations"], queryFn: () => api<Reservation[]>("/admin/inventory/reservations"), refetchInterval: 15_000 })
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  if (q.isPending) return <Skeleton className="h-48 w-full" />
  if (q.data.length === 0) return <EmptyState icon={BoxesIcon} title="No reservations" description="Reservations appear when customers check out." />
  return (
    <div className="rounded-xl border bg-card">
      <Table aria-label="Stock reservations">
        <TableHeader>
          <TableRow>
            <TableHead>SKU</TableHead>
            <TableHead>Customer</TableHead>
            <TableHead className="text-end">Qty</TableHead>
            <TableHead>Status</TableHead>
            <TableHead>Created</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {q.data.map((r) => (
            <TableRow key={r.id}>
              <TableCell className="font-medium">{r.sku}</TableCell>
              <TableCell>{r.company}</TableCell>
              <TableCell className="text-end tabular-nums">{r.quantity}</TableCell>
              <TableCell><StatusBadge tone={r.status === "active" ? "warning" : r.status === "confirmed" ? "success" : "muted"}>{label(r.status)}</StatusBadge></TableCell>
              <TableCell>{dateTime(r.created_at)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

export function InventoryPage() {
  const { params, set } = useListParams(["low"])
  const [adjust, setAdjust] = useState<StockRow | null>(null)
  const low = params.low === "1"
  const q = useQuery({
    queryKey: ["inventory", params.q, low, params.page, params.size],
    queryFn: () => api<Page<StockRow>>("/admin/inventory", { query: { q: params.q as string, low_stock: low, page: params.page as number, page_size: params.size as number } }),
    placeholderData: (prev) => prev,
  })
  const columns: DataColumn<StockRow>[] = [
    { id: "sku", header: "SKU", cell: (r) => <span className="font-medium">{r.sku}</span> },
    { id: "name", header: "Product", cell: (r) => r.name },
    { id: "onhand", header: "On hand", className: "text-end", cell: (r) => <span className="tabular-nums">{num(r.on_hand)}</span> },
    { id: "reserved", header: "Reserved", className: "text-end", cell: (r) => <span className="tabular-nums">{num(r.reserved)}</span> },
    { id: "available", header: "Available", className: "text-end", cell: (r) => <span className="tabular-nums">{num(r.available)}</span> },
    { id: "reorder", header: "Reorder at", className: "text-end", cell: (r) => <span className="tabular-nums">{num(r.reorder_level)}</span> },
    { id: "state", header: "State", cell: (r) => (r.available <= 0 ? <StatusBadge tone="danger">Out of stock</StatusBadge> : r.low_stock ? <StatusBadge tone="warning">Low stock</StatusBadge> : <StatusBadge tone="success">In stock</StatusBadge>) },
    { id: "act", header: "", className: "w-28 text-end", cell: (r) => <Button size="sm" variant="outline" onClick={() => setAdjust(r)} aria-label={`Adjust stock for ${r.sku}`}>Adjust</Button> },
  ]
  return (
    <>
      <PageHeader title="Inventory" description="Stock on hand, reserved and available. Reservations are made atomically on checkout." />
      <Tabs defaultValue="stock">
        <TabsList>
          <TabsTrigger value="stock">Stock levels</TabsTrigger>
          <TabsTrigger value="reservations">Reservations</TabsTrigger>
        </TabsList>
        <TabsContent value="stock" className="mt-3">
          <ServerTable
            label="Inventory"
            columns={columns}
            getRowId={(r) => r.product_id}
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
            searchPlaceholder="SKU or name"
            filters={
              <label className="flex items-center gap-2 text-sm">
                <Checkbox checked={low} onCheckedChange={(v) => set({ low: v ? "1" : null, page: 1 })} aria-label="Low stock only" />
                Low stock only
              </label>
            }
            empty={<EmptyState icon={BoxesIcon} title="No stock rows" description="Nothing matches the current filter." />}
          />
        </TabsContent>
        <TabsContent value="reservations" className="mt-3">
          <Reservations />
        </TabsContent>
      </Tabs>
      <AdjustDialog row={adjust} onClose={() => setAdjust(null)} />
    </>
  )
}
