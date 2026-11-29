import type { Metadata } from "next"
import { Suspense } from "react"

import { ErpPage } from "@/features/erp/erp-page"

export const metadata: Metadata = { title: "ERP Integration Monitor" }

export default function Page() {
  return (
    <Suspense>
      <ErpPage />
    </Suspense>
  )
}
