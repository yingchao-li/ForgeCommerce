import type { Metadata } from "next"
import { Suspense } from "react"

import { ApprovalsPage } from "@/features/quotes/approvals-page"

export const metadata: Metadata = { title: "Purchase Approval" }

export default function Page() {
  return (
    <Suspense>
      <ApprovalsPage />
    </Suspense>
  )
}
