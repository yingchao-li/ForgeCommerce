import { PortalHeader } from "@/components/layout/portal-header"
import { RequireAuth } from "@/components/layout/require-auth"

export default function PortalLayout({ children }: { children: React.ReactNode }) {
  return (
    <RequireAuth>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-[100] focus:rounded-md focus:bg-card focus:px-4 focus:py-2 focus:text-sm focus:shadow-lg">Skip to content</a>
      <PortalHeader />
      <main id="main" className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-6 px-4 py-6">{children}</main>
      <footer className="border-t bg-card py-4 text-center text-xs text-muted-foreground">
        ForgeCommerce demo platform · synthetic data only · no real payments, customers or ERP · independent portfolio project
      </footer>
    </RequireAuth>
  )
}
