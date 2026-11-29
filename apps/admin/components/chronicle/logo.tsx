import { cn } from "@/lib/utils"

/** ForgeCommerce mark: an original anvil-and-spark glyph in the primary colour (no third-party branding). */
export function ForgeMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={cn("size-4 shrink-0", className)}>
      <rect width="32" height="32" rx="8" className="fill-primary" />
      <path d="M8 12h14.5a3.5 3.5 0 0 1-3.2 3.5H17v2.2h2.6V21H12v-3.3h2.6v-2.2H11A3 3 0 0 1 8 12Z" className="fill-primary-foreground" />
      <circle cx="24.5" cy="9" r="1.6" className="fill-primary-foreground" />
    </svg>
  )
}
