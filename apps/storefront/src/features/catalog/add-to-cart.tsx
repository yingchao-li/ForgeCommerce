"use client"

import { LoaderCircleIcon, ShoppingCartIcon } from "lucide-react"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useCart, useSetCartItem } from "@/lib/cart"
import { notify } from "@/lib/notify"

/** Adds `quantity` on top of what is already in the cart (the API stores absolute quantities). */
export function AddToCart({ productId, name, compact = false }: { productId: string; name: string; compact?: boolean }) {
  const [qty, setQty] = useState("1")
  const cart = useCart()
  const set = useSetCartItem()
  const n = Number(qty)
  const valid = Number.isInteger(n) && n >= 1 && n <= 100000
  const inCart = cart.data?.lines.find((l) => l.product_id === productId)?.quantity ?? 0
  const add = () => {
    if (!valid) return
    set.mutate({ product_id: productId, quantity: inCart + n }, { onSuccess: () => notify.success(`Added ${n} × ${name}`, "See the cart for contract and volume pricing.") })
  }
  return (
    <div className="flex items-start gap-2">
      <div>
        <Input aria-label={`Quantity for ${name}`} aria-invalid={!valid} inputMode="numeric" className={compact ? "h-9 w-16" : "h-10 w-20"} value={qty} onChange={(e) => setQty(e.target.value)} onKeyDown={(e) => e.key === "Enter" && add()} />
        {!valid && <p role="alert" className="mt-1 text-xs text-destructive">1–100000</p>}
      </div>
      <Button size={compact ? "sm" : "default"} onClick={add} disabled={!valid || set.isPending}>
        {set.isPending ? <LoaderCircleIcon className="animate-spin" /> : <ShoppingCartIcon />}Add
      </Button>
    </div>
  )
}
