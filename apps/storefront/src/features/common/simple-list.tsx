"use client"

import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react"

import { Button } from "@/components/ui/button"

export function Pager({ page, size, total, onPage }: { page: number; size: number; total: number; onPage: (p: number) => void }) {
  const count = Math.max(1, Math.ceil(total / size))
  return (
    <nav aria-label="Pagination" className="flex items-center justify-between pt-3 text-sm">
      <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}><ChevronLeftIcon />Previous</Button>
      <span className="tabular-nums text-muted-foreground">Page {page} of {count} · {total} total</span>
      <Button variant="outline" size="sm" disabled={page >= count} onClick={() => onPage(page + 1)}>Next<ChevronRightIcon /></Button>
    </nav>
  )
}
