"use client"

import { useQuery } from "@tanstack/react-query"
import { BuildingIcon } from "lucide-react"
import Link from "next/link"

import { Card } from "@/components/ui/card"
import { DataTable, type DataColumn } from "@/kit/data-table/data-table"
import { EmptyState, ErrorState } from "@/kit/ui-patterns/query-state"
import { PageHeader } from "@/kit/ui-patterns/page-header"
import { StatusBadge } from "@/kit/ui-patterns/status-badge"
import { api } from "@/lib/api"
import { money, num } from "@/lib/format"
import type { CompanyRow } from "@/lib/types"

const COLUMNS: DataColumn<CompanyRow>[] = [
  { id: "name", header: "Customer account", cell: (c) => <span className="font-medium">{c.name}</span> },
  { id: "country", header: "Country", cell: (c) => c.country },
  { id: "type", header: "Type", cell: (c) => (c.is_operator ? <StatusBadge tone="muted">Operator tenant</StatusBadge> : <StatusBadge tone="info">Customer</StatusBadge>) },
  { id: "users", header: "Users", className: "text-end", cell: (c) => <span className="tabular-nums">{num(c.users)}</span> },
  { id: "orders", header: "Orders", className: "text-end", cell: (c) => <Link className="tabular-nums text-primary hover:underline" href={`/orders?q=${encodeURIComponent(c.name)}`}>{num(c.orders)}</Link> },
  { id: "spend", header: "Spend", className: "text-end", cell: (c) => <span className="tabular-nums">{money(c.spend, "EUR")}</span> },
  { id: "contracts", header: "Active contracts", className: "text-end", cell: (c) => <Link className="tabular-nums text-primary hover:underline" href="/contracts">{num(c.active_contracts)}</Link> },
  { id: "status", header: "Status", cell: (c) => <StatusBadge tone={c.is_active ? "success" : "muted"}>{c.is_active ? "Active" : "Suspended"}</StatusBadge> },
]

export function CustomersPage() {
  const q = useQuery({ queryKey: ["companies"], queryFn: () => api<CompanyRow[]>("/admin/companies") })
  return (
    <>
      <PageHeader title="Customer Accounts" description="Tenant companies. Each tenant only ever sees its own prices, quotes and orders." />
      {q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : (
        <Card className="gap-0 overflow-hidden p-0">
          <DataTable<CompanyRow>
            label="Customer accounts"
            columns={COLUMNS}
            rows={q.data}
            getRowId={(c) => c.id}
            loading={q.isPending}
            sort={[]}
            onSortChange={() => undefined}
            empty={<EmptyState icon={BuildingIcon} title="No customer accounts" description="Accounts appear once seeded or onboarded." />}
            skeletonRows={4}
          />
        </Card>
      )}
    </>
  )
}
