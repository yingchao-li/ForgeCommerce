import type { Metadata, Viewport } from "next"

import { NuqsAdapter } from "nuqs/adapters/next/app"

import "./globals.css"
import { Providers } from "@/components/providers/providers"

export const metadata: Metadata = {
  title: { default: "ForgeCommerce — industrial procurement demo", template: "%s · ForgeCommerce" },
  description: "ForgeCommerce is a demo B2B industrial procurement and ERP-integration platform. Synthetic data only.",
  robots: { index: false, follow: false },
}
export const viewport: Viewport = { themeColor: "#F8FAFC", colorScheme: "light" }

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="h-full" style={{ colorScheme: "light" }}>
      <body className="flex min-h-full flex-col">
        <NuqsAdapter>
          <Providers>{children}</Providers>
        </NuqsAdapter>
      </body>
    </html>
  )
}
