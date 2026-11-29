"use client"

import type { RowData } from "@tanstack/react-table"
import { SearchIcon } from "lucide-react"
import { useEffect, useState } from "react"

import { Card } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { DataTable, type DataColumn } from "@/kit/data-table/data-table"
import { DataTablePagination } from "@/kit/data-table/pagination"
import { ErrorState } from "@/kit/ui-patterns/query-state"
import type { Page } from "@/lib/types"

export interface ServerTableProps<T> {
  label: string
  columns: DataColumn<T>[]
  getRowId: (row: T) => string
  data: Page<T> | undefined
  loading: boolean
  error: unknown
  onRetry: () => void
  page: number
  pageSize: number
  onPage: (page: number) => void
  onPageSize: (size: number) => void
  search?: string
  onSearch?: (q: string) => void
  searchPlaceholder?: string
  filters?: React.ReactNode
  empty: React.ReactNode
  onRowClick?: (row: T) => void
}

/** Server-paged table: the API does search, filter and paging; this renders loading, error, empty and rows. */
export function ServerTable<T extends RowData>(p: ServerTableProps<T>) {
  const [text, setText] = useState(p.search ?? "")
  useEffect(() => {
    if (p.onSearch === undefined || text === (p.search ?? "")) return
    const t = setTimeout(() => p.onSearch?.(text), 300)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text])
  const total = p.data?.total ?? 0
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        {p.onSearch && (
          <div className="relative w-full sm:w-72">
            <SearchIcon className="pointer-events-none absolute start-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input className="ps-8" value={text} onChange={(e) => setText(e.target.value)} placeholder={p.searchPlaceholder ?? "Search…"} aria-label={`Search ${p.label.toLowerCase()}`} />
          </div>
        )}
        {p.filters}
      </div>
      {p.error ? (
        <ErrorState error={p.error} onRetry={p.onRetry} />
      ) : (
        <Card className="gap-0 overflow-hidden p-0">
          <DataTable<T>
            label={p.label}
            columns={p.columns}
            rows={p.data?.items}
            getRowId={p.getRowId}
            loading={p.loading}
            sort={[]}
            onSortChange={() => undefined}
            onRowClick={p.onRowClick}
            empty={p.empty}
            skeletonRows={Math.min(p.pageSize, 8)}
          />
          <div className="border-t p-3">
            <DataTablePagination
              page={p.page}
              pageSize={p.pageSize}
              total={total}
              pageCount={Math.max(1, Math.ceil(total / p.pageSize))}
              onPageChange={p.onPage}
              onPageSizeChange={p.onPageSize}
            />
          </div>
        </Card>
      )}
    </div>
  )
}
