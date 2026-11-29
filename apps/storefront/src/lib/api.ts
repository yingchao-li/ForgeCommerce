/**
 * Typed fetch client for the ForgeCommerce API. The access token lives in sessionStorage
 * (browser-session credential only). Business data (cart, quotes, orders, prices) is never
 * kept client-side: every read goes to the API, which derives the tenant from the token.
 */
// Default: same-origin "/api/v1" (proxied to the API by next.config.ts rewrites). Set NEXT_PUBLIC_API_URL to call an API on another origin (needs CORS).
export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api/v1"
const REQUEST_TIMEOUT_MS = 15_000
const TOKEN_KEY = "forge.portal.token"

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly details: unknown = {},
    readonly requestId?: string
  ) {
    super(message)
    this.name = "ApiError"
  }
}

export const tokenStore = {
  get(): string | null {
    try {
      return sessionStorage.getItem(TOKEN_KEY)
    } catch {
      return null
    }
  },
  set(token: string | null) {
    try {
      if (token) sessionStorage.setItem(TOKEN_KEY, token)
      else sessionStorage.removeItem(TOKEN_KEY)
    } catch {
      /* storage unavailable: the session will not survive a reload */
    }
  },
}

let onUnauthorized: (() => void) | null = null
export function setUnauthorizedHandler(fn: (() => void) | null) {
  onUnauthorized = fn
}

type Query = Record<string, string | number | boolean | null | undefined>

export async function api<T>(
  path: string,
  opts: { method?: string; body?: unknown; query?: Query; headers?: Record<string, string>; signal?: AbortSignal; auth?: boolean } = {}
): Promise<T> {
  const url = new URL(API_BASE + path, typeof window === "undefined" ? "http://localhost" : window.location.origin)
  for (const [k, v] of Object.entries(opts.query ?? {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v))
  }
  const headers: Record<string, string> = { Accept: "application/json", ...opts.headers }
  const token = tokenStore.get()
  if (token && opts.auth !== false) headers.Authorization = `Bearer ${token}`
  if (opts.body !== undefined) headers["Content-Type"] = "application/json"
  let res: Response
  // A hung API must surface as an error, never as an endless skeleton.
  const ctrl = new AbortController()
  let timedOut = false
  const timer = setTimeout(() => { timedOut = true; ctrl.abort() }, REQUEST_TIMEOUT_MS)
  opts.signal?.addEventListener("abort", () => ctrl.abort(), { once: true })
  try {
    res = await fetch(url, { method: opts.method ?? "GET", headers, body: opts.body === undefined ? undefined : JSON.stringify(opts.body), signal: ctrl.signal })
  } catch (error) {
    if (timedOut) throw new ApiError(`The API did not answer within ${REQUEST_TIMEOUT_MS / 1000} seconds. Check that the backend is running (${API_BASE}).`, 0, "TIMEOUT")
    if (error instanceof DOMException && error.name === "AbortError") throw error
    throw new ApiError(`The API is not reachable at ${API_BASE}. Check that the backend is running.`, 0, "NETWORK_ERROR")
  } finally {
    clearTimeout(timer)
  }
  if (res.status === 204) return undefined as T
  const text = await res.text()
  let data: unknown = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = null
  }
  if (!res.ok) {
    const err = (data as { error?: { code?: string; message?: string; details?: unknown; request_id?: string } } | null)?.error
    if (res.status === 401 && opts.auth !== false) onUnauthorized?.()
    throw new ApiError(err?.message ?? `Request failed (${res.status})`, res.status, err?.code ?? "HTTP_ERROR", err?.details, err?.request_id)
  }
  return data as T
}
