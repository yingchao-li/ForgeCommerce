"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { FlaskConicalIcon, LoaderCircleIcon, RotateCcwIcon } from "lucide-react"
import { useState } from "react"

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Dd, Dl, Dt } from "@/features/common/detail"
import { ErrorState } from "@/kit/ui-patterns/query-state"
import { PageHeader } from "@/kit/ui-patterns/page-header"
import { StatusBadge } from "@/kit/ui-patterns/status-badge"
import { api, API_BASE } from "@/lib/api"
import { notify } from "@/lib/notify"

interface Settings {
  environment: string; demo_mode: boolean; erp_base_url: string; erp_timeout_seconds: number; outbox_max_attempts: number
  outbox_backoff_base_seconds: number; outbox_backoff_cap_seconds: number; reservation_ttl_minutes: number; embedded_worker: boolean; jwt_ttl_minutes: number
}

export function SettingsPage() {
  const qc = useQueryClient()
  const [confirm, setConfirm] = useState(false)
  const q = useQuery({ queryKey: ["settings"], queryFn: () => api<Settings>("/admin/settings") })
  const reset = useMutation({
    mutationFn: () => api<{ status: string; erp_simulator: string }>("/admin/demo/reset", { method: "POST" }),
    onSuccess: (r) => { notify.success("Demo data reset", `ERP simulator: ${r.erp_simulator}.`); qc.invalidateQueries(); setConfirm(false) },
    onError: (e) => { notify.error(e, "Reset failed"); setConfirm(false) },
  })
  const s = q.data
  return (
    <>
      <PageHeader title="Settings" description="Read-only runtime configuration. Secrets are never shown." />
      {q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader><CardTitle>Runtime configuration</CardTitle><CardDescription>Set through environment variables.</CardDescription></CardHeader>
            <CardContent>
              {q.isPending || !s ? <Skeleton className="h-48 w-full" /> : (
                <Dl className="grid-cols-[12rem_1fr]">
                  <Dt>Environment</Dt><Dd>{s.environment}</Dd>
                  <Dt>API</Dt><Dd className="break-all">{API_BASE}</Dd>
                  <Dt>Demo mode</Dt><Dd><StatusBadge tone={s.demo_mode ? "warning" : "success"}>{s.demo_mode ? "On" : "Off"}</StatusBadge></Dd>
                  <Dt>ERP endpoint</Dt><Dd className="break-all">{s.erp_base_url}</Dd>
                  <Dt>ERP timeout</Dt><Dd>{s.erp_timeout_seconds} s</Dd>
                  <Dt>Max delivery attempts</Dt><Dd>{s.outbox_max_attempts}</Dd>
                  <Dt>Backoff</Dt><Dd>{s.outbox_backoff_base_seconds} s × 2ⁿ, capped at {s.outbox_backoff_cap_seconds} s, ±20% jitter</Dd>
                  <Dt>Reservation TTL</Dt><Dd>{s.reservation_ttl_minutes} min</Dd>
                  <Dt>Session lifetime</Dt><Dd>{s.jwt_ttl_minutes} min</Dd>
                  <Dt>Embedded worker</Dt><Dd>{s.embedded_worker ? "Yes" : "No (separate process)"}</Dd>
                </Dl>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><FlaskConicalIcon className="size-4 text-warning" aria-hidden />Demo data</CardTitle><CardDescription>Safe reset to the seeded synthetic state.</CardDescription></CardHeader>
            <CardContent className="flex flex-col gap-4">
              {s && !s.demo_mode ? (
                <Alert><AlertTitle>Disabled</AlertTitle><AlertDescription>Demo reset is only available when DEMO_MODE is on.</AlertDescription></Alert>
              ) : (
                <>
                  <p className="text-sm text-muted-foreground">Deletes every order, quote, contract change and audit entry created since the last reset and restores the seed. The ERP simulator is reset too. Only synthetic data is affected.</p>
                  <div><Button variant="destructive" onClick={() => setConfirm(true)} disabled={!s}><RotateCcwIcon data-icon="inline-start" />Reset demo data…</Button></div>
                </>
              )}
            </CardContent>
          </Card>
        </div>
      )}
      <AlertDialog open={confirm} onOpenChange={setConfirm}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Reset all demo data?</AlertDialogTitle>
            <AlertDialogDescription>This cannot be undone. All changes made in this demo session are lost, and everyone currently signed in is signed out.</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={() => reset.mutate()} disabled={reset.isPending}>
              {reset.isPending && <LoaderCircleIcon className="animate-spin" data-icon="inline-start" />}Reset
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}
