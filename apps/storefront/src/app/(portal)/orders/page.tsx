import type { Metadata } from "next"
import { Suspense } from "react"

import { OrdersPage } from "@/features/orders/orders-page"

export const metadata: Metadata = { title: "Order History" }

export default function Page() {
  return <Suspense><OrdersPage /></Suspense>
}
