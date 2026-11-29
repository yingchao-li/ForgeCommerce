"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { AlertTriangleIcon, FileTextIcon, LoaderCircleIcon, MinusIcon, PlusIcon, ShoppingCartIcon, Trash2Icon } from "lucide-react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useRef, useState } from "react"
import { useForm } from "react-hook-form"

import { EmptyState, ErrorState } from "@/components/shared/query-state"
import { PageHeader } from "@/components/shared/page-header"
import { ProductArt } from "@/components/shared/product-art"
import { Field } from "@/components/shared/field"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { AddressFields, orderFormSchema, toOrderBody, type OrderFormValues } from "@/features/cart/address-fields"
import { PriceSource } from "@/features/catalog/availability"
import { api, ApiError } from "@/lib/api"
import { useMe } from "@/lib/auth"
import { useCart, useRemoveCartItem, useSetCartItem } from "@/lib/cart"
import { money } from "@/lib/format"
import { notify } from "@/lib/notify"
import type { CartLine, OrderDetail, QuoteDetail } from "@/lib/types"

function QtyStepper({ line }: { line: CartLine }) {
  const set = useSetCartItem()
  const [draft, setDraft] = useState<string | null>(null)
  const shown = draft ?? String(line.quantity)
  const commit = () => {
    const n = Number(shown)
    setDraft(null)
    if (Number.isInteger(n) && n >= 1 && n <= 100000 && n !== line.quantity) set.mutate({ product_id: line.product_id, quantity: n })
  }
  return (
    <div className="flex items-center gap-1">
      <Button variant="outline" size="icon" className="size-8" aria-label={`Decrease ${line.name}`} disabled={line.quantity <= 1 || set.isPending} onClick={() => set.mutate({ product_id: line.product_id, quantity: line.quantity - 1 })}><MinusIcon /></Button>
      <Input aria-label={`Quantity of ${line.name}`} inputMode="numeric" className="h-8 w-16 text-center" value={shown} onChange={(e) => setDraft(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />
      <Button variant="outline" size="icon" className="size-8" aria-label={`Increase ${line.name}`} disabled={set.isPending} onClick={() => set.mutate({ product_id: line.product_id, quantity: line.quantity + 1 })}><PlusIcon /></Button>
    </div>
  )
}

export function CartPage() {
  const me = useMe()
  const router = useRouter()
  const qc = useQueryClient()
  const cart = useCart()
  const remove = useRemoveCartItem()
  const [rfqTitle, setRfqTitle] = useState("")
  // One idempotency key per checkout attempt: reused on retries after a network failure, renewed after success.
  const idemKey = useRef<string>(crypto.randomUUID())
  const form = useForm<OrderFormValues>({ resolver: zodResolver(orderFormSchema), defaultValues: { po_reference: "", company: me.company.name, street: "", postal_code: "", city: "", country: me.company.country } })

  const place = useMutation({
    mutationFn: (v: OrderFormValues) => api<OrderDetail>("/cart/checkout", { method: "POST", body: toOrderBody(orderFormSchema.parse(v)), headers: { "Idempotency-Key": idemKey.current } }),
    onSuccess: (order) => {
      idemKey.current = crypto.randomUUID()
      notify.success(`Order ${order.number} placed`, "Stock is reserved and the ERP hand-off is queued.")
      qc.invalidateQueries()
      router.push(`/orders/${order.id}`)
    },
    onError: (e) => {
      notify.error(e, e instanceof ApiError && e.code === "INSUFFICIENT_STOCK" ? "Not enough stock" : "Order could not be placed")
      qc.invalidateQueries({ queryKey: ["cart"] })
    },
  })
  const rfq = useMutation({
    mutationFn: () => api<QuoteDetail>("/cart/request-quote", { method: "POST", query: { title: rfqTitle.trim() || "Request for quotation" } }),
    onSuccess: (quote) => {
      notify.success(`${quote.number} created`, "Review it, then submit it for approval.")
      qc.invalidateQueries()
      router.push(`/quotes/${quote.id}`)
    },
    onError: (e) => notify.error(e, "Could not create the quotation request"),
  })

  if (cart.isError) return <ErrorState error={cart.error} onRetry={() => cart.refetch()} />
  if (cart.isPending) return <Skeleton className="h-96 w-full" />
  const c = cart.data
  if (c.lines.length === 0) return (<><PageHeader title="Cart" /><EmptyState icon={ShoppingCartIcon} title="Your cart is empty" description="Add products from the catalog. Prices update with your contract and volume tiers." actionLabel="Browse the catalog" actionHref="/catalog" /></>)
  const blocked = c.lines.some((l) => !l.in_stock)
  const e = form.formState.errors
  return (
    <>
      <PageHeader title="Cart" description={`${c.item_count} items · prices are calculated by the server`} actions={<Button variant="ghost" onClick={() => api("/cart", { method: "DELETE" }).then(() => qc.invalidateQueries({ queryKey: ["cart"] }))}>Clear cart</Button>} />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <ul className="flex flex-col gap-3" aria-label="Cart items">
          {c.lines.map((l) => (
            <li key={l.product_id}>
              <Card className="flex-row items-center gap-4 p-4">
                <div className="hidden size-20 shrink-0 sm:block"><ProductArt imageKey={l.image_key} /></div>
                <div className="flex min-w-0 flex-1 flex-col gap-1">
                  <Link href={`/catalog/${l.product_id}`} className="truncate font-medium hover:text-primary">{l.name}</Link>
                  <span className="text-xs text-muted-foreground">{l.sku}</span>
                  <div className="flex flex-wrap items-center gap-2"><PriceSource p={{ price_source: l.price_source as "list", contract_name: l.contract_name }} /><span className="text-xs tabular-nums text-muted-foreground">{money(l.unit_price, c.currency)} each</span></div>
                  {!l.in_stock && <p role="alert" className="flex items-center gap-1 text-xs text-destructive"><AlertTriangleIcon className="size-3.5" aria-hidden />Only {l.available} available. Reduce the quantity to order.</p>}
                </div>
                <QtyStepper line={l} />
                <div className="w-24 text-end font-medium tabular-nums">{money(l.line_total, c.currency)}</div>
                <Button variant="ghost" size="icon" aria-label={`Remove ${l.name}`} onClick={() => remove.mutate(l.product_id)}><Trash2Icon /></Button>
              </Card>
            </li>
          ))}
        </ul>
        <div className="flex flex-col gap-4 lg:sticky lg:top-20 lg:self-start">
          <Card>
            <CardHeader><CardTitle>Total</CardTitle><CardDescription>Excl. VAT and shipping (not modelled in this demo)</CardDescription></CardHeader>
            <CardContent className="text-3xl font-semibold tabular-nums">{money(c.total, c.currency)}</CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Place a purchase order</CardTitle><CardDescription>No payment is taken. The order is handed to the ERP.</CardDescription></CardHeader>
            <CardContent>
              <form id="checkout" noValidate onSubmit={form.handleSubmit((v) => place.mutate(v))} className="flex flex-col gap-4">
                <AddressFields register={form.register} errors={e} />
                {blocked && <p role="alert" className="text-sm text-destructive">Resolve the stock warnings above first.</p>}
                <Button type="submit" size="lg" disabled={place.isPending || blocked}>{place.isPending && <LoaderCircleIcon className="animate-spin" />}Place order · {money(c.total, c.currency)}</Button>
              </form>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Or request a quotation</CardTitle><CardDescription>Prices are frozen into a draft RFQ for approval.</CardDescription></CardHeader>
            <CardContent className="flex flex-col gap-3">
              <Field id="rfq-title" label="Title (optional)"><Input id="rfq-title" maxLength={200} value={rfqTitle} onChange={(ev) => setRfqTitle(ev.target.value)} placeholder="e.g. Line 3 drive replacement" /></Field>
              <Button variant="outline" disabled={rfq.isPending} onClick={() => rfq.mutate()}>{rfq.isPending ? <LoaderCircleIcon className="animate-spin" /> : <FileTextIcon />}Create RFQ from cart</Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  )
}
