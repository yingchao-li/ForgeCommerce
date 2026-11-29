import { cn } from "@/lib/utils"
import type { Tone } from "@/lib/status"

const TONES: Record<Tone, string> = {
  neutral: "bg-secondary text-foreground",
  success: "bg-success/10 text-success",
  warning: "bg-warning/10 text-warning",
  info: "bg-accent text-accent-foreground",
  danger: "bg-destructive/10 text-destructive",
  muted: "bg-muted text-muted-foreground",
}
const DOTS: Record<Tone, string> = { neutral: "bg-foreground/60", success: "bg-success", warning: "bg-warning", info: "bg-primary", danger: "bg-destructive", muted: "bg-muted-foreground" }

export function StatusBadge({ tone, children, className }: { tone: Tone; children: React.ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex max-w-full items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap", TONES[tone], className)}>
      <span className={cn("size-1.5 shrink-0 rounded-full", DOTS[tone])} aria-hidden />
      <span className="min-w-0 truncate">{children}</span>
    </span>
  )
}
