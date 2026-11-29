import { Skeleton } from "@/components/ui/skeleton"
import { cn } from "@/lib/utils"

export function Dl({ children, className }: { children: React.ReactNode; className?: string }) {
  return <dl className={cn("grid grid-cols-[8rem_1fr] gap-x-4 gap-y-2 text-sm", className)}>{children}</dl>
}
export function Dt({ children }: { children: React.ReactNode }) {
  return <dt className="text-muted-foreground">{children}</dt>
}
export function Dd({ children, className }: { children: React.ReactNode; className?: string }) {
  return <dd className={cn("min-w-0 break-words", className)}>{children}</dd>
}
export function DetailSkeleton() {
  return (
    <div className="flex flex-col gap-3 p-4" role="status" aria-label="Loading details">
      <Skeleton className="h-6 w-1/2" />
      <Skeleton className="h-24 w-full" />
      <Skeleton className="h-40 w-full" />
    </div>
  )
}
export function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h3 className="text-sm font-medium">{title}</h3>
      {children}
    </section>
  )
}
