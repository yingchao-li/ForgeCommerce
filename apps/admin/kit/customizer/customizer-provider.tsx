/**
 * ForgeCommerce ships one fixed, light layout. The template's customizer
 * (theme presets, dark mode, layout switcher) was removed on purpose: the
 * product spec is light-theme only. This stub keeps the shell's selector API.
 */
const FIXED = {
  layout: "sidebar" as "sidebar" | "top",
  contentWidth: "full" as "full" | "contained",
  sidebarVariant: "inset" as "inset" | "sidebar" | "floating",
  sidebarCollapsible: "icon" as "icon" | "offcanvas" | "none",
  direction: "ltr" as "ltr" | "rtl",
}

export function useCustomizer<T>(selector: (state: typeof FIXED) => T): T {
  return selector(FIXED)
}
