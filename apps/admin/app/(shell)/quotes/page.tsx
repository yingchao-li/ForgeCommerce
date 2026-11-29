import type { Metadata } from "next"
import { Suspense } from "react"

import { QuotesPage } from "@/features/quotes/quotes-page"

export const metadata: Metadata = { title: "Quotations & Approvals" }

export default function Page() {
  return (
    <Suspense>
      <QuotesPage />
    </Suspense>
  )
}
