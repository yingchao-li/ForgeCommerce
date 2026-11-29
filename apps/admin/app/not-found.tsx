import type { Metadata } from "next"
import Link from "next/link"

import { Button } from "@/components/ui/button"
import { StatusPage } from "@/kit/states/status-page"

export const metadata: Metadata = { title: "Page not found" }

export default function NotFound() {
  return (
    <StatusPage
      code="404"
      title="Page not found"
      description="That page does not exist in the admin console."
      actions={<Button nativeButton={false} render={<Link href="/" />}>Back to overview</Button>}
    />
  )
}
