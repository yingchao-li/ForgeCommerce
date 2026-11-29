"use client"

import { useQuery } from "@tanstack/react-query"
import { ColumnsIcon } from "lucide-react"
import Link from "next/link"
import { useParams } from "next/navigation"

import { ErrorState } from "@/components/shared/query-state"
import { ProductArt } from "@/components/shared/product-art"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { AddToCart } from "@/features/catalog/add-to-cart"
import { Availability, PriceSource } from "@/features/catalog/availability"
import { api, ApiError } from "@/lib/api"
import { useCompare } from "@/lib/compare-store"
import { label, money } from "@/lib/format"
import { notify } from "@/lib/notify"
import type { Product } from "@/lib/types"

export function ProductPage() {
  const { id } = useParams<{ id: string }>()
  const compare = useCompare()
  const q = useQuery({ queryKey: ["product", id], queryFn: () => api<Product>(`/catalog/products/${id}`) })
  if (q.isPending) return <Skeleton className="h-96 w-full" />
  if (q.isError) {
    const notFound = q.error instanceof ApiError && q.error.status === 404
    return <ErrorState error={notFound ? new Error("This product does not exist or is no longer listed.") : q.error} onRetry={notFound ? undefined : () => q.refetch()} />
  }
  const p = q.data
  const specs = Object.entries(p.specs)
  return (
    <>
      <nav aria-label="Breadcrumb" className="text-sm text-muted-foreground"><Link href="/catalog" className="hover:text-foreground">Catalog</Link> / {p.category.name}</nav>
      <div className="grid gap-8 lg:grid-cols-2">
        <div className="aspect-[5/4] overflow-hidden rounded-xl border bg-card p-6"><ProductArt imageKey={p.image_key} label={p.name} /></div>
        <div className="flex flex-col gap-4">
          <div>
            <p className="text-sm text-muted-foreground">{p.brand} · {p.sku}</p>
            <h1 className="text-2xl font-semibold tracking-tight">{p.name}</h1>
          </div>
          <p className="text-muted-foreground">{p.description}</p>
          <div className="flex flex-wrap gap-2"><Availability a={p.availability} /><PriceSource p={p} /></div>
          <div>
            <div className="text-3xl font-semibold tabular-nums">{money(p.your_price, p.currency)} <span className="text-sm font-normal text-muted-foreground">per {p.unit} · your price at qty 1</span></div>
            {p.price_source !== "list" && <div className="text-sm text-muted-foreground">List price <span className="tabular-nums line-through">{money(p.list_price, p.currency)}</span></div>}
          </div>
          <div className="flex flex-wrap items-start gap-3">
            <AddToCart productId={p.id} name={p.name} />
            <Button variant={compare.ids.includes(p.id) ? "secondary" : "outline"} onClick={() => { const r = compare.toggle(p.id); if (r === "full") notify.error(new Error("You can compare up to 4 products."), "Comparison is full") }}>
              <ColumnsIcon />{compare.ids.includes(p.id) ? "Remove from comparison" : "Add to comparison"}
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">Lead time {p.availability.lead_time_days} days when out of stock. Final prices and stock are confirmed by the server at checkout.</p>
        </div>
      </div>
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Specifications</CardTitle></CardHeader>
          <CardContent>
            {specs.length === 0 ? <p className="text-sm text-muted-foreground">No specifications on file.</p> : (
              <Table aria-label="Specifications">
                <TableBody>{specs.map(([k, v]) => <TableRow key={k}><TableHead scope="row" className="w-1/2 font-normal text-muted-foreground">{label(k)}</TableHead><TableCell>{String(v)}</TableCell></TableRow>)}</TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Your price by quantity</CardTitle></CardHeader>
          <CardContent>
            <Table aria-label="Price tiers">
              <TableHeader><TableRow><TableHead>Quantity</TableHead><TableHead className="text-end">Unit price</TableHead></TableRow></TableHeader>
              <TableBody>
                {p.price_tiers.map((t, i) => {
                  const next = p.price_tiers[i + 1]
                  return <TableRow key={t.min_qty}><TableCell>{t.min_qty}{next ? `–${next.min_qty - 1}` : "+"}</TableCell><TableCell className="text-end tabular-nums">{money(t.unit_price, p.currency)}</TableCell></TableRow>
                })}
              </TableBody>
            </Table>
            <p className="mt-3 text-xs text-muted-foreground">These tiers combine list volume prices with your company&apos;s contract, and are only visible to your company.</p>
          </CardContent>
        </Card>
      </div>
    </>
  )
}
