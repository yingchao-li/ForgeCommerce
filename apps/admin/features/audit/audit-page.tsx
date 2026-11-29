"use client"

import { useQuery } from "@tanstack/react-query"
import { ScrollTextIcon } from "lucide-react"
import { useState } from "react"

import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import { Dd, Dl, Dt } from "@/features/common/detail"
import { FilterSelect } from "@/features/common/filter-select"
import { ServerTable } from "@/features/common/server-table"
import { useListParams } from "@/features/common/use-list-params"
import type { DataColumn } from "@/kit/data-table/data-table"
import { EmptyState } from "@/kit/ui-patterns/query-state"
import { PageHeader } from "@/kit/ui-patterns/page-header"
import { api } from "@/lib/api"
import { dateTime } from "@/lib/format"
import type { AuditRow, Page } from "@/lib/types"

const COLUMNS: DataColumn<AuditRow>[] = [
  { id: "when", header: "When", cell: (a) => dateTime(a.created_at) },
  { id: "actor", header: "Actor", cell: (a) => a.actor ?? "system" },
  { id: "company", header: "Tenant", cell: (a) => a.company ?? "—" },
  { id: "action", header: "Action", cell: (a) => <code className="rounded bg-muted px-1.5 py-0.5 text-xs">{a.action}</code> },
  { id: "entity", header: "Entity", cell: (a) => `${a.entity_type}` },
]

export function AuditPage() {
  const { params, set } = useListParams(["entity"])
  const [row, setRow] = useState<AuditRow | null>(null)
  const q = useQuery({
    queryKey: ["audit", params.q, params.entity, params.page, params.size],
    queryFn: () => api<Page<AuditRow>>("/admin/audit", { query: { q: params.q as string, entity_type: params.entity as string, page: params.page as number, page_size: params.size as number } }),
    placeholderData: (prev) => prev,
  })
  return (
    <>
      <PageHeader title="Audit Log" description="Append-only record of sign-ins, quote transitions, orders, stock changes and operator actions." />
      <ServerTable
        label="Audit log"
        columns={COLUMNS}
        getRowId={(a) => a.id}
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
        searchPlaceholder="Action, actor or entity id"
        onRowClick={setRow}
        filters={<FilterSelect label="Entity" value={(params.entity as string) ?? ""} onChange={(v) => set({ entity: v || null, page: 1 })} options={["quote", "order", "user", "product", "contract", "erp", "inventory"].map((v) => ({ value: v, label: v }))} />}
        empty={<EmptyState icon={ScrollTextIcon} title="No audit entries" description="Nothing matches this filter." />}
      />
      <Sheet open={!!row} onOpenChange={(o) => !o && setRow(null)}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-lg">
          <SheetHeader>
            <SheetTitle>{row?.action}</SheetTitle>
            <SheetDescription>{row ? dateTime(row.created_at) : ""}</SheetDescription>
          </SheetHeader>
          {row && (
            <div className="flex flex-col gap-4 p-4 pt-0">
              <Dl>
                <Dt>Actor</Dt><Dd>{row.actor ?? "system"}</Dd>
                <Dt>Tenant</Dt><Dd>{row.company ?? "—"}</Dd>
                <Dt>Entity</Dt><Dd>{row.entity_type} · <span className="break-all text-xs">{row.entity_id}</span></Dd>
              </Dl>
              <pre className="overflow-x-auto rounded-lg border bg-muted p-3 text-xs" aria-label="Event detail">{JSON.stringify(row.detail, null, 2)}</pre>
            </div>
          )}
        </SheetContent>
      </Sheet>
    </>
  )
}
