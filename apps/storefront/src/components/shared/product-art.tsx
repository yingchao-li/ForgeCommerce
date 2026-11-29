import { cn } from "@/lib/utils"

/**
 * Original, generic line illustrations keyed by `image_key` (no manufacturer imagery or branding).
 * Drawn in the theme palette so they stay legible on the light surface.
 */
const S = "#2563EB"
const M = "#94A3B8"
const F = "#EFF6FF"

function Glyph({ k }: { k: string }) {
  const stroke = { stroke: S, strokeWidth: 3, fill: F, strokeLinejoin: "round" as const, strokeLinecap: "round" as const }
  const thin = { stroke: M, strokeWidth: 2, fill: "none", strokeLinecap: "round" as const }
  switch (k) {
    case "drive":
    case "ups":
    case "psu":
      return (<><rect x="62" y="30" width="76" height="100" rx="6" {...stroke} /><rect x="72" y="42" width="56" height="22" rx="3" fill="#fff" stroke={M} strokeWidth="2" /><circle cx="80" cy="84" r="5" fill={S} /><circle cx="100" cy="84" r="5" fill={M} /><path d="M72 108h56M72 118h56" {...thin} /></>)
    case "motor":
      return (<><rect x="50" y="52" width="80" height="56" rx="10" {...stroke} /><rect x="130" y="72" width="26" height="16" {...stroke} /><path d="M66 52v56M82 52v56M98 52v56M114 52v56" {...thin} /><rect x="58" y="108" width="64" height="10" rx="2" {...stroke} /></>)
    case "gear":
      return (<><circle cx="100" cy="80" r="34" {...stroke} /><circle cx="100" cy="80" r="12" fill="#fff" stroke={S} strokeWidth="3" /><path d="M100 36v10M100 114v10M56 80h10M134 80h10M69 49l7 7M124 104l7 7M131 49l-7 7M76 104l-7 7" {...thin} /></>)
    case "plc":
    case "io":
    case "gateway":
      return (<><rect x="44" y="44" width="112" height="72" rx="6" {...stroke} /><rect x="54" y="54" width="92" height="14" rx="2" fill="#fff" stroke={M} strokeWidth="2" /><g fill={S}><circle cx="62" cy="88" r="4" /><circle cx="78" cy="88" r="4" /><circle cx="94" cy="88" r="4" fill={M} /><circle cx="110" cy="88" r="4" fill={M} /></g><path d="M54 104h92" {...thin} /></>)
    case "hmi":
      return (<><rect x="42" y="34" width="116" height="92" rx="8" {...stroke} /><rect x="52" y="44" width="96" height="62" rx="3" fill="#fff" stroke={M} strokeWidth="2" /><path d="M60 94l16-18 14 10 18-26 20 22" stroke={S} strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" /><circle cx="100" cy="116" r="3" fill={M} /></>)
    case "sensor":
    case "photo":
    case "pressure":
      return (<><rect x="70" y="56" width="60" height="48" rx="6" {...stroke} /><rect x="86" y="36" width="28" height="20" {...stroke} /><circle cx="100" cy="80" r="12" fill="#fff" stroke={S} strokeWidth="3" /><path d="M100 104v22" {...thin} /></>)
    case "mcb":
    case "contactor":
    case "relay":
      return (<><rect x="76" y="28" width="48" height="104" rx="5" {...stroke} /><rect x="88" y="44" width="24" height="30" rx="3" fill="#fff" stroke={S} strokeWidth="3" /><path d="M88 94h24M88 106h24" {...thin} /></>)
    case "switch":
      return (<><rect x="40" y="62" width="120" height="38" rx="5" {...stroke} /><g fill="#fff" stroke={M} strokeWidth="2"><rect x="50" y="72" width="12" height="18" /><rect x="68" y="72" width="12" height="18" /><rect x="86" y="72" width="12" height="18" /><rect x="104" y="72" width="12" height="18" /><rect x="122" y="72" width="12" height="18" /></g><circle cx="148" cy="81" r="3" fill={S} /></>)
    case "cabinet":
      return (<><rect x="56" y="22" width="88" height="116" rx="4" {...stroke} /><path d="M100 22v116" {...thin} /><circle cx="94" cy="80" r="3" fill={S} /><circle cx="106" cy="80" r="3" fill={S} /></>)
    case "cable":
      return (<><path d="M30 110c30 0 20-60 50-60s20 60 50 60 20-60 50-60" stroke={S} strokeWidth="6" fill="none" strokeLinecap="round" /><rect x="22" y="100" width="18" height="20" rx="3" fill={F} stroke={S} strokeWidth="3" /><rect x="160" y="40" width="18" height="20" rx="3" fill={F} stroke={S} strokeWidth="3" /></>)
    default:
      return (<><path d="M100 28l50 28v56l-50 28-50-28V56z" {...stroke} /><path d="M100 84l50-28M100 84L50 56M100 84v56" {...thin} /></>)
  }
}

export function ProductArt({ imageKey, className, label }: { imageKey: string; className?: string; label?: string }) {
  return (
    <svg viewBox="0 0 200 160" role={label ? "img" : "presentation"} aria-label={label} aria-hidden={label ? undefined : true} className={cn("h-full w-full rounded-lg bg-secondary", className)}>
      <Glyph k={imageKey} />
    </svg>
  )
}
