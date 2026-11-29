"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useAuth, useMe } from "@/lib/auth"
import { label } from "@/lib/format"
import { InfoIcon } from "lucide-react"

const ROLE_TEXT: Record<string, string> = {
  buyer: "Can browse, build carts, create RFQs and place orders.",
  approver: "Everything a Buyer can do, plus review and approve colleagues' quotations.",
  company_admin: "Everything an Approver can do, plus manage the company's users.",
  platform_admin: "Operator role for the admin console.",
}

export function ProfilePage() {
  const me = useMe()
  const { signOut } = useAuth()
  const rows: [string, string][] = [["Name", me.user.full_name], ["Email", me.user.email], ["Job title", me.user.job_title ?? "—"], ["Company", me.company.name], ["Role", label(me.user.role)]]
  return (
    <>
      <PageHeader title="User Profile" />
      <Alert><InfoIcon aria-hidden /><AlertDescription>This is a demo platform. Profiles are managed by the seeded demo data and are read-only; sessions live in this browser tab only.</AlertDescription></Alert>
      <Card className="max-w-2xl">
        <CardHeader><CardTitle>Account</CardTitle><CardDescription>{ROLE_TEXT[me.user.role]}</CardDescription></CardHeader>
        <CardContent>
          <dl className="grid grid-cols-[8rem_1fr] gap-y-3 text-sm">
            {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="text-muted-foreground">{k}</dt><dd className="font-medium">{v}</dd></div>))}
            <dt className="text-muted-foreground">Permissions</dt>
            <dd className="flex flex-wrap gap-1.5">{me.permissions.map((p) => <code key={p} className="rounded bg-secondary px-1.5 py-0.5 text-xs">{p}</code>)}</dd>
          </dl>
          <Button variant="outline" className="mt-6" onClick={signOut}>Sign out</Button>
        </CardContent>
      </Card>
    </>
  )
}
