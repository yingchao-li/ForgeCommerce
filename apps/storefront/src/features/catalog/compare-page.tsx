"use client"

import { useQuery } from "@tanstack/react-query"
import { ColumnsIcon, XIcon } from "lucide-react"
import Link from "next/link"

import { EmptyState, ErrorState } from "@/components/shared/query-state"
import { PageHeader } from "@/components/shared/page-header"
import { ProductArt } from "@/components/shared/product-art"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { AddToCart } from "@/features/catalog/add-to-cart"
import { Availability, PriceSource } from "@/features/catalog/availability"
import { api } from "@/lib/api"
import { useCompare } from "@/lib/compare-store"
import { label, money } from "@/lib/format"
import type { Product } from "@/lib/types"

export function ComparePage() {
  const { ids, remove, clear } = useCompare()
  const q = useQuery({
    queryKey: ["compare", ids],
    enabled: ids.length >= 2,
    queryFn: () => api<Product[]>("/catalog/compare", { query: { ids: ids.join(",") } }),
  })
  if (ids.length < 2) {
    return (
      <>
        <PageHeader title="Compare products" />
        <EmptyState icon={ColumnsIcon} title={ids.length === 0 ? "Nothing to compare yet" : "Pick one more product"} description="Select 2 to 4 products in the catalog using the Compare checkbox. Specifications line up side by side." actionLabel="Go to the catalog" actionHref="/catalog" />
      </>
    )
  }
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  if (q.isPending) return <Skeleton className="h-96 w-full" />
  const products = ids.map((id) => q.data.find((p) => p.id === id)).filter((p): p is Product => !!p)
  const specKeys = Array.from(new Set(products.flatMap((p) => Object.keys(p.specs))))
  const best = Math.min(...products.map((p) => Number(p.your_price)))
  return (
    <>
      <PageHeader title="Compare products" description="Specifications side by side, with your company's prices." actions={<Button variant="outline" onClick={clear}>Clear comparison</Button>} />
      <div className="overflow-x-auto rounded-xl border bg-card">
        <table className="w-full min-w-[40rem] border-collapse text-sm">
          <caption className="sr-only">Product comparison</caption>
          <thead>
            <tr>
              <th scope="col" className="w-40 p-3 text-start font-medium text-muted-foreground">Product</th>
              {products.map((p) => (
                <th key={p.id} scope="col" className="min-w-52 border-s p-3 text-start align-top">
                  <div className="relative">
                    <Button variant="ghost" size="icon" className="absolute -end-2 -top-2 size-7" aria-label={`Remove ${p.name} from comparison`} onClick={() => remove(p.id)}><XIcon /></Button>
                    <div className="mb-2 aspect-[5/3] w-32"><ProductArt imageKey={p.image_key} /></div>
                    <Link href={`/catalog/${p.id}`} className="font-medium hover:text-primary">{p.name}</Link>
                    <div className="text-xs font-normal text-muted-foreground">{p.brand} · {p.sku}</div>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="[&_td]:border-s [&_td]:border-t [&_td]:p-3 [&_th]:border-t [&_th]:p-3 [&_th]:text-start [&_th]:font-normal [&_th]:text-muted-foreground">
            <tr><th scope="row">Your price</th>{products.map((p) => <td key={p.id}><div className={`text-base font-semibold tabular-nums ${Number(p.your_price) === best ? "text-success" : ""}`}>{money(p.your_price, p.currency)}</div><PriceSource p={p} /></td>)}</tr>
            <tr><th scope="row">List price</th>{products.map((p) => <td key={p.id} className="tabular-nums">{money(p.list_price, p.currency)}</td>)}</tr>
            <tr><th scope="row">Availability</th>{products.map((p) => <td key={p.id}><Availability a={p.availability} /></td>)}</tr>
            <tr><th scope="row">Category</th>{products.map((p) => <td key={p.id}>{p.category.name}</td>)}</tr>
            {specKeys.map((k) => (
              <tr key={k}><th scope="row">{label(k)}</th>{products.map((p) => <td key={p.id}>{p.specs[k] === undefined ? <span className="text-muted-foreground">—</span> : String(p.specs[k])}</td>)}</tr>
            ))}
            <tr><th scope="row">Order</th>{products.map((p) => <td key={p.id}><AddToCart productId={p.id} name={p.name} compact /></td>)}</tr>
          </tbody>
        </table>
      </div>
    </>
  )
}
