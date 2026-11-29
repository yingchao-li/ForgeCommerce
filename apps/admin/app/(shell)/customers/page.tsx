import type { Metadata } from "next"

import { CustomersPage } from "@/features/customers/customers-page"

export const metadata: Metadata = { title: "Customer Accounts" }

export default function Page() {
  return <CustomersPage />
}
