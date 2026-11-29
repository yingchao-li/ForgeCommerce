"use client"

import { useQuery } from "@tanstack/react-query"
import { FlaskConicalIcon, KeyboardIcon, PlugZapIcon, ShoppingCartIcon } from "lucide-react"
import { useRouter } from "next/navigation"
import { useCallback, useMemo } from "react"

import { Badge } from "@/components/ui/badge"
import { NAV, SECONDARY_NAV } from "@/config/nav"
import { BRAND } from "@/config/brand"
import { CommandMenuProvider, type CommandAction, type CommandSearchResult } from "@/kit/command/command-menu"
import { AppShell } from "@/kit/shell/app-shell"
import type { ShellConfig } from "@/kit/shell/types"
import { ShortcutsProvider, useShortcutsHelp } from "@/kit/shortcuts/shortcuts"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import type { Kpis, OrderSummary, Page } from "@/lib/types"

const LINKS = [...NAV.flatMap((g) => g.items), ...SECONDARY_NAV]

function DemoBadge() {
  return (
    <Badge variant="outline" className="hidden gap-1.5 border-warning/40 bg-warning/10 text-warning-foreground sm:inline-flex" title="Synthetic data. No real customers, payments or ERP.">
      <FlaskConicalIcon className="size-3" aria-hidden />
      Demo platform
    </Badge>
  )
}

function Frame({ children, signOut, me }: { children: React.ReactNode; signOut: () => void; me: { name: string; email: string } }) {
  const kpis = useQuery({ queryKey: ["kpis"], queryFn: () => api<Kpis>("/admin/kpis"), refetchInterval: 15_000 })
  const config: ShellConfig = useMemo(
    () => ({ brand: { name: BRAND.name, logo: BRAND.mark }, tagline: BRAND.tagline, nav: NAV, secondary: SECONDARY_NAV, user: me, onSignOut: signOut }),
    [me, signOut]
  )
  const badges = {
    pending_approvals: kpis.data?.pending_approvals ?? 0,
    low_stock: kpis.data?.low_stock_items ?? 0,
    failed_erp: kpis.data?.failed_erp_syncs ?? 0,
  }
  return (
    <AppShell config={config} badges={badges} actions={<DemoBadge />}>
      {children}
    </AppShell>
  )
}

function Commands({ children }: { children: React.ReactNode }) {
  const help = useShortcutsHelp()
  const router = useRouter()
  const actions = useMemo<CommandAction[]>(
    () => [
      { id: "failed", title: "Show failed ERP syncs", icon: PlugZapIcon, group: "Actions", run: () => router.push("/erp?status=dead") },
      { id: "shortcuts", title: "Keyboard shortcuts", icon: KeyboardIcon, shortcut: "?", group: "Preferences", run: () => help?.openHelp() },
    ],
    [help, router]
  )
  const search = useCallback(async (text: string): Promise<CommandSearchResult[]> => {
    const res = await api<Page<OrderSummary>>("/admin/orders", { query: { q: text, page_size: 8 } })
    return res.items.map((o) => ({ id: o.id, title: o.number, subtitle: `${o.company_name} · ${o.status}`, href: `/orders?open=${o.id}`, group: "Orders", icon: ShoppingCartIcon }))
  }, [])
  return (
    <CommandMenuProvider links={LINKS} actions={actions} search={search} description="Search orders by number, PO reference or customer, jump to a page, or run an action.">
      {children}
    </CommandMenuProvider>
  )
}

export function ForgeShell({ children }: { children: React.ReactNode }) {
  const { state, signOut } = useAuth()
  if (state.status !== "authed") return null
  const me = { name: state.me.user.full_name, email: state.me.user.email }
  return (
    <ShortcutsProvider
      links={LINKS}
      extra={[
        { keys: ["⌘", "K"], label: "Search and actions" },
        { keys: ["⌘", "B"], label: "Collapse or expand the sidebar" },
        { keys: ["?"], label: "Show these shortcuts" },
      ]}
    >
      <Commands>
        <Frame signOut={signOut} me={me}>
          {children}
        </Frame>
      </Commands>
    </ShortcutsProvider>
  )
}
