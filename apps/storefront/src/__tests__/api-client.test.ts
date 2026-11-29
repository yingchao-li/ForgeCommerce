import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { api, ApiError, setUnauthorizedHandler, tokenStore } from "@/lib/api"

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })

describe("api client", () => {
  beforeEach(() => sessionStorage.clear())
  afterEach(() => { vi.unstubAllGlobals(); setUnauthorizedHandler(null) })

  it("sends the bearer token and idempotency header, and keeps the token in sessionStorage only", async () => {
    tokenStore.set("tok")
    const f = vi.fn().mockResolvedValue(json(201, { ok: true }))
    vi.stubGlobal("fetch", f)
    await api("/cart/checkout", { method: "POST", body: { a: 1 }, headers: { "Idempotency-Key": "k1" } })
    const init = f.mock.calls[0][1] as RequestInit
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer tok")
    expect((init.headers as Record<string, string>)["Idempotency-Key"]).toBe("k1")
    expect(localStorage.length).toBe(0)
  })
  it("maps the error envelope to ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(409, { error: { code: "INSUFFICIENT_STOCK", message: "Not enough stock", details: {}, request_id: "r1" } })))
    await expect(api("/x")).rejects.toMatchObject({ status: 409, code: "INSUFFICIENT_STOCK", requestId: "r1" })
  })
  it("calls the unauthorized handler on 401", async () => {
    const h = vi.fn(); setUnauthorizedHandler(h)
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(401, { error: { code: "UNAUTHENTICATED", message: "x" } })))
    await expect(api("/x")).rejects.toBeInstanceOf(ApiError)
    expect(h).toHaveBeenCalled()
  })
  it("reports an unreachable backend", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fail")))
    await expect(api("/x")).rejects.toMatchObject({ code: "NETWORK_ERROR" })
  })
})

describe("api client timeout", () => {
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })
  it("turns a hung API into a TIMEOUT error instead of waiting forever", async () => {
    vi.useFakeTimers()
    vi.stubGlobal("fetch", vi.fn((_u: unknown, init: RequestInit) => new Promise((_r, reject) => {
      init.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")))
    })))
    const p = api("/auth/personas", { auth: false })
    const assertion = expect(p).rejects.toMatchObject({ code: "TIMEOUT" })
    await vi.advanceTimersByTimeAsync(15_001)
    await assertion
  })
})
