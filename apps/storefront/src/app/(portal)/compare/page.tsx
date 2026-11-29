import type { Metadata } from "next"

import { ComparePage } from "@/features/catalog/compare-page"

export const metadata: Metadata = { title: "Compare products" }

export default function Page() {
  return <ComparePage />
}
