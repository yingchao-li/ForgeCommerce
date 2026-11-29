"use client"

import type { FieldErrors, UseFormRegister } from "react-hook-form"
import { z } from "zod"

import { Field } from "@/components/shared/field"
import { Input } from "@/components/ui/input"

export const orderFormSchema = z.object({
  po_reference: z.string().trim().max(64, "At most 64 characters").optional(),
  company: z.string().trim().min(1, "Enter the receiving company").max(200),
  street: z.string().trim().min(1, "Enter a street and number").max(200),
  postal_code: z.string().trim().min(1, "Enter a postal code").max(20),
  city: z.string().trim().min(1, "Enter a city").max(120),
  country: z.string().trim().length(2, "Use a 2-letter country code, e.g. DE").transform((s) => s.toUpperCase()),
})
export type OrderFormValues = z.input<typeof orderFormSchema>

export function toOrderBody(v: z.output<typeof orderFormSchema>) {
  return { po_reference: v.po_reference || null, shipping_address: { company: v.company, street: v.street, postal_code: v.postal_code, city: v.city, country: v.country } }
}

export function AddressFields({ register, errors, prefix = "" }: { register: UseFormRegister<OrderFormValues>; errors: FieldErrors<OrderFormValues>; prefix?: string }) {
  const id = (n: string) => `${prefix}${n}`
  const desc = (n: keyof OrderFormValues) => (errors[n] ? `${id(n)}-error` : undefined)
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <Field id={id("po_reference")} label="PO reference (optional)" error={errors.po_reference?.message}>
          <Input id={id("po_reference")} aria-invalid={!!errors.po_reference} aria-describedby={desc("po_reference")} {...register("po_reference")} />
        </Field>
      </div>
      <div className="sm:col-span-2">
        <Field id={id("company")} label="Ship to: company" error={errors.company?.message}>
          <Input id={id("company")} autoComplete="organization" aria-invalid={!!errors.company} aria-describedby={desc("company")} {...register("company")} />
        </Field>
      </div>
      <div className="sm:col-span-2">
        <Field id={id("street")} label="Street and number" error={errors.street?.message}>
          <Input id={id("street")} autoComplete="street-address" aria-invalid={!!errors.street} aria-describedby={desc("street")} {...register("street")} />
        </Field>
      </div>
      <Field id={id("postal_code")} label="Postal code" error={errors.postal_code?.message}>
        <Input id={id("postal_code")} autoComplete="postal-code" aria-invalid={!!errors.postal_code} aria-describedby={desc("postal_code")} {...register("postal_code")} />
      </Field>
      <Field id={id("city")} label="City" error={errors.city?.message}>
        <Input id={id("city")} autoComplete="address-level2" aria-invalid={!!errors.city} aria-describedby={desc("city")} {...register("city")} />
      </Field>
      <Field id={id("country")} label="Country (ISO code)" error={errors.country?.message}>
        <Input id={id("country")} maxLength={2} autoComplete="country" aria-invalid={!!errors.country} aria-describedby={desc("country")} {...register("country")} />
      </Field>
    </div>
  )
}
