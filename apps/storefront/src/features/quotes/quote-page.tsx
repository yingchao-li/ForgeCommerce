"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { CheckIcon, LoaderCircleIcon, PlayIcon, SendIcon, ShoppingCartIcon, XIcon } from "lucide-react"
import Link from "next/link"
import { useParams, useRouter } from "next/navigation"
import { useRef, useState } from "react"
import { useForm } from "react-hook-form"
import { z } from "zod"

import { ErrorState } from "@/components/shared/query-state"
import { Field } from "@/components/shared/field"
import { PageHeader } from "@/components/shared/page-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import { AddressFields, orderFormSchema, toOrderBody, type OrderFormValues } from "@/features/cart/address-fields"
import { api, ApiError } from "@/lib/api"
import { useMe } from "@/lib/auth"
import { date, dateTime, label, money } from "@/lib/format"
import { notify } from "@/lib/notify"
import { QUOTE_TONE } from "@/lib/status"
import type { OrderDetail, QuoteDetail } from "@/lib/types"

const rejectSchema = z.object({ reason: z.string().trim().min(3, "Give a reason of at least 3 characters").max(1000) })
type RejectValues = z.infer<typeof rejectSchema>

function ConvertDialog({ quote, open, onClose }: { quote: QuoteDetail; open: boolean; onClose: () => void }) {
  const me = useMe()
  const router = useRouter()
  const qc = useQueryClient()
  const key = useRef(crypto.randomUUID())
  const form = useForm<OrderFormValues>({ resolver: zodResolver(orderFormSchema), defaultValues: { po_reference: "", company: me.company.name, street: "", postal_code: "", city: "", country: me.company.country } })
  const m = useMutation({
    mutationFn: (v: OrderFormValues) => api<OrderDetail>(`/quotes/${quote.id}/convert`, { method: "POST", body: toOrderBody(orderFormSchema.parse(v)), headers: { "Idempotency-Key": key.current } }),
    onSuccess: (order) => { notify.success(`Order ${order.number} placed`, "Created from the approved quote at the frozen prices."); qc.invalidateQueries(); router.push(`/orders/${order.id}`) },
    onError: (e) => notify.error(e, e instanceof ApiError && e.code === "INSUFFICIENT_STOCK" ? "Not enough stock" : "Could not convert the quote"),
  })
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
        <DialogHeader><DialogTitle>Convert to order</DialogTitle><DialogDescription>Creates an order at the approved prices and reserves stock. Safe to retry: converting twice returns the same order.</DialogDescription></DialogHeader>
        <form id="convert-form" noValidate onSubmit={form.handleSubmit((v) => m.mutate(v))}><AddressFields register={form.register} errors={form.formState.errors} prefix="cv-" /></form>
        <DialogFooter><Button variant="outline" onClick={onClose}>Cancel</Button><Button type="submit" form="convert-form" disabled={m.isPending}>{m.isPending && <LoaderCircleIcon className="animate-spin" />}Place order</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function RejectDialog({ quote, open, onClose }: { quote: QuoteDetail; open: boolean; onClose: () => void }) {
  const qc = useQueryClient()
  const form = useForm<RejectValues>({ resolver: zodResolver(rejectSchema), defaultValues: { reason: "" } })
  const m = useMutation({
    mutationFn: (v: RejectValues) => api<QuoteDetail>(`/quotes/${quote.id}/reject`, { method: "POST", body: v }),
    onSuccess: () => { notify.success("Quotation rejected"); qc.invalidateQueries(); onClose() },
    onError: (e) => notify.error(e, "Could not reject"),
  })
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>Reject {quote.number}</DialogTitle><DialogDescription>The author sees your reason in the audit trail.</DialogDescription></DialogHeader>
        <form id="reject-form" noValidate onSubmit={form.handleSubmit((v) => m.mutate(v))}>
          <Field id="reason" label="Reason" error={form.formState.errors.reason?.message}>
            <Textarea id="reason" aria-invalid={!!form.formState.errors.reason} aria-describedby={form.formState.errors.reason ? "reason-error" : undefined} {...form.register("reason")} />
          </Field>
        </form>
        <DialogFooter><Button variant="outline" onClick={onClose}>Cancel</Button><Button type="submit" form="reject-form" variant="destructive" disabled={m.isPending}>{m.isPending && <LoaderCircleIcon className="animate-spin" />}Reject</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export function QuotePage() {
  const { id } = useParams<{ id: string }>()
  const qc = useQueryClient()
  const [dialog, setDialog] = useState<"reject" | "convert" | null>(null)
  const [comment, setComment] = useState("")
  const q = useQuery({ queryKey: ["quote", id], queryFn: () => api<QuoteDetail>(`/quotes/${id}`) })
  const act = useMutation({
    mutationFn: (a: { path: string; body?: unknown; ok: string }) => api<QuoteDetail>(`/quotes/${id}/${a.path}`, { method: "POST", body: a.body }),
    onSuccess: (_d, a) => { notify.success(a.ok); qc.invalidateQueries() },
    onError: (e) => notify.error(e, "Action failed"),
  })
  if (q.isPending) return <Skeleton className="h-96 w-full" />
  if (q.isError) return <ErrorState error={q.error instanceof ApiError && q.error.status === 404 ? new Error("This quotation does not exist, or it belongs to another company.") : q.error} onRetry={() => q.refetch()} />
  const x = q.data
  const can = (a: string) => x.allowed_actions.includes(a)
  return (
    <>
      <nav aria-label="Breadcrumb" className="text-sm text-muted-foreground"><Link href="/quotes" className="hover:text-foreground">RFQs</Link> / {x.number}</nav>
      <PageHeader title={x.number} description={`${x.title || "Untitled request"} · requested by ${x.created_by_name}`} actions={<StatusBadge tone={QUOTE_TONE[x.status] ?? "neutral"}>{label(x.status)}</StatusBadge>} />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex flex-col gap-6">
          <Card>
            <CardHeader><CardTitle>Lines</CardTitle><CardDescription>Prices were frozen when the RFQ was created and do not change.</CardDescription></CardHeader>
            <CardContent className="overflow-x-auto">
              <Table aria-label="Quote lines">
                <TableHeader><TableRow><TableHead>Item</TableHead><TableHead className="text-end">Qty</TableHead><TableHead className="text-end">Unit</TableHead><TableHead className="text-end">Total</TableHead></TableRow></TableHeader>
                <TableBody>
                  {x.lines.map((l) => (
                    <TableRow key={l.product_id}><TableCell><div className="font-medium">{l.name}</div><div className="text-xs text-muted-foreground">{l.sku} · {label(l.price_source)} price</div></TableCell><TableCell className="text-end tabular-nums">{l.quantity}</TableCell><TableCell className="text-end tabular-nums">{money(l.unit_price, x.currency)}</TableCell><TableCell className="text-end tabular-nums">{money(l.line_total, x.currency)}</TableCell></TableRow>
                  ))}
                  <TableRow><TableCell colSpan={3} className="text-end font-medium">Total</TableCell><TableCell className="text-end font-semibold tabular-nums">{money(x.total, x.currency)}</TableCell></TableRow>
                </TableBody>
              </Table>
              {x.note && <p className="mt-3 text-sm"><span className="text-muted-foreground">Note: </span>{x.note}</p>}
              {x.rejection_reason && <p role="status" className="mt-3 rounded-md bg-destructive/10 p-3 text-sm text-destructive">Rejected: {x.rejection_reason}</p>}
              {x.valid_until && <p className="mt-3 text-sm text-muted-foreground">Valid until {date(x.valid_until)}</p>}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Audit trail</CardTitle></CardHeader>
            <CardContent>
              <ol className="flex flex-col gap-3 border-s ps-4 text-sm">
                {x.events.map((e, i) => (
                  <li key={i}><div className="font-medium">{e.from_status ? `${label(e.from_status)} → ${label(e.to_status)}` : label(e.to_status)}</div><div className="text-xs text-muted-foreground">{e.actor_name} · {dateTime(e.created_at)}{e.comment ? ` · “${e.comment}”` : ""}</div></li>
                ))}
              </ol>
            </CardContent>
          </Card>
        </div>
        <Card className="self-start">
          <CardHeader><CardTitle>Actions</CardTitle><CardDescription>Only the actions your role and this quote&apos;s state allow.</CardDescription></CardHeader>
          <CardContent className="flex flex-col gap-3">
            {x.allowed_actions.length === 0 && <p className="text-sm text-muted-foreground">No actions available.{x.order_id && <> <Link className="text-primary underline" href={`/orders/${x.order_id}`}>View the order</Link>.</>}</p>}
            {can("submit") && <Button disabled={act.isPending} onClick={() => act.mutate({ path: "submit", ok: "Submitted for approval" })}><SendIcon />Submit for approval</Button>}
            {can("start_review") && <Button disabled={act.isPending} onClick={() => act.mutate({ path: "start-review", ok: "Review started" })}><PlayIcon />Start review</Button>}
            {can("approve") && (
              <>
                <Field id="approve-comment" label="Comment (optional)"><Input id="approve-comment" maxLength={1000} value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
                <Button disabled={act.isPending} onClick={() => act.mutate({ path: "approve", body: { comment: comment.trim() || null }, ok: "Quotation approved" })}><CheckIcon />Approve</Button>
              </>
            )}
            {can("reject") && <Button variant="outline" disabled={act.isPending} onClick={() => setDialog("reject")}><XIcon />Reject…</Button>}
            {can("convert") && <Button disabled={act.isPending} onClick={() => setDialog("convert")}><ShoppingCartIcon />Convert to order…</Button>}
          </CardContent>
        </Card>
      </div>
      {dialog === "reject" && <RejectDialog quote={x} open onClose={() => setDialog(null)} />}
      {dialog === "convert" && <ConvertDialog quote={x} open onClose={() => setDialog(null)} />}
    </>
  )
}
