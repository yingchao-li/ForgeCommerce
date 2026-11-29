"use client"

import { parseAsInteger, parseAsString, useQueryStates } from "nuqs"

/** URL-backed list state (?q=&status=&page=&size=&open=), so filtered views survive reloads and can be shared. */
export function useListParams(extra: string[] = []) {
  const parsers = {
    q: parseAsString.withDefault(""),
    page: parseAsInteger.withDefault(1),
    size: parseAsInteger.withDefault(20),
    open: parseAsString,
    ...Object.fromEntries(extra.map((k) => [k, parseAsString])),
  }
  const [params, setParams] = useQueryStates(parsers, { history: "replace" })
  return { params: params as Record<string, string | number | null>, set: (patch: Record<string, string | number | null>) => setParams(patch as never) }
}
