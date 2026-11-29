import { ArrowRightIcon, CheckCircle2Icon, FlaskConicalIcon, MinusCircleIcon } from "lucide-react"
import type { Metadata } from "next"
import Link from "next/link"

import { Brand } from "@/components/layout/brand"
import { Button } from "@/components/ui/button"
import { PersonaPicker } from "@/features/auth/persona-picker"

export const metadata: Metadata = { title: "Demo platform for industrial procurement" }

const SCENARIOS = [
  { id: "A", title: "Last unit, two buyers", body: "Buyer Alpha and a second buyer try to reserve the single remaining unit of FC-DEMO-LAST-UNIT at the same moment. PostgreSQL decides: one order, one clean refusal, never negative stock.", cta: "Open the product", href: "/catalog?q=FC-DEMO-LAST-UNIT" },
  { id: "B", title: "ERP outage and recovery", body: "Place an order, then break the ERP simulator from the admin console. The order stays confirmed, the hand-off retries with backoff, and a timeout after the ERP stored it never creates a duplicate.", cta: "Open the admin console", href: "http://localhost:3001/erp" },
  { id: "C", title: "Cross-tenant pricing", body: "Buyer Alpha and Buyer Beta see different contract prices for the same SKU (KD-FC-0750), computed by the server from the signed-in user. Fetching another company's data is refused.", cta: "Compare the price", href: "/catalog?q=KD-FC-0750" },
] as const

const BUILT = [
  "Multi-tenant companies with Buyer, Approver and Company Admin roles, enforced in the API",
  "Industrial catalog with specifications, comparison and live stock",
  "Contract and volume-tier pricing computed on the server with exact decimals",
  "RFQ workflow with segregated approval and a full audit trail",
  "Idempotent order placement with transactional stock reservation",
  "Separate ERP simulator with fault injection, outbox, retries and dead-lettering",
]
const NOT_BUILT = ["Payment processing (none, by design)", "A real ERP or SAP connection (the ERP is a simulator)", "Email notifications", "Shipping carrier integrations"]

export default function Landing() {
  return (
    <>
      <div className="border-b border-warning/30 bg-warning/10 px-4 py-2 text-center text-sm text-warning" role="note">
        <FlaskConicalIcon className="me-1.5 inline size-4 align-text-bottom" aria-hidden />
        <strong>Demo platform.</strong> Everything here is synthetic. No real companies, payments or ERP.
      </div>
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-4 py-4">
        <Brand />
        <Button variant="outline" asChild><Link href="/sign-in">Sign in</Link></Button>
      </header>
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-16 px-4 pb-16">
        <section className="grid gap-8 pt-8 lg:grid-cols-2 lg:items-center">
          <div className="flex flex-col gap-5">
            <h1 className="text-4xl font-semibold tracking-tight text-balance sm:text-5xl">Industrial procurement that stays consistent with the ERP.</h1>
            <p className="text-lg text-muted-foreground text-pretty">ForgeCommerce is a portfolio-grade B2B platform: negotiated pricing per customer, approval workflows, atomic stock reservation, and an order hand-off that survives ERP outages without losing or duplicating an order.</p>
            <div className="flex flex-wrap gap-3">
              <Button size="lg" asChild><a href="#personas">Try it as a persona <ArrowRightIcon /></a></Button>
              <Button size="lg" variant="outline" asChild><a href="#scenarios">Three scenarios to try</a></Button>
            </div>
          </div>
          <div id="personas" className="scroll-mt-6 rounded-2xl border bg-card p-5 shadow-sm">
            <h2 className="text-lg font-semibold">Choose a demo persona</h2>
            <p className="mb-4 text-sm text-muted-foreground">No password. Seeded accounts only.</p>
            <PersonaPicker />
            <p className="mt-4 text-xs text-muted-foreground">Looking for the operator view? <a className="text-primary underline" href="http://localhost:3001/sign-in">Admin console</a>.</p>
          </div>
        </section>
        <section id="scenarios" aria-labelledby="sc-h" className="scroll-mt-6">
          <h2 id="sc-h" className="mb-4 text-2xl font-semibold tracking-tight">Three flagship scenarios</h2>
          <div className="grid gap-4 md:grid-cols-3">
            {SCENARIOS.map((s) => (
              <article key={s.id} className="flex flex-col gap-3 rounded-xl border bg-card p-5">
                <span className="grid size-8 place-items-center rounded-full bg-accent text-sm font-semibold text-accent-foreground" aria-hidden>{s.id}</span>
                <h3 className="font-medium">{s.title}</h3>
                <p className="flex-1 text-sm text-muted-foreground">{s.body}</p>
                <a className="text-sm font-medium text-primary hover:underline" href={s.href}>{s.cta} →</a>
              </article>
            ))}
          </div>
        </section>
        <section aria-labelledby="scope-h" className="grid gap-6 md:grid-cols-2">
          <h2 id="scope-h" className="sr-only">Scope</h2>
          <div className="rounded-xl border bg-card p-5">
            <h3 className="mb-3 font-medium">What is implemented</h3>
            <ul className="flex flex-col gap-2 text-sm">{BUILT.map((b) => <li key={b} className="flex gap-2"><CheckCircle2Icon className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />{b}</li>)}</ul>
          </div>
          <div className="rounded-xl border bg-card p-5">
            <h3 className="mb-3 font-medium">What is deliberately not</h3>
            <ul className="flex flex-col gap-2 text-sm text-muted-foreground">{NOT_BUILT.map((b) => <li key={b} className="flex gap-2"><MinusCircleIcon className="mt-0.5 size-4 shrink-0" aria-hidden />{b}</li>)}</ul>
          </div>
        </section>
      </main>
      <footer className="border-t bg-card py-4 text-center text-xs text-muted-foreground">Independent portfolio project · not affiliated with any company · fictional brands and data</footer>
    </>
  )
}
