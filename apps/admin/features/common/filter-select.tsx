"use client"

import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"

/** A labelled native select for filters: keyboard- and screen-reader-friendly with zero extra code. */
export function FilterSelect({ label, value, onChange, options }: { label: string; value: string; onChange: (v: string) => void; options: { value: string; label: string }[] }) {
  return (
    <NativeSelect aria-label={label} value={value} onChange={(e) => onChange(e.target.value)} className="w-auto min-w-40">
      <NativeSelectOption value="">{label}: all</NativeSelectOption>
      {options.map((o) => (
        <NativeSelectOption key={o.value} value={o.value}>
          {o.label}
        </NativeSelectOption>
      ))}
    </NativeSelect>
  )
}
