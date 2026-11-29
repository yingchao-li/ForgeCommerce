"use client"

import { useQueryClient } from "@tanstack/react-query"
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react"

import { api, ApiError, setUnauthorizedHandler, tokenStore } from "./api"
import type { Me, TokenOut } from "./types"

type State = { status: "loading" } | { status: "anon" } | { status: "authed"; me: Me }

interface AuthValue {
  state: State
  signInDemo: (persona: string) => Promise<Me>
  signInPassword: (email: string, password: string) => Promise<Me>
  signOut: () => void
}

const Ctx = createContext<AuthValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<State>({ status: "loading" })
  const qc = useQueryClient()

  const signOut = useCallback(() => {
    tokenStore.set(null)
    qc.clear()
    setState({ status: "anon" })
  }, [qc])

  useEffect(() => {
    setUnauthorizedHandler(signOut)
    return () => setUnauthorizedHandler(null)
  }, [signOut])

  useEffect(() => {
    const bootstrap = tokenStore.get() ? api<Me>("/auth/me") : Promise.reject(new ApiError("No session", 401, "NO_SESSION"))
    bootstrap.then((me) => setState({ status: "authed", me })).catch(() => {
      tokenStore.set(null)
      setState({ status: "anon" })
    })
  }, [])

  const accept = useCallback((out: TokenOut) => {
    tokenStore.set(out.access_token)
    qc.clear()
    setState({ status: "authed", me: out.me })
    return out.me
  }, [qc])

  const value = useMemo<AuthValue>(
    () => ({
      state,
      signOut,
      signInDemo: async (persona) => accept(await api<TokenOut>("/auth/demo-login", { method: "POST", body: { persona }, auth: false })),
      signInPassword: async (email, password) => accept(await api<TokenOut>("/auth/login", { method: "POST", body: { email, password }, auth: false })),
    }),
    [state, signOut, accept]
  )
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useAuth(): AuthValue {
  const v = useContext(Ctx)
  if (!v) throw new Error("useAuth must be used inside AuthProvider")
  return v
}

export function useMe(): Me {
  const { state } = useAuth()
  if (state.status !== "authed") throw new Error("useMe requires a signed-in user")
  return state.me
}
