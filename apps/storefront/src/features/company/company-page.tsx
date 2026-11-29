"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Building2Icon } from "lucide-react"

import { ErrorState } from "@/components/shared/query-state"
import { NativeSelect } from "@/components/shared/native-select"
import { PageHeader } from "@/components/shared/page-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { api } from "@/lib/api"
import { useMe } from "@/lib/auth"
import { date, label } from "@/lib/format"
import { notify } from "@/lib/notify"
import type { CompanyUser, ContractRow } from "@/lib/types"

const ROLES = ["buyer", "approver", "company_admin"]

export function CompanyPage() {
  const me = useMe()
  const qc = useQueryClient()
  const isAdmin = me.permissions.includes("company:manage")
  const cid = me.company.id
  const users = useQuery({ queryKey: ["company-users", cid], queryFn: () => api<CompanyUser[]>(`/companies/${cid}/users`) })
  const contracts = useQuery({ queryKey: ["company-contracts", cid], queryFn: () => api<ContractRow[]>(`/companies/${cid}/contracts`) })
  const patch = useMutation({
    mutationFn: (a: { id: string; body: { role?: string; is_active?: boolean } }) => api<CompanyUser>(`/company/users/${a.id}`, { method: "PATCH", body: a.body }),
    onSuccess: () => { notify.success("User updated"); qc.invalidateQueries({ queryKey: ["company-users"] }) },
    onError: (e) => notify.error(e, "Could not update the user"),
  })
  return (
    <>
      <PageHeader title="Company Account" description={`${me.company.name} · ${me.company.country} · billing currency ${me.company.currency}`} />
      <Card>
        <CardHeader><CardTitle>Team</CardTitle><CardDescription>{isAdmin ? "As Company Admin you can change roles and deactivate users. The API enforces this." : "Only Company Admins can change roles."}</CardDescription></CardHeader>
        <CardContent className="overflow-x-auto">
          {users.isError ? <ErrorState error={users.error} onRetry={() => users.refetch()} /> : users.isPending ? <Skeleton className="h-40 w-full" /> : (
            <Table aria-label="Company users">
              <TableHeader><TableRow><TableHead>Name</TableHead><TableHead>Email</TableHead><TableHead>Role</TableHead><TableHead>Status</TableHead>{isAdmin && <TableHead className="text-end">Actions</TableHead>}</TableRow></TableHeader>
              <TableBody>
                {users.data.map((u) => {
                  const self = u.id === me.user.id
                  return (
                    <TableRow key={u.id}>
                      <TableCell className="font-medium">{u.full_name}{self && <span className="ms-2 text-xs text-muted-foreground">(you)</span>}<div className="text-xs font-normal text-muted-foreground">{u.job_title}</div></TableCell>
                      <TableCell>{u.email}</TableCell>
                      <TableCell>
                        {isAdmin && !self ? (
                          <NativeSelect aria-label={`Role of ${u.full_name}`} className="w-40" value={u.role} disabled={patch.isPending} onChange={(e) => patch.mutate({ id: u.id, body: { role: e.target.value } })}>
                            {ROLES.map((r) => <option key={r} value={r}>{label(r)}</option>)}
                          </NativeSelect>
                        ) : label(u.role)}
                      </TableCell>
                      <TableCell><StatusBadge tone={u.is_active ? "success" : "muted"}>{u.is_active ? "Active" : "Inactive"}</StatusBadge></TableCell>
                      {isAdmin && <TableCell className="text-end">{!self && <Button size="sm" variant="outline" disabled={patch.isPending} onClick={() => patch.mutate({ id: u.id, body: { is_active: !u.is_active } })}>{u.is_active ? "Deactivate" : "Activate"}</Button>}</TableCell>}
                    </TableRow>
                  )
                })}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Price contracts</CardTitle><CardDescription>Negotiated prices that apply only to {me.company.name}.</CardDescription></CardHeader>
        <CardContent className="overflow-x-auto">
          {contracts.isError ? <ErrorState error={contracts.error} onRetry={() => contracts.refetch()} /> : contracts.isPending ? <Skeleton className="h-24 w-full" /> : contracts.data.length === 0 ? (
            <div className="flex items-center gap-3 py-6 text-sm text-muted-foreground"><Building2Icon className="size-5" aria-hidden />No contracts yet. You pay list prices with volume tiers.</div>
          ) : (
            <Table aria-label="Contracts">
              <TableHeader><TableRow><TableHead>Contract</TableHead><TableHead>Status</TableHead><TableHead>Valid from</TableHead><TableHead>Valid to</TableHead><TableHead className="text-end">Price lines</TableHead></TableRow></TableHeader>
              <TableBody>
                {contracts.data.map((c) => (
                  <TableRow key={c.id}><TableCell className="font-medium">{c.name}</TableCell><TableCell><StatusBadge tone={c.status === "active" ? "success" : "muted"}>{label(c.status)}</StatusBadge></TableCell><TableCell>{date(c.valid_from)}</TableCell><TableCell>{c.valid_to ? date(c.valid_to) : "open-ended"}</TableCell><TableCell className="text-end tabular-nums">{c.tier_count}</TableCell></TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </>
  )
}
