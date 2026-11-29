"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { FlaskConicalIcon, LoaderCircleIcon } from "lucide-react"
import { useRouter } from "next/navigation"
import { useEffect, useState } from "react"
import { useForm } from "react-hook-form"
import { z } from "zod"

import { Brand } from "@/components/layout/brand"
import { Field } from "@/components/shared/field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { PersonaPicker } from "@/features/auth/persona-picker"
import { useAuth } from "@/lib/auth"
import { notify } from "@/lib/notify"

export const signInSchema = z.object({
  email: z.string().min(1, "Enter your email").email("Enter a valid email address"),
  password: z.string().min(1, "Enter your password"),
})
type Values = z.infer<typeof signInSchema>

export function SignInForm() {
  const { state, signInPassword } = useAuth()
  const router = useRouter()
  const [busy, setBusy] = useState(false)
  const form = useForm<Values>({ resolver: zodResolver(signInSchema), defaultValues: { email: "", password: "" } })
  useEffect(() => {
    if (state.status === "authed") router.replace("/overview")
  }, [state.status, router])
  const e = form.formState.errors
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-6 px-4 py-10">
      <Brand />
      <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
      <section aria-labelledby="demo-h" className="rounded-xl border border-warning/40 bg-warning/10 p-4">
        <h2 id="demo-h" className="mb-3 flex items-center gap-2 text-sm font-medium"><FlaskConicalIcon className="size-4" aria-hidden />Demo platform: pick a persona (no password)</h2>
        <PersonaPicker />
      </section>
      <form
        className="flex max-w-sm flex-col gap-4 rounded-xl border bg-card p-5"
        noValidate
        aria-label="Sign in with email"
        onSubmit={form.handleSubmit(async (v) => {
          setBusy(true)
          try {
            await signInPassword(v.email, v.password)
            router.push("/overview")
          } catch (err) {
            notify.error(err, "Sign-in failed")
          } finally {
            setBusy(false)
          }
        })}
      >
        <h2 className="text-sm font-medium">Or sign in with email</h2>
        <Field id="email" label="Email" error={e.email?.message}>
          <Input id="email" type="email" autoComplete="username" aria-invalid={!!e.email} aria-describedby={e.email ? "email-error" : undefined} {...form.register("email")} />
        </Field>
        <Field id="password" label="Password" error={e.password?.message}>
          <Input id="password" type="password" autoComplete="current-password" aria-invalid={!!e.password} aria-describedby={e.password ? "password-error" : undefined} {...form.register("password")} />
        </Field>
        <Button type="submit" variant="outline" disabled={busy}>{busy && <LoaderCircleIcon className="animate-spin" />}Sign in</Button>
      </form>
    </main>
  )
}
