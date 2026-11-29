"use client"

import { ShieldAlertIcon } from "lucide-react"
import { useRouter } from "next/navigation"
import { useEffect } from "react"

import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { EmptyState } from "@/kit/ui-patterns/query-state"
import { useAuth } from "@/lib/auth"

/** Gate for the console: signed in, and a platform operator (the backend enforces this too). */
export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { state, signOut } = useAuth()
  const router = useRouter()
  useEffect(() => {
    if (state.status === "anon") router.replace("/sign-in")
  }, [state.status, router])

  if (state.status === "loading" || state.status === "anon") {
    return (
      <div className="flex min-h-svh items-center justify-center" role="status" aria-label="Loading">
        <Skeleton className="h-10 w-64" />
      </div>
    )
  }
  if (state.me.user.role !== "platform_admin") {
    return (
      <div className="mx-auto flex min-h-svh max-w-md items-center">
        <EmptyState
          icon={ShieldAlertIcon}
          title="Operator access required"
          description={`${state.me.user.full_name} signs in as ${state.me.user.role}. The admin console is for the platform operator persona; customer personas use the storefront.`}
          action={<Button onClick={signOut}>Sign out</Button>}
        />
      </div>
    )
  }
  return <>{children}</>
}
