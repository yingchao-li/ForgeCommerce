import type { Metadata } from "next"
import { Suspense } from "react"

import { InventoryPage } from "@/features/inventory/inventory-page"

export const metadata: Metadata = { title: "Inventory" }

export default function Page() {
  return (
    <Suspense>
      <InventoryPage />
    </Suspense>
  )
}
