import { toast } from "sonner"

import { ApiError } from "./api"

export const notify = {
  success: (title: string, description?: string) => toast.success(title, { description }),
  error: (error: unknown, fallback = "Something went wrong") => {
    const message = error instanceof Error ? error.message : fallback
    const code = error instanceof ApiError && error.code !== "HTTP_ERROR" ? ` (${error.code})` : ""
    toast.error(fallback, { description: message + code })
  },
}
