import Link from "next/link"

import { cn } from "@/lib/utils"

export function ForgeMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={cn("size-7 shrink-0", className)}>
      <rect width="32" height="32" rx="8" fill="#2563EB" />
      <path d="M8 12h14.5a3.5 3.5 0 0 1-3.2 3.5H17v2.2h2.6V21H12v-3.3h2.6v-2.2H11A3 3 0 0 1 8 12Z" fill="#fff" />
      <circle cx="24.5" cy="9" r="1.6" fill="#fff" />
    </svg>
  )
}

export function Brand({ href = "/", className }: { href?: string; className?: string }) {
  return (
    <Link href={href} className={cn("inline-flex items-center gap-2 font-semibold tracking-tight", className)} aria-label="ForgeCommerce home">
      <ForgeMark />
      <span>ForgeCommerce</span>
    </Link>
  )
}
