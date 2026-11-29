import type { Metadata, Viewport } from "next"
import "@fontsource-variable/inter"
import "@fontsource-variable/jetbrains-mono"
import { NuqsAdapter } from "nuqs/adapters/next/app"

import "./globals.css"
import { ThemeProvider } from "@/components/theme-provider"
import { Toaster } from "@/components/ui/toast"
import { TooltipProvider } from "@/components/ui/tooltip"
import { QueryProvider } from "@/kit/data/query-provider"
import { AuthProvider } from "@/lib/auth"
import { cn } from "@/lib/utils"

export const metadata: Metadata = {
  title: { default: "ForgeCommerce Admin", template: "%s · ForgeCommerce Admin" },
  description: "ForgeCommerce admin console — demo platform with synthetic data.",
  robots: { index: false, follow: false },
}

export const viewport: Viewport = { themeColor: "#F8FAFC", colorScheme: "light" }

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning className={cn("antialiased light", "font-sans")} style={{ colorScheme: "light" }}>
      <body>
        <ThemeProvider>
          <NuqsAdapter>
            <QueryProvider>
              <AuthProvider>
                <TooltipProvider>
                  <Toaster>{children}</Toaster>
                </TooltipProvider>
              </AuthProvider>
            </QueryProvider>
          </NuqsAdapter>
        </ThemeProvider>
      </body>
    </html>
  )
}
