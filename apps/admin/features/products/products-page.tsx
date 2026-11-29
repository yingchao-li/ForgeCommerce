"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { LoaderCircleIcon, PackageIcon, PlusIcon } from "lucide-react"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { ServerTable } from "@/features/common/server-table"
import { useListParams } from "@/features/common/use-list-params"
import type { DataColumn } from "@/kit/data-table/data-table"
import { EmptyState } from "@/kit/ui-patterns/query-state"
import { PageHeader } from "@/kit/ui-patterns/page-header"
import { StatusBadge } from "@/kit/ui-patterns/status-badge"
import { api } from "@/lib/api"
import { money } from "@/lib/format"
import { notify } from "@/lib/notify"
import type { Category, Page, ProductRow } from "@/lib/types"

const price = z.string().trim().regex(/^\d{1,10}(\.\d{1,2})?$/, "Enter a price like 129.90")
const createSchema = z.object({
  sku: z.string().trim().min(3, "At least 3 characters").max(40).regex(/^[A-Za-z0-9._-]+$/, "Letters, digits, . _ - only"),
  name: z.string().trim().min(2, "Enter a product name").max(200),
  brand: z.string().trim().min(1, "Enter a brand").max(80),
  category_id: z.string().min(1, "Choose a category"),
  base_price: price,
  lead_time_days: z.coerce.number().int().min(0).max(365),
  initial_stock: z.coerce.number().int().min(0, "Cannot be negative"),
})
type CreateValues = z.input<typeof createSchema>

function CreateDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient()
  const cats = useQuery({ queryKey: ["categories"], queryFn: () => api<Category[]>("/catalog/categories"), enabled: open })
  const form = useForm<CreateValues>({ resolver: zodResolver(createSchema), defaultValues: { sku: "", name: "", brand: "", category_id: "", base_price: "", lead_time_days: 3, initial_stock: 0 } })
  const m = useMutation({
    mutationFn: (v: z.output<typeof createSchema>) => api("/admin/products", { method: "POST", body: v }),
    onSuccess: () => {
      notify.success("Product created")
      qc.invalidateQueries({ queryKey: ["products"] })
      qc.invalidateQueries({ queryKey: ["inventory"] })
      form.reset()
      onOpenChange(false)
    },
    onError: (e) => notify.error(e, "Could not create product"),
  })
  const leaf = (cats.data ?? []).filter((c) => c.parent_id)
  const e = form.formState.errors
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>New product</DialogTitle>
          <DialogDescription>Adds a catalogue item and its inventory record.</DialogDescription>
        </DialogHeader>
        <form id="product-form" onSubmit={form.handleSubmit((v) => m.mutate(createSchema.parse(v)))} noValidate>
          <FieldGroup>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field data-invalid={!!e.sku}>
                <FieldLabel htmlFor="sku">SKU</FieldLabel>
                <Input id="sku" aria-invalid={!!e.sku} {...form.register("sku")} />
                <FieldError errors={[e.sku]} />
              </Field>
              <Field data-invalid={!!e.brand}>
                <FieldLabel htmlFor="brand">Brand</FieldLabel>
                <Input id="brand" aria-invalid={!!e.brand} {...form.register("brand")} />
                <FieldError errors={[e.brand]} />
              </Field>
            </div>
            <Field data-invalid={!!e.name}>
              <FieldLabel htmlFor="pname">Name</FieldLabel>
              <Input id="pname" aria-invalid={!!e.name} {...form.register("name")} />
              <FieldError errors={[e.name]} />
            </Field>
            <Field data-invalid={!!e.category_id}>
              <FieldLabel htmlFor="category">Category</FieldLabel>
              <NativeSelect id="category" aria-invalid={!!e.category_id} {...form.register("category_id")}>
                <NativeSelectOption value="">{cats.isPending ? "Loading…" : "Choose…"}</NativeSelectOption>
                {leaf.map((c) => (
                  <NativeSelectOption key={c.id} value={c.id}>{c.name}</NativeSelectOption>
                ))}
              </NativeSelect>
              <FieldError errors={[e.category_id]} />
            </Field>
            <div className="grid gap-4 sm:grid-cols-3">
              <Field data-invalid={!!e.base_price}>
                <FieldLabel htmlFor="bp">List price (EUR)</FieldLabel>
                <Input id="bp" inputMode="decimal" aria-invalid={!!e.base_price} {...form.register("base_price")} />
                <FieldError errors={[e.base_price]} />
              </Field>
              <Field data-invalid={!!e.lead_time_days}>
                <FieldLabel htmlFor="lt">Lead time (days)</FieldLabel>
                <Input id="lt" type="number" min={0} {...form.register("lead_time_days")} />
                <FieldError errors={[e.lead_time_days]} />
              </Field>
              <Field data-invalid={!!e.initial_stock}>
                <FieldLabel htmlFor="stock">Initial stock</FieldLabel>
                <Input id="stock" type="number" min={0} {...form.register("initial_stock")} />
                <FieldError errors={[e.initial_stock]} />
              </Field>
            </div>
            <FieldDescription>Money is validated here and again on the server; prices are never computed in the browser.</FieldDescription>
          </FieldGroup>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button type="submit" form="product-form" disabled={m.isPending}>
            {m.isPending && <LoaderCircleIcon className="animate-spin" data-icon="inline-start" />}
            Create product
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ActiveSwitch({ p }: { p: ProductRow }) {
  const qc = useQueryClient()
  const m = useMutation({
    mutationFn: (is_active: boolean) => api(`/admin/products/${p.id}`, { method: "PATCH", body: { is_active } }),
    onSuccess: (_d, active) => {
      notify.success(active ? `${p.sku} is visible in the catalogue` : `${p.sku} hidden from the catalogue`)
      qc.invalidateQueries({ queryKey: ["products"] })
    },
    onError: (e) => notify.error(e, "Could not update product"),
  })
  return <Switch checked={p.is_active} disabled={m.isPending} onCheckedChange={(v) => m.mutate(v)} aria-label={`${p.sku} active in catalogue`} />
}

export function ProductsPage() {
  const { params, set } = useListParams()
  const [creating, setCreating] = useState(false)
  const q = useQuery({
    queryKey: ["products", params.q, params.page, params.size],
    queryFn: () => api<Page<ProductRow>>("/admin/products", { query: { q: params.q as string, page: params.page as number, page_size: params.size as number } }),
    placeholderData: (prev) => prev,
  })
  const columns: DataColumn<ProductRow>[] = [
    { id: "sku", header: "SKU", cell: (p) => <span className="font-medium">{p.sku}</span> },
    { id: "name", header: "Product", cell: (p) => p.name },
    { id: "brand", header: "Brand", cell: (p) => p.brand },
    { id: "category", header: "Category", cell: (p) => p.category },
    { id: "price", header: "List price", className: "text-end", cell: (p) => <span className="tabular-nums">{money(p.base_price, p.currency)}</span> },
    { id: "lead", header: "Lead time", className: "text-end", cell: (p) => `${p.lead_time_days} d` },
    { id: "active", header: "Catalogue", cell: (p) => (<div className="flex items-center gap-2"><ActiveSwitch p={p} /><StatusBadge tone={p.is_active ? "success" : "muted"}>{p.is_active ? "Active" : "Hidden"}</StatusBadge></div>) },
  ]
  return (
    <>
      <PageHeader title="Products" description="The industrial catalogue. List prices here; customer contract prices are set under Pricing Contracts." actions={<Button onClick={() => setCreating(true)}><PlusIcon data-icon="inline-start" />New product</Button>} />
      <ServerTable
        label="Products"
        columns={columns}
        getRowId={(p) => p.id}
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
        empty={<EmptyState icon={PackageIcon} title="No products found" description="Try another search, or add a product." />}
      />
      <CreateDialog open={creating} onOpenChange={setCreating} />
    </>
  )
}
