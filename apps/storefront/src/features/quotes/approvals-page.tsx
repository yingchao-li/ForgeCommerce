"use client"

import { useQuery } from "@tanstack/react-query"
import { ClipboardCheckIcon, InfoIcon } from "lucide-react"
import { parseAsInteger, useQueryState } from "nuqs"

import { EmptyState, ErrorState } from "@/components/shared/query-state"
import { PageHeader } from "@/components/shared/page-header"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Skeleton } from "@/components/ui/skeleton"
import { Pager } from "@/features/common/simple-list"
import { QuotesTable } from "@/features/quotes/quotes-page"
import { api } from "@/lib/api"
import { useMe } from "@/lib/auth"
import type { Page, QuoteSummary } from "@/lib/types"

export function ApprovalsPage() {
  const me = useMe()
  const [page, setPage] = useQueryState("page", parseAsInteger.withDefault(1))
  const allowed = me.permissions.includes("quote:review")
  const q = useQuery({ queryKey: ["quotes", "inbox", page], enabled: allowed, queryFn: () => api<Page<QuoteSummary>>("/quotes", { query: { inbox: true, page, page_size: 15 } }) })
  if (!allowed) return (<><PageHeader title="Purchase Approval" /><EmptyState icon={ClipboardCheckIcon} title="Approver access required" description="Only Approvers and Company Admins can review quotations. The API enforces this too." actionLabel="Back to overview" actionHref="/overview" /></>)
  return (
    <>
      <PageHeader title="Purchase Approval" description="Quotations from your colleagues that wait for a decision." />
      <Alert><InfoIcon aria-hidden /><AlertDescription>Segregation of duties: you cannot review a quotation you created yourself. Those never appear in this inbox.</AlertDescription></Alert>
      {q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : q.isPending ? <Skeleton className="h-48 w-full" /> : q.data.items.length === 0 ? (
        <EmptyState icon={ClipboardCheckIcon} title="Inbox zero" description="No quotations are waiting for your decision." />
      ) : (<><QuotesTable data={q.data} /><Pager page={page} size={15} total={q.data.total} onPage={setPage} /></>)}
    </>
  )
}
