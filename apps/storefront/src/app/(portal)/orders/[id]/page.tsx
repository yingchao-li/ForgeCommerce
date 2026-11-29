import type { Metadata } from "next"


import { OrderPage } from "@/features/orders/order-page"

export const metadata: Metadata = { title: "Order details" }

export default function Page() {
  return <OrderPage />
}
