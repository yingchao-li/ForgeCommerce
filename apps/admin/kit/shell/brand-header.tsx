"use client"

import { SidebarMenu, SidebarMenuButton, SidebarMenuItem } from "@/components/ui/sidebar"

import { Link } from "../framework"
import type { LogoComponent } from "./types"

export function BrandHeader({ name, Logo, tagline }: { name: string; Logo: LogoComponent; tagline?: string }) {
  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <SidebarMenuButton size="lg" render={<Link href="/" aria-label={`${name} admin overview`} />}>
          <Logo className="size-8" />
          <div className="grid flex-1 text-start text-sm leading-tight">
            <span className="truncate font-semibold">{name}</span>
            {tagline && <span className="truncate text-xs text-muted-foreground">{tagline}</span>}
          </div>
        </SidebarMenuButton>
      </SidebarMenuItem>
    </SidebarMenu>
  )
}
