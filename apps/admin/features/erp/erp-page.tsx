"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ActivityIcon, LoaderCircleIcon, PlayIcon, PlugZapIcon, RefreshCwIcon, RotateCcwIcon, ZapIcon } from "lucide-react"
import { useState } from "react"

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { DetailSkeleton, Dd, Dl, Dt, Section } from "@/features/common/detail"
import { FilterSelect } from "@/features/common/filter-select"
import { ServerTable } from "@/features/common/server-table"
import { useListParams } from "@/features/common/use-list-params"
import type { DataColumn } from "@/kit/data-table/data-table"
import { EmptyState, ErrorState } from "@/kit/ui-patterns/query-state"
import { PageHeader } from "@/kit/ui-patterns/page-header"
import { StatCard } from "@/kit/ui-patterns/stat-card"
import { StatusBadge } from "@/kit/ui-patterns/status-badge"
import { api, ApiError } from "@/lib/api"
import { dateTime, label, money, num } from "@/lib/format"
import { notify } from "@/lib/notify"
import { OUTBOX_TONE } from "@/lib/status"
import type { Attempt, Faults, Kpis, OutboxRow, Page } from "@/lib/types"

const MODES: { value: string; label: string; help: string }[] = [
  { value: "none", label: "No fault (healthy)", help: "The ERP behaves normally." },
  { value: "http_500", label: "HTTP 500", help: "Every call fails with a server error; the API retries with backoff." },
  { value: "unavailable", label: "Unavailable (503)", help: "The ERP is down for maintenance." },
  { value: "timeout", label: "Timeout (never answers)", help: "The call hangs until the API's timeout fires; nothing was stored." },
  { value: "timeout_after_commit", label: "Timeout after commit", help: "The ERP stores the order, then hangs. The retry must not create a duplicate." },
  { value: "delay", label: "Slow responses", help: "Adds the delay below to each call." },
  { value: "duplicate_events", label: "Duplicate callbacks", help: "Status callbacks are delivered twice; the API de-duplicates by event id." },
  { value: "flaky", label: "Flaky (probabilistic 500)", help: "Fails with the probability below." },
]

function FaultPanel() {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ["erp-faults"], queryFn: () => api<Faults>("/admin/integration/erp/faults"), retry: false, refetchInterval: 10_000 })
  const [mode, setMode] = useState<string | null>(null)
  const [delay, setDelay] = useState<string | null>(null)
  const [remaining, setRemaining] = useState<string | null>(null)
  const [prob, setProb] = useState<string | null>(null)
  const cur = q.data
  const eMode = mode ?? cur?.mode ?? "none"
  const eDelay = delay ?? String(cur?.delay_ms ?? 0)
  const eRem = remaining ?? (cur?.remaining == null ? "" : String(cur.remaining))
  const eProb = prob ?? String(cur?.probability ?? 1)
  const delayN = Number(eDelay)
  const probN = Number(eProb)
  const invalid = !Number.isInteger(delayN) || delayN < 0 || delayN > 60000 || !(probN >= 0 && probN <= 1) || (eRem !== "" && (!Number.isInteger(Number(eRem)) || Number(eRem) < 1))
  const m = useMutation({
    mutationFn: (body: Record<string, unknown>) => api<Faults>("/admin/integration/erp/faults", { method: "PUT", body }),
    onSuccess: (r) => {
      notify.success(r.mode === "none" ? "ERP simulator is healthy again" : `Fault injected: ${label(r.mode)}`)
      qc.setQueryData(["erp-faults"], r)
      setMode(null); setDelay(null); setRemaining(null); setProb(null)
    },
    onError: (e) => notify.error(e, "Could not configure the simulator"),
  })
  const help = MODES.find((x) => x.value === eMode)?.help
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><ZapIcon className="size-4 text-primary" aria-hidden />ERP fault injection</CardTitle>
        <CardDescription>Controls the separate ERP simulator service. Demo only.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {q.isPending && <Skeleton className="h-32 w-full" />}
        {q.isError && (
          <Alert variant="destructive">
            <AlertTitle>ERP simulator unreachable</AlertTitle>
            <AlertDescription>{q.error instanceof ApiError ? q.error.message : "Unknown error"} Orders keep queuing in the outbox and will be delivered when it returns.</AlertDescription>
          </Alert>
        )}
        {cur && (
          <>
            <p className="text-sm">Current: <StatusBadge tone={cur.mode === "none" ? "success" : "warning"}>{label(cur.mode)}</StatusBadge>{cur.remaining != null && <span className="ms-2 text-muted-foreground">{cur.remaining} calls left</span>}</p>
            <Field>
              <FieldLabel htmlFor="fault-mode">Fault mode</FieldLabel>
              <NativeSelect id="fault-mode" value={eMode} onChange={(e) => setMode(e.target.value)}>
                {MODES.map((x) => (<NativeSelectOption key={x.value} value={x.value}>{x.label}</NativeSelectOption>))}
              </NativeSelect>
              <FieldDescription>{help}</FieldDescription>
            </Field>
            <div className="grid grid-cols-3 gap-3">
              <Field>
                <FieldLabel htmlFor="fault-delay">Delay (ms)</FieldLabel>
                <Input id="fault-delay" type="number" min={0} max={60000} value={eDelay} onChange={(e) => setDelay(e.target.value)} />
              </Field>
              <Field>
                <FieldLabel htmlFor="fault-rem">Apply to next N calls</FieldLabel>
                <Input id="fault-rem" type="number" min={1} placeholder="all" value={eRem} onChange={(e) => setRemaining(e.target.value)} />
              </Field>
              <Field>
                <FieldLabel htmlFor="fault-prob">Probability (0–1)</FieldLabel>
                <Input id="fault-prob" type="number" step="0.1" min={0} max={1} value={eProb} onChange={(e) => setProb(e.target.value)} />
              </Field>
            </div>
            {invalid && <p role="alert" className="text-xs text-destructive">Delay 0–60000 ms, calls a whole number ≥ 1 (or empty), probability between 0 and 1.</p>}
            <div className="flex flex-wrap gap-2">
              <Button disabled={invalid || m.isPending} onClick={() => m.mutate({ mode: eMode, delay_ms: delayN, remaining: eRem === "" ? null : Number(eRem), probability: probN })}>
                {m.isPending && <LoaderCircleIcon className="animate-spin" data-icon="inline-start" />}Apply fault
              </Button>
              <Button variant="outline" disabled={m.isPending} onClick={() => m.mutate({ mode: "none" })}><RotateCcwIcon data-icon="inline-start" />Restore healthy ERP</Button>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  )
}

function OutboxSheet({ row, onClose }: { row: OutboxRow | null; onClose: () => void }) {
  const qc = useQueryClient()
  const [next, setNext] = useState("processing")
  const attempts = useQuery({ queryKey: ["attempts", row?.id], queryFn: () => api<Attempt[]>(`/admin/integration/outbox/${row!.id}/attempts`), enabled: !!row })
  const done = () => { qc.invalidateQueries({ queryKey: ["outbox"] }); qc.invalidateQueries({ queryKey: ["attempts"] }); qc.invalidateQueries({ queryKey: ["kpis"] }) }
  const retry = useMutation({ mutationFn: () => api(`/admin/integration/outbox/${row!.id}/retry`, { method: "POST" }), onSuccess: () => { notify.success("Re-queued", "The next dispatcher run will deliver it."); done(); onClose() }, onError: (e) => notify.error(e, "Could not re-queue") })
  const advance = useMutation({ mutationFn: () => api(`/admin/integration/erp/orders/${row!.order_id}/status`, { method: "POST", body: { status: next } }), onSuccess: () => { notify.success(`ERP asked to mark the order ${next}`, "It calls back with a signed event."); done() }, onError: (e) => notify.error(e, "ERP rejected the status change") })
  return (
    <Sheet open={!!row} onOpenChange={(o) => !o && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-xl">
        <SheetHeader>
          <SheetTitle>{row?.order_number ?? "Hand-off"}</SheetTitle>
          <SheetDescription>{row ? `${row.company_name} · ${row.event_type}` : ""}</SheetDescription>
        </SheetHeader>
        {row && (
          <div className="flex flex-col gap-6 p-4 pt-0">
            <Dl>
              <Dt>Status</Dt><Dd><StatusBadge tone={OUTBOX_TONE[row.status] ?? "neutral"}>{label(row.status)}</StatusBadge></Dd>
              <Dt>Attempts</Dt><Dd>{row.attempts}</Dd>
              <Dt>Next attempt</Dt><Dd>{row.status === "pending" ? dateTime(row.next_attempt_at) : "—"}</Dd>
              <Dt>ERP reference</Dt><Dd>{row.erp_reference ?? "—"}</Dd>
              <Dt>Last error</Dt><Dd>{row.last_error ?? "—"}</Dd>
              <Dt>Order total</Dt><Dd>{row.total ? money(row.total, "EUR") : "—"}</Dd>
            </Dl>
            {row.status === "dead" && (
              <Alert>
                <AlertTitle>Dead-lettered</AlertTitle>
                <AlertDescription>
                  Retries are exhausted or the ERP rejected the order. Re-queue after fixing the cause; the idempotency key guarantees the ERP creates the order only once.
                  <div className="mt-3"><Button onClick={() => retry.mutate()} disabled={retry.isPending}><RotateCcwIcon data-icon="inline-start" />Re-queue</Button></div>
                </AlertDescription>
              </Alert>
            )}
            {row.status === "delivered" && (
              <Section title="Simulate ERP progress">
                <div className="flex items-end gap-2">
                  <Field className="flex-1">
                    <FieldLabel htmlFor="adv">New order status</FieldLabel>
                    <NativeSelect id="adv" value={next} onChange={(e) => setNext(e.target.value)}>
                      {["processing", "shipped", "delivered"].map((s) => (<NativeSelectOption key={s} value={s}>{label(s)}</NativeSelectOption>))}
                    </NativeSelect>
                  </Field>
                  <Button variant="outline" onClick={() => advance.mutate()} disabled={advance.isPending}>{advance.isPending && <LoaderCircleIcon className="animate-spin" data-icon="inline-start" />}Ask ERP</Button>
                </div>
              </Section>
            )}
            <Section title="Delivery attempts">
              {attempts.isPending && <DetailSkeleton />}
              {attempts.isError && <ErrorState error={attempts.error} onRetry={() => attempts.refetch()} />}
              {attempts.data && attempts.data.length === 0 && <p className="text-sm text-muted-foreground">No attempts yet.</p>}
              {attempts.data && attempts.data.length > 0 && (
                <Table aria-label="Delivery attempts">
                  <TableHeader><TableRow><TableHead>#</TableHead><TableHead>Outcome</TableHead><TableHead>HTTP</TableHead><TableHead className="text-end">ms</TableHead><TableHead>When</TableHead></TableRow></TableHeader>
                  <TableBody>
                    {attempts.data.map((a) => (
                      <TableRow key={a.attempt_no}>
                        <TableCell>{a.attempt_no}</TableCell>
                        <TableCell><div>{label(a.outcome)}</div>{a.error && <div className="text-xs text-muted-foreground">{a.error}</div>}</TableCell>
                        <TableCell>{a.http_status ?? "—"}</TableCell>
                        <TableCell className="text-end tabular-nums">{a.duration_ms ?? "—"}</TableCell>
                        <TableCell>{dateTime(a.created_at)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </Section>
          </div>
        )}
      </SheetContent>
    </Sheet>
  )
}

export function ErpPage() {
  const qc = useQueryClient()
  const { params, set } = useListParams(["status"])
  const [selected, setSelected] = useState<OutboxRow | null>(null)
  const kpis = useQuery({ queryKey: ["kpis"], queryFn: () => api<Kpis>("/admin/kpis"), refetchInterval: 15_000 })
  const q = useQuery({
    queryKey: ["outbox", params.status, params.page, params.size],
    queryFn: () => api<Page<OutboxRow>>("/admin/integration/outbox", { query: { status: params.status as string, page: params.page as number, page_size: params.size as number } }),
    placeholderData: (prev) => prev,
    refetchInterval: 10_000,
  })
  const refresh = () => { qc.invalidateQueries({ queryKey: ["outbox"] }); qc.invalidateQueries({ queryKey: ["kpis"] }) }
  const run = useMutation({
    mutationFn: () => api<{ claimed: number; delivered: number; retried: number; dead: number }>("/admin/integration/process", { method: "POST" }),
    onSuccess: (r) => { notify.success("Dispatcher run finished", `${r.claimed} claimed · ${r.delivered} delivered · ${r.retried} will retry · ${r.dead} dead-lettered`); refresh() },
    onError: (e) => notify.error(e, "Dispatcher run failed"),
  })
  const sync = useMutation({
    mutationFn: () => api<Record<string, number>>("/admin/integration/inventory-sync", { method: "POST" }),
    onSuccess: (r) => { notify.success("Inventory synchronised", Object.entries(r).map(([k, v]) => `${label(k)}: ${v}`).join(" · ")); qc.invalidateQueries({ queryKey: ["inventory"] }); qc.invalidateQueries({ queryKey: ["kpis"] }) },
    onError: (e) => notify.error(e, "Inventory sync failed"),
  })
  const k = kpis.data
  const columns: DataColumn<OutboxRow>[] = [
    { id: "order", header: "Order", cell: (r) => <span className="font-medium">{r.order_number ?? "—"}</span> },
    { id: "company", header: "Customer", cell: (r) => r.company_name ?? "—" },
    { id: "status", header: "Hand-off", cell: (r) => <StatusBadge tone={OUTBOX_TONE[r.status] ?? "neutral"}>{label(r.status)}</StatusBadge> },
    { id: "attempts", header: "Attempts", className: "text-end", cell: (r) => <span className="tabular-nums">{r.attempts}</span> },
    { id: "error", header: "Last error", cell: (r) => <span className="line-clamp-1 max-w-64 text-muted-foreground">{r.last_error ?? "—"}</span> },
    { id: "ref", header: "ERP ref", cell: (r) => r.erp_reference ?? "—" },
    { id: "created", header: "Queued", cell: (r) => dateTime(r.created_at) },
  ]
  return (
    <>
      <PageHeader
        title="ERP Integration Monitor"
        description="Transactional outbox, retries with bounded exponential backoff, dead-letter queue and fault injection."
        actions={
          <>
            <Button variant="outline" onClick={() => sync.mutate()} disabled={sync.isPending}>{sync.isPending ? <LoaderCircleIcon className="animate-spin" data-icon="inline-start" /> : <RefreshCwIcon data-icon="inline-start" />}Sync inventory from ERP</Button>
            <Button onClick={() => run.mutate()} disabled={run.isPending}>{run.isPending ? <LoaderCircleIcon className="animate-spin" data-icon="inline-start" /> : <PlayIcon data-icon="inline-start" />}Run dispatcher now</Button>
          </>
        }
      />
      <section aria-label="Integration health" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Queue depth" value={k ? num(k.erp_queue_depth) : ""} loading={kpis.isPending} hint="Waiting for delivery" />
        <StatCard label="Retrying" value={k ? num(k.erp_retrying) : ""} loading={kpis.isPending} hint="Transient failure, will retry" />
        <StatCard label="Failed (dead-lettered)" value={k ? num(k.failed_erp_syncs) : ""} loading={kpis.isPending} hint="Needs operator action" />
        <StatCard label="Synced orders" value={k ? num(k.orders_by_erp_status.synced ?? 0) : ""} loading={kpis.isPending} hint="Acknowledged by the ERP" />
      </section>
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2 flex flex-col gap-3">
          <ServerTable
            label="ERP hand-offs"
            columns={columns}
            getRowId={(r) => r.id}
            data={q.data}
            loading={q.isPending}
            error={q.error}
            onRetry={() => q.refetch()}
            page={params.page as number}
            pageSize={params.size as number}
            onPage={(page) => set({ page })}
            onPageSize={(size) => set({ size, page: 1 })}
            onRowClick={setSelected}
            filters={<FilterSelect label="Hand-off" value={(params.status as string) ?? ""} onChange={(v) => set({ status: v || null, page: 1 })} options={["pending", "in_progress", "delivered", "dead", "cancelled"].map((v) => ({ value: v, label: label(v) }))} />}
            empty={<EmptyState icon={PlugZapIcon} title="Nothing in the outbox" description="Orders appear here as soon as they are placed." />}
          />
        </div>
        <FaultPanel />
      </div>
      <p className="flex items-center gap-2 text-xs text-muted-foreground"><ActivityIcon className="size-3.5" aria-hidden />Live: refreshes every 10 seconds. Click a row for attempts and actions.</p>
      <OutboxSheet row={selected} onClose={() => setSelected(null)} />
    </>
  )
}
