"use client"

import { create } from "zustand"

/** Comparison selection: UI state only, kept in memory (no persistence). Max 4 products. */
interface CompareState {
  ids: string[]
  toggle: (id: string) => "added" | "removed" | "full"
  remove: (id: string) => void
  clear: () => void
}

export const MAX_COMPARE = 4

export const useCompare = create<CompareState>((set, get) => ({
  ids: [],
  toggle: (id) => {
    const { ids } = get()
    if (ids.includes(id)) {
      set({ ids: ids.filter((x) => x !== id) })
      return "removed"
    }
    if (ids.length >= MAX_COMPARE) return "full"
    set({ ids: [...ids, id] })
    return "added"
  },
  remove: (id) => set({ ids: get().ids.filter((x) => x !== id) }),
  clear: () => set({ ids: [] }),
}))
