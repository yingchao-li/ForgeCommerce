"use client"

import { useQuery } from "@tanstack/react-query"
import { ChevronLeftIcon, ChevronRightIcon, ColumnsIcon, SearchIcon, SearchXIcon } from "lucide-react"
import Link from "next/link"
import { parseAsBoolean, parseAsInteger, parseAsString, useQueryStates } from "nuqs"
import { useEffect, useState } from "react"

import { EmptyState, ErrorState } from "@/components/shared/query-state"
import { NativeSelect } from "@/components/shared/native-select"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { ProductArt } from "@/components/shared/product-art"
import { AddToCart } from "@/features/catalog/add-to-cart"
import { Availability, PriceSource } from "@/features/catalog/availability"
import { api } from "@/lib/api"
import { useCompare } from "@/lib/compare-store"
import { money, num } from "@/lib/format"
import { notify } from "@/lib/notify"
import type { Category, Page, Product } from "@/lib/types"

const SORTS = [
  { value: "relevance", label: "Relevance" },
  { value: "name", label: "Name A–Z" },
  { value: "price_asc", label: "List price: low to high" },
  { value: "price_desc", label: "List price: high to low" },
  { value: "newest", label: "Newest" },
]

function ProductCard({ p }: { p: Product }) {
  const compare = useCompare()
  const selected = compare.ids.includes(p.id)
  return (
    <Card className="flex h-full flex-col gap-3 p-4">
      <Link href={`/catalog/${p.id}`} className="block aspect-[5/4] overflow-hidden rounded-lg focus-visible:outline-2 focus-visible:outline-ring" aria-label={`${p.name}, details`}>
        <ProductArt imageKey={p.image_key} />
      </Link>
      <div className="flex flex-1 flex-col gap-1">
        <div className="text-xs text-muted-foreground">{p.brand} · {p.sku}</div>
        <Link href={`/catalog/${p.id}`} className="font-medium leading-snug hover:text-primary">{p.name}</Link>
        <div className="mt-1 flex flex-wrap gap-1.5"><Availability a={p.availability} /></div>
      </div>
      <div>
        <div className="flex items-baseline gap-2">
          <span className="text-lg font-semibold tabular-nums" aria-label={`Your price ${money(p.your_price, p.currency)}`}>{money(p.your_price, p.currency)}</span>
          {p.price_source !== "list" && <span className="text-xs text-muted-foreground line-through tabular-nums">{money(p.list_price, p.currency)}</span>}
        </div>
        <div className="mt-1"><PriceSource p={p} /></div>
      </div>
      <div className="flex items-center justify-between gap-2">
        <AddToCart productId={p.id} name={p.name} compact />
        <label className="flex items-center gap-1.5 text-xs">
          <input
            type="checkbox"
            className="size-4 accent-[#2563EB]"
            checked={selected}
            aria-label={`Compare ${p.name}`}
            onChange={() => {
              const r = compare.toggle(p.id)
              if (r === "full") notify.error(new Error("You can compare up to 4 products. Remove one first."), "Comparison is full")
            }}
          />
          Compare
        </label>
      </div>
    </Card>
  )
}

export function CatalogPage() {
  const [params, setParams] = useQueryStates({
    q: parseAsString.withDefault(""),
    category: parseAsString.withDefault(""),
    brand: parseAsString.withDefault(""),
    in_stock: parseAsBoolean.withDefault(false),
    min: parseAsString.withDefault(""),
    max: parseAsString.withDefault(""),
    sort: parseAsString.withDefault("relevance"),
    page: parseAsInteger.withDefault(1),
  }, { history: "replace" })
  const [text, setText] = useState(params.q)
  useEffect(() => {
    if (text === params.q) return
    const t = setTimeout(() => setParams({ q: text || null, page: 1 }), 300)
    return () => clearTimeout(t)
  }, [text, params.q, setParams])

  const cats = useQuery({ queryKey: ["categories"], queryFn: () => api<Category[]>("/catalog/categories"), staleTime: 300_000 })
  const brands = useQuery({ queryKey: ["brands"], queryFn: () => api<string[]>("/catalog/brands"), staleTime: 300_000 })
  const priceOk = (v: string) => v === "" || /^\d+(\.\d{1,2})?$/.test(v)
  const filtersValid = priceOk(params.min) && priceOk(params.max)
  const q = useQuery({
    queryKey: ["products", params],
    enabled: filtersValid,
    placeholderData: (prev) => prev,
    queryFn: () => api<Page<Product>>("/catalog/products", { query: { q: params.q, category: params.category, brand: params.brand, in_stock: params.in_stock || undefined, min_price: params.min, max_price: params.max, sort: params.sort, page: params.page, page_size: 12 } }),
  })
  const parents = (cats.data ?? []).filter((c) => !c.parent_id)
  const pageCount = q.data ? Math.max(1, Math.ceil(q.data.total / q.data.page_size)) : 1
  return (
    <>
      <PageHeader title="Catalog" description="Prices shown are your company's prices, calculated by the server." actions={<Button variant="outline" asChild><Link href="/compare"><ColumnsIcon />Compare</Link></Button>} />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[16rem_minmax(0,1fr)]">
        <aside aria-label="Filters" className="flex flex-col gap-4 rounded-xl border bg-card p-4 lg:sticky lg:top-20 lg:self-start">
          <div className="relative">
            <SearchIcon className="pointer-events-none absolute start-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input aria-label="Search the catalog" className="ps-8" placeholder="Name, SKU or brand" value={text} onChange={(e) => setText(e.target.value)} />
          </div>
          <label className="flex flex-col gap-1.5 text-sm font-medium">Category
            <NativeSelect value={params.category} onChange={(e) => setParams({ category: e.target.value || null, page: 1 })}>
              <option value="">All categories</option>
              {parents.map((p) => (
                <optgroup key={p.id} label={p.name}>
                  <option value={p.slug}>All {p.name}</option>
                  {(cats.data ?? []).filter((c) => c.parent_id === p.id).map((c) => <option key={c.id} value={c.slug}>{c.name}</option>)}
                </optgroup>
              ))}
            </NativeSelect>
          </label>
          <label className="flex flex-col gap-1.5 text-sm font-medium">Brand
            <NativeSelect value={params.brand} onChange={(e) => setParams({ brand: e.target.value || null, page: 1 })}>
              <option value="">All brands</option>
              {(brands.data ?? []).map((b) => <option key={b} value={b}>{b}</option>)}
            </NativeSelect>
          </label>
          <fieldset className="flex flex-col gap-1.5">
            <legend className="mb-1 text-sm font-medium">List price (EUR)</legend>
            <div className="flex gap-2">
              <Input aria-label="Minimum list price" inputMode="decimal" placeholder="Min" aria-invalid={!priceOk(params.min)} value={params.min} onChange={(e) => setParams({ min: e.target.value || null, page: 1 })} />
              <Input aria-label="Maximum list price" inputMode="decimal" placeholder="Max" aria-invalid={!priceOk(params.max)} value={params.max} onChange={(e) => setParams({ max: e.target.value || null, page: 1 })} />
            </div>
            {!filtersValid && <p role="alert" className="text-xs text-destructive">Enter a price like 120 or 120.50</p>}
          </fieldset>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="size-4 accent-[#2563EB]" checked={params.in_stock} onChange={(e) => setParams({ in_stock: e.target.checked || null, page: 1 })} />In stock only</label>
          <label className="flex flex-col gap-1.5 text-sm font-medium">Sort by
            <NativeSelect value={params.sort} onChange={(e) => setParams({ sort: e.target.value, page: 1 })}>
              {SORTS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
            </NativeSelect>
          </label>
          <Button variant="ghost" size="sm" onClick={() => { setText(""); setParams({ q: null, category: null, brand: null, in_stock: null, min: null, max: null, sort: null, page: null }) }}>Clear filters</Button>
        </aside>
        <section aria-label="Results" aria-live="polite" className="flex flex-col gap-4">
          {q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : q.isPending ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-80" />)}</div>
          ) : q.data.items.length === 0 ? (
            <EmptyState icon={SearchXIcon} title="No products match" description="Try removing a filter or searching for a different term." />
          ) : (
            <>
              <p className="text-sm text-muted-foreground">{num(q.data.total)} products</p>
              <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{q.data.items.map((p) => <li key={p.id}><ProductCard p={p} /></li>)}</ul>
              <nav aria-label="Pagination" className="flex items-center justify-between text-sm">
                <Button variant="outline" size="sm" disabled={params.page <= 1} onClick={() => setParams({ page: params.page - 1 })}><ChevronLeftIcon />Previous</Button>
                <span className="tabular-nums text-muted-foreground">Page {params.page} of {pageCount}</span>
                <Button variant="outline" size="sm" disabled={params.page >= pageCount} onClick={() => setParams({ page: params.page + 1 })}>Next<ChevronRightIcon /></Button>
              </nav>
            </>
          )}
        </section>
      </div>
    </>
  )
}
