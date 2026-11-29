"use client"

import { BoxesIcon, BuildingIcon, ClipboardCheckIcon, ColumnsIcon, FileTextIcon, FlaskConicalIcon, LayoutDashboardIcon, LogOutIcon, MenuIcon, ShoppingCartIcon, UserIcon } from "lucide-react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { useState } from "react"

import { Brand } from "@/components/layout/brand"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { useAuth, useMe } from "@/lib/auth"
import { useCart } from "@/lib/cart"
import { useCompare } from "@/lib/compare-store"
import { label } from "@/lib/format"
import { cn } from "@/lib/utils"

const NAV = [
  { href: "/overview", label: "Overview", icon: LayoutDashboardIcon },
  { href: "/catalog", label: "Catalog", icon: BoxesIcon },
  { href: "/quotes", label: "RFQs", icon: FileTextIcon },
  { href: "/approvals", label: "Approvals", icon: ClipboardCheckIcon, needs: "quote:review" },
  { href: "/orders", label: "Orders", icon: ShoppingCartIcon },
  { href: "/company", label: "Company", icon: BuildingIcon },
] as const

export function PortalHeader() {
  const me = useMe()
  const { signOut } = useAuth()
  const pathname = usePathname()
  const router = useRouter()
  const cart = useCart()
  const compareCount = useCompare((s) => s.ids.length)
  const [open, setOpen] = useState(false)
  const links = NAV.filter((n) => !("needs" in n) || me.permissions.includes(n.needs))
  const active = (href: string) => pathname === href || pathname.startsWith(href + "/")
  const items = cart.data?.item_count ?? 0

  return (
    <header className="sticky top-0 z-40 border-b bg-card/95 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-7xl items-center gap-4 px-4">
        <Sheet open={open} onOpenChange={setOpen}>
          <SheetTrigger render={<Button variant="ghost" size="icon" className="lg:hidden" aria-label="Open navigation" />}>
            <MenuIcon />
          </SheetTrigger>
          <SheetContent side="left" className="w-72">
            <SheetHeader><SheetTitle>Menu</SheetTitle></SheetHeader>
            <nav aria-label="Mobile" className="flex flex-col gap-1 px-3">
              {links.map((n) => (
                <Link key={n.href} href={n.href} onClick={() => setOpen(false)} aria-current={active(n.href) ? "page" : undefined}
                  className={cn("flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium hover:bg-accent", active(n.href) && "bg-accent text-accent-foreground")}>
                  <n.icon className="size-4" aria-hidden />{n.label}
                </Link>
              ))}
            </nav>
          </SheetContent>
        </Sheet>
        <Brand href="/overview" />
        <nav aria-label="Main" className="ms-4 hidden items-center gap-1 lg:flex">
          {links.map((n) => (
            <Link key={n.href} href={n.href} aria-current={active(n.href) ? "page" : undefined}
              className={cn("rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-foreground", active(n.href) && "bg-accent text-accent-foreground")}>
              {n.label}
            </Link>
          ))}
        </nav>
        <div className="ms-auto flex items-center gap-1.5">
          <Badge variant="outline" className="hidden gap-1 border-warning/40 bg-warning/10 text-warning sm:inline-flex" title="Synthetic data. No real customers, payments or ERP.">
            <FlaskConicalIcon aria-hidden />Demo platform
          </Badge>
          <Button variant="ghost" size="icon" asChild aria-label={`Compare products (${compareCount} selected)`} className="relative">
            <Link href="/compare"><ColumnsIcon />{compareCount > 0 && <span className="absolute -end-0.5 -top-0.5 grid size-4 place-items-center rounded-full bg-primary text-[10px] font-semibold text-primary-foreground">{compareCount}</span>}</Link>
          </Button>
          <Button variant="ghost" size="icon" asChild aria-label={`Cart (${items} items)`} className="relative">
            <Link href="/cart"><ShoppingCartIcon />{items > 0 && <span className="absolute -end-0.5 -top-0.5 grid min-w-4 place-items-center rounded-full bg-primary px-1 text-[10px] font-semibold text-primary-foreground">{items}</span>}</Link>
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger className="inline-flex h-9 items-center gap-2 rounded-md px-2 text-sm font-medium hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring" aria-label="Account menu">
              <span className="grid size-7 place-items-center rounded-full bg-accent text-xs font-semibold text-accent-foreground">{me.user.full_name.split(" ").map((p) => p[0]).slice(0, 2).join("")}</span>
              <span className="hidden max-w-32 truncate md:inline">{me.user.full_name}</span>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="min-w-56">
              <DropdownMenuGroup>
                <DropdownMenuLabel className="font-normal">
                  <div className="text-sm font-medium">{me.user.full_name}</div>
                  <div className="text-xs text-muted-foreground">{label(me.user.role)} · {me.company.name}</div>
                </DropdownMenuLabel>
              </DropdownMenuGroup>
              <DropdownMenuSeparator />
              <DropdownMenuItem onClick={() => router.push("/profile")}><UserIcon />Profile</DropdownMenuItem>
              <DropdownMenuItem onClick={() => { signOut(); router.replace("/") }}><LogOutIcon />Sign out</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>
    </header>
  )
}
