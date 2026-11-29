import { toast } from "@/components/ui/toast"
import { ApiError } from "./api"

export const notify = {
  success: (title: string, description?: string) => toast.add({ title, description, type: "success" }),
  error: (error: unknown, fallback = "Something went wrong") => {
    const message = error instanceof Error ? error.message : fallback
    const code = error instanceof ApiError && error.code !== "HTTP_ERROR" ? ` (${error.code})` : ""
    toast.add({ title: fallback, description: message + code, type: "error" })
  },
}
