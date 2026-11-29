"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { FileSignatureIcon, LoaderCircleIcon, PlusIcon, Trash2Icon } from "lucide-react"
import { useState } from "react"
import { useFieldArray, useForm } from "react-hook-form"
import { z } from "zod"

import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { DataTable, type DataColumn } from "@/kit/data-table/data-table"
import { EmptyState, ErrorState } from "@/kit/ui-patterns/query-state"
import { PageHeader } from "@/kit/ui-patterns/page-header"
import { StatusBadge } from "@/kit/ui-patterns/status-badge"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import { date, label, num } from "@/lib/format"
import { notify } from "@/lib/notify"
import { CONTRACT_TONE } from "@/lib/status"
import type { CompanyRow, ContractDetail, ContractRow } from "@/lib/types"

const price = z.string().trim().regex(/^\d{1,10}(\.\d{1,2})?$/, "e.g. 129.90")
const schema = z
  .object({
    company_id: z.string().min(1, "Choose a customer"),
    name: z.string().trim().min(2, "Enter a contract name").max(200),
    status: z.enum(["active", "draft", "expired", "suspended"]),
    valid_from: z.string().min(1, "Choose a start date"),
    valid_to: z.string().optional(),
    tiers: z.array(z.object({ sku: z.string().trim().min(3, "SKU"), min_qty: z.coerce.number().int().min(1, "≥ 1"), unit_price: price })).max(500),
  })
  .refine((v) => !v.valid_to || v.valid_to >= v.valid_from, { path: ["valid_to"], message: "End date must not be before the start date" })
type Values = z.input<typeof schema>

function Editor({ id, open, onClose, companies }: { id: string | "new" | null; open: boolean; onClose: () => void; companies: CompanyRow[] }) {
  const qc = useQueryClient()
  const detail = useQuery({ queryKey: ["contract", id], queryFn: () => api<ContractDetail>(`/admin/contracts/${id}`), enabled: open && !!id && id !== "new" })
  const blank: Values = { company_id: "", name: "", status: "active", valid_from: new Date().toISOString().slice(0, 10), valid_to: "", tiers: [{ sku: "", min_qty: 1, unit_price: "" }] }
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    values: id === "new" || !detail.data ? blank : {
      company_id: detail.data.company_id,
      name: detail.data.name,
      status: detail.data.status as Values["status"],
      valid_from: detail.data.valid_from,
      valid_to: detail.data.valid_to ?? "",
      tiers: detail.data.tiers.map((t) => ({ sku: t.sku, min_qty: t.min_qty, unit_price: t.unit_price })),
    },
  })
  const tiers = useFieldArray({ control: form.control, name: "tiers" })
  const m = useMutation({
    mutationFn: (v: z.output<typeof schema>) => {
      const body = { ...v, valid_to: v.valid_to || null }
      return id === "new" ? api("/admin/contracts", { method: "POST", body }) : api(`/admin/contracts/${id}`, { method: "PUT", body })
    },
    onSuccess: () => {
      notify.success(id === "new" ? "Contract created" : "Contract saved", "Customer prices update immediately.")
      qc.invalidateQueries({ queryKey: ["contracts"] })
      qc.invalidateQueries({ queryKey: ["contract"] })
      qc.invalidateQueries({ queryKey: ["kpis"] })
      onClose()
    },
    onError: (e) => notify.error(e, "Could not save contract"),
  })
  const e = form.formState.errors
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{id === "new" ? "New pricing contract" : "Edit pricing contract"}</DialogTitle>
          <DialogDescription>Contract tiers override list prices for this customer once the quantity reaches the smallest tier. Only that customer ever sees them.</DialogDescription>
        </DialogHeader>
        {id !== "new" && detail.isPending && <Skeleton className="h-40 w-full" />}
        {id !== "new" && detail.isError && <ErrorState error={detail.error} onRetry={() => detail.refetch()} />}
        {(id === "new" || detail.data) && (
          <form id="contract-form" onSubmit={form.handleSubmit((v) => m.mutate(schema.parse(v)))} noValidate>
            <FieldGroup>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field data-invalid={!!e.company_id}>
                  <FieldLabel htmlFor="company">Customer</FieldLabel>
                  <NativeSelect id="company" aria-invalid={!!e.company_id} disabled={id !== "new"} {...form.register("company_id")}>
                    <NativeSelectOption value="">Choose…</NativeSelectOption>
                    {companies.filter((c) => !c.is_operator).map((c) => (<NativeSelectOption key={c.id} value={c.id}>{c.name}</NativeSelectOption>))}
                  </NativeSelect>
                  <FieldError errors={[e.company_id]} />
                </Field>
                <Field data-invalid={!!e.status}>
                  <FieldLabel htmlFor="cstatus">Status</FieldLabel>
                  <NativeSelect id="cstatus" {...form.register("status")}>
                    {["active", "draft", "suspended", "expired"].map((s) => (<NativeSelectOption key={s} value={s}>{label(s)}</NativeSelectOption>))}
                  </NativeSelect>
                </Field>
              </div>
              <Field data-invalid={!!e.name}>
                <FieldLabel htmlFor="cname">Contract name</FieldLabel>
                <Input id="cname" aria-invalid={!!e.name} {...form.register("name")} />
                <FieldError errors={[e.name]} />
              </Field>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field data-invalid={!!e.valid_from}>
                  <FieldLabel htmlFor="from">Valid from</FieldLabel>
                  <Input id="from" type="date" aria-invalid={!!e.valid_from} {...form.register("valid_from")} />
                  <FieldError errors={[e.valid_from]} />
                </Field>
                <Field data-invalid={!!e.valid_to}>
                  <FieldLabel htmlFor="to">Valid to (optional)</FieldLabel>
                  <Input id="to" type="date" aria-invalid={!!e.valid_to} {...form.register("valid_to")} />
                  <FieldError errors={[e.valid_to]} />
                </Field>
              </div>
              <div className="flex flex-col gap-2">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium">Price tiers ({tiers.fields.length})</span>
                  <Button type="button" size="sm" variant="outline" onClick={() => tiers.append({ sku: "", min_qty: 1, unit_price: "" })}><PlusIcon data-icon="inline-start" />Add tier</Button>
                </div>
                <FieldDescription>SKU must exist in the catalogue. Unit price is in EUR.</FieldDescription>
                <div className="max-h-64 overflow-y-auto rounded-lg border p-2">
                  {tiers.fields.map((f, i) => (
                    <div key={f.id} className="mb-2 grid grid-cols-[1fr_5rem_6rem_auto] items-start gap-2">
                      <div>
                        <Input aria-label={`Tier ${i + 1} SKU`} placeholder="SKU" aria-invalid={!!e.tiers?.[i]?.sku} {...form.register(`tiers.${i}.sku`)} />
                        {e.tiers?.[i]?.sku && <p className="mt-1 text-xs text-destructive">{e.tiers[i]?.sku?.message}</p>}
                      </div>
                      <div>
                        <Input aria-label={`Tier ${i + 1} minimum quantity`} type="number" min={1} aria-invalid={!!e.tiers?.[i]?.min_qty} {...form.register(`tiers.${i}.min_qty`)} />
                        {e.tiers?.[i]?.min_qty && <p className="mt-1 text-xs text-destructive">{e.tiers[i]?.min_qty?.message}</p>}
                      </div>
                      <div>
                        <Input aria-label={`Tier ${i + 1} unit price`} inputMode="decimal" placeholder="0.00" aria-invalid={!!e.tiers?.[i]?.unit_price} {...form.register(`tiers.${i}.unit_price`)} />
                        {e.tiers?.[i]?.unit_price && <p className="mt-1 text-xs text-destructive">{e.tiers[i]?.unit_price?.message}</p>}
                      </div>
                      <Button type="button" size="icon-sm" variant="ghost" aria-label={`Remove tier ${i + 1}`} onClick={() => tiers.remove(i)}><Trash2Icon /></Button>
                    </div>
                  ))}
                </div>
              </div>
            </FieldGroup>
          </form>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="contract-form" disabled={m.isPending || (id !== "new" && !detail.data)}>
            {m.isPending && <LoaderCircleIcon className="animate-spin" data-icon="inline-start" />}
            Save contract
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export function ContractsPage() {
  const [editing, setEditing] = useState<string | "new" | null>(null)
  const q = useQuery({ queryKey: ["contracts"], queryFn: () => api<ContractRow[]>("/admin/contracts") })
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api<CompanyRow[]>("/admin/companies") })
  const names = new Map((companies.data ?? []).map((c) => [c.id, c.name]))
  const columns: DataColumn<ContractRow>[] = [
    { id: "name", header: "Contract", cell: (c) => <span className="font-medium">{c.name}</span> },
    { id: "company", header: "Customer", cell: (c) => names.get(c.company_id) ?? "…" },
    { id: "status", header: "Status", cell: (c) => <StatusBadge tone={CONTRACT_TONE[c.status] ?? "neutral"}>{label(c.status)}</StatusBadge> },
    { id: "from", header: "Valid from", cell: (c) => date(c.valid_from) },
    { id: "to", header: "Valid to", cell: (c) => (c.valid_to ? date(c.valid_to) : "Open-ended") },
    { id: "tiers", header: "Price tiers", className: "text-end", cell: (c) => <span className="tabular-nums">{num(c.tier_count)}</span> },
    { id: "act", header: "", className: "w-24 text-end", cell: (c) => <Button size="sm" variant="outline" onClick={() => setEditing(c.id)} aria-label={`Edit ${c.name}`}>Edit</Button> },
  ]
  return (
    <>
      <PageHeader title="Pricing Contracts" description="Customer-specific tier prices, computed server-side and visible only to the owning customer." actions={<Button onClick={() => setEditing("new")}><PlusIcon data-icon="inline-start" />New contract</Button>} />
      {q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : (
        <Card className="gap-0 overflow-hidden p-0">
          <DataTable<ContractRow>
            label="Pricing contracts"
            columns={columns}
            rows={q.data}
            getRowId={(c) => c.id}
            loading={q.isPending}
            sort={[]}
            onSortChange={() => undefined}
            empty={<EmptyState icon={FileSignatureIcon} title="No contracts yet" description="Create a contract to give a customer negotiated prices." />}
            skeletonRows={4}
          />
        </Card>
      )}
      {editing && <Editor key={editing} id={editing} open onClose={() => setEditing(null)} companies={companies.data ?? []} />}
    </>
  )
}
