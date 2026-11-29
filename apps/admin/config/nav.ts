import { BoxesIcon, BuildingIcon, ClipboardCheckIcon, FileSignatureIcon, LayoutDashboardIcon, PackageIcon, PlugZapIcon, ScrollTextIcon, SettingsIcon, ShoppingCartIcon } from "lucide-react"

import type { NavGroup, NavLink } from "@/kit/shell/types"

/** One list drives the sidebar, ⌘K and the G shortcuts (G then the letter). */
export const NAV: NavGroup[] = [
  { items: [{ title: "Executive Overview", href: "/", icon: LayoutDashboardIcon, shortcut: "o" }] },
  {
    label: "Commerce",
    items: [
      { title: "Orders", href: "/orders", icon: ShoppingCartIcon, shortcut: "r" },
      { title: "Quotations & Approvals", href: "/quotes", icon: ClipboardCheckIcon, shortcut: "q", badge: "pending_approvals" },
      { title: "Products", href: "/products", icon: PackageIcon, shortcut: "p" },
      { title: "Inventory", href: "/inventory", icon: BoxesIcon, shortcut: "i", badge: "low_stock" },
    ],
  },
  {
    label: "Customers",
    items: [
      { title: "Customer Accounts", href: "/customers", icon: BuildingIcon, shortcut: "c" },
      { title: "Pricing Contracts", href: "/contracts", icon: FileSignatureIcon, shortcut: "k" },
    ],
  },
  {
    label: "Platform",
    items: [
      { title: "ERP Integration Monitor", href: "/erp", icon: PlugZapIcon, shortcut: "e", badge: "failed_erp" },
      { title: "Audit Log", href: "/audit", icon: ScrollTextIcon, shortcut: "a" },
    ],
  },
]

export const SECONDARY_NAV: NavLink[] = [{ title: "Settings", href: "/settings", icon: SettingsIcon, shortcut: "s" }]
