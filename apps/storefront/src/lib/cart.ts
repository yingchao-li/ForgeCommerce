"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { api } from "./api"
import { notify } from "./notify"
import type { Cart } from "./types"

export const CART_KEY = ["cart"] as const

export function useCart() {
  return useQuery({ queryKey: CART_KEY, queryFn: () => api<Cart>("/cart") })
}

export function useSetCartItem() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (v: { product_id: string; quantity: number }) => api<Cart>("/cart/items", { method: "PUT", body: v }),
    onSuccess: (cart) => qc.setQueryData(CART_KEY, cart),
    onError: (e) => notify.error(e, "Could not update the cart"),
  })
}

export function useRemoveCartItem() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (productId: string) => api<Cart>(`/cart/items/${productId}`, { method: "DELETE" }),
    onSuccess: (cart) => qc.setQueryData(CART_KEY, cart),
    onError: (e) => notify.error(e, "Could not remove the item"),
  })
}
