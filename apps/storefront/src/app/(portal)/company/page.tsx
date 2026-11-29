import type { Metadata } from "next"


import { CompanyPage } from "@/features/company/company-page"

export const metadata: Metadata = { title: "Company Account" }

export default function Page() {
  return <CompanyPage />
}
