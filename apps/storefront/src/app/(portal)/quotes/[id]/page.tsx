import type { Metadata } from "next"

import { QuotePage } from "@/features/quotes/quote-page"

export const metadata: Metadata = { title: "Quote details" }

export default function Page() {
  return <QuotePage />
}
