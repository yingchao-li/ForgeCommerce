import { ForgeShell } from "@/features/shell/forge-shell"
import { RequireAuth } from "@/features/shell/require-auth"

export default function ShellLayout({ children }: { children: React.ReactNode }) {
  return (
    <RequireAuth>
      <ForgeShell>{children}</ForgeShell>
    </RequireAuth>
  )
}
