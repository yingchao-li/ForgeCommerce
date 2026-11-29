"use client"

import { ShieldAlertIcon } from "lucide-react"
import { useRouter } from "next/navigation"
import { useEffect } from "react"

import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { EmptyState } from "@/components/shared/query-state"
import { useAuth } from "@/lib/auth"

export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { state, signOut } = useAuth()
  const router = useRouter()
  useEffect(() => {
    if (state.status === "anon") router.replace("/sign-in")
  }, [state.status, router])
  if (state.status !== "authed") {
    return (
      <div className="mx-auto w-full max-w-7xl p-6" role="status" aria-label="Loading">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="mt-6 h-64 w-full" />
      </div>
    )
  }
  if (state.me.user.role === "platform_admin") {
    return (
      <div className="mx-auto max-w-md p-6">
        <EmptyState icon={ShieldAlertIcon} title="This is the customer portal" description="The platform operator persona works in the admin console (port 3001). Sign in as a buyer, approver or company admin here." />
        <div className="mt-4 text-center"><Button onClick={() => { signOut(); router.replace("/sign-in") }}>Sign out</Button></div>
      </div>
    )
  }
  return <>{children}</>
}
