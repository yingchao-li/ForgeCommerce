"use client"

import { useQuery } from "@tanstack/react-query"
import { LoaderCircleIcon } from "lucide-react"
import { useRouter } from "next/navigation"
import { useState } from "react"

import { Skeleton } from "@/components/ui/skeleton"
import { ErrorState } from "@/components/shared/query-state"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { label } from "@/lib/format"
import { notify } from "@/lib/notify"
import type { Persona } from "@/lib/types"

export function PersonaPicker({ redirectTo = "/overview" }: { redirectTo?: string }) {
  const { signInDemo } = useAuth()
  const router = useRouter()
  const [busy, setBusy] = useState<string | null>(null)
  const q = useQuery({ queryKey: ["personas"], queryFn: () => api<Persona[]>("/auth/personas", { auth: false }), retry: false })
  if (q.isPending) return <div className="grid gap-3 sm:grid-cols-2">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24" />)}</div>
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  const personas = q.data.filter((p) => p.role !== "platform_admin")
  return (
    <ul className="grid gap-3 sm:grid-cols-2" aria-label="Demo personas">
      {personas.map((p) => (
        <li key={p.key}>
          <button
            type="button"
            disabled={busy !== null}
            onClick={async () => {
              setBusy(p.key)
              try {
                await signInDemo(p.key)
                router.push(redirectTo)
              } catch (e) {
                notify.error(e, "Demo sign-in failed")
                setBusy(null)
              }
            }}
            className="flex h-full w-full flex-col items-start gap-1 rounded-xl border bg-card p-4 text-start transition-colors hover:border-primary hover:bg-accent focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-60"
          >
            <span className="flex w-full items-center justify-between gap-2 font-medium">
              {p.label}
              {busy === p.key && <LoaderCircleIcon className="size-4 animate-spin" aria-label="Signing in" />}
            </span>
            <span className="text-xs text-primary">{label(p.role)} · {p.company}</span>
            <span className="text-sm text-muted-foreground">{p.blurb}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}
