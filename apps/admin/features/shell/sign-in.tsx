"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useQuery } from "@tanstack/react-query"
import { FlaskConicalIcon, LoaderCircleIcon } from "lucide-react"
import { useRouter } from "next/navigation"
import { useEffect, useState } from "react"
import { useForm } from "react-hook-form"
import { z } from "zod"

import { BrandLogo } from "@/components/chronicle/brand-logo"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Field, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { ErrorState } from "@/kit/ui-patterns/query-state"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { notify } from "@/lib/notify"
import type { Persona } from "@/lib/types"

const schema = z.object({ email: z.string().min(1, "Enter your email").email("Enter a valid email address"), password: z.string().min(1, "Enter your password") })
type Values = z.infer<typeof schema>

export function SignIn() {
  const { state, signInDemo, signInPassword } = useAuth()
  const router = useRouter()
  const [busy, setBusy] = useState<string | null>(null)
  const personas = useQuery({ queryKey: ["personas"], queryFn: () => api<Persona[]>("/auth/personas", { auth: false }), retry: false })
  const form = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { email: "", password: "" } })

  useEffect(() => {
    if (state.status === "authed") router.replace("/")
  }, [state.status, router])

  const operators = (personas.data ?? []).filter((p) => p.role === "platform_admin")
  const submit = form.handleSubmit(async (v) => {
    setBusy("password")
    try {
      await signInPassword(v.email, v.password)
    } catch (e) {
      notify.error(e, "Sign-in failed")
    } finally {
      setBusy(null)
    }
  })

  return (
    <main className="flex min-h-svh items-center justify-center bg-page p-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <BrandLogo className="mb-2 text-lg" />
          <CardTitle>Admin console</CardTitle>
          <CardDescription>Sign in as the platform operator.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-6">
          <section aria-labelledby="demo-heading" className="rounded-lg border border-warning/40 bg-warning/10 p-4">
            <h2 id="demo-heading" className="mb-1 flex items-center gap-2 text-sm font-medium">
              <FlaskConicalIcon className="size-4" aria-hidden /> Demo platform
            </h2>
            <p className="mb-3 text-xs text-muted-foreground">Synthetic data only. Pick a seeded persona; no password needed.</p>
            {personas.isPending && <Skeleton className="h-9 w-full" />}
            {personas.isError && <ErrorState error={personas.error} onRetry={() => personas.refetch()} className="border-0 p-0" />}
            {operators.map((p) => (
              <Button
                key={p.key}
                className="w-full justify-start"
                disabled={busy !== null}
                onClick={async () => {
                  setBusy(p.key)
                  try {
                    await signInDemo(p.key)
                  } catch (e) {
                    notify.error(e, "Demo sign-in failed")
                  } finally {
                    setBusy(null)
                  }
                }}
              >
                {busy === p.key && <LoaderCircleIcon className="animate-spin" data-icon="inline-start" />}
                Continue as {p.label}
              </Button>
            ))}
          </section>
          <form onSubmit={submit} noValidate aria-label="Sign in with email">
            <FieldGroup>
              <Field data-invalid={!!form.formState.errors.email}>
                <FieldLabel htmlFor="email">Email</FieldLabel>
                <Input id="email" type="email" autoComplete="username" aria-invalid={!!form.formState.errors.email} {...form.register("email")} />
                <FieldError errors={[form.formState.errors.email]} />
              </Field>
              <Field data-invalid={!!form.formState.errors.password}>
                <FieldLabel htmlFor="password">Password</FieldLabel>
                <Input id="password" type="password" autoComplete="current-password" aria-invalid={!!form.formState.errors.password} {...form.register("password")} />
                <FieldError errors={[form.formState.errors.password]} />
              </Field>
              <Button type="submit" variant="outline" disabled={busy !== null}>
                {busy === "password" && <LoaderCircleIcon className="animate-spin" data-icon="inline-start" />}
                Sign in
              </Button>
            </FieldGroup>
          </form>
        </CardContent>
        <CardFooter className="text-xs text-muted-foreground">ForgeCommerce is an independent portfolio project. It is not affiliated with any company named in a job description.</CardFooter>
      </Card>
    </main>
  )
}
