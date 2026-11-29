import type { Metadata } from "next"

import { ProductPage } from "@/features/catalog/product-page"

export const metadata: Metadata = { title: "Product details" }

export default function Page() {
  return <ProductPage />
}
