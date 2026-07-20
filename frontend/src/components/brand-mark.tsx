import { cn } from "@/lib/utils"

export function BrandMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 48 48" role="img" aria-label="MOR Finance" className={cn("size-10", className)}>
      <defs>
        <linearGradient id="mor-gradient" x1="7" y1="5" x2="42" y2="44" gradientUnits="userSpaceOnUse">
          <stop stopColor="#818CF8" />
          <stop offset="0.52" stopColor="#6366F1" />
          <stop offset="1" stopColor="#7C3AED" />
        </linearGradient>
        <linearGradient id="mor-shine" x1="12" y1="12" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop stopColor="white" />
          <stop offset="1" stopColor="#E0E7FF" />
        </linearGradient>
      </defs>
      <rect width="48" height="48" rx="14" fill="url(#mor-gradient)" />
      <path d="M11.5 32V16.5L24 28.25L36.5 16.5V32" fill="none" stroke="url(#mor-shine)" strokeWidth="4.2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M29.5 12.75H37.25V20.5" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" opacity=".72" />
      <path d="M29.75 20.25L37 13" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" opacity=".72" />
      <path d="M12 37H36" stroke="white" strokeWidth="1.5" strokeLinecap="round" opacity=".24" />
    </svg>
  )
}

export function BrandLockup({ compact = false, className }: { compact?: boolean; className?: string }) {
  return <div className={cn("flex items-center gap-3", className)}><BrandMark className={compact ? "size-9" : "size-10"} /><div><p className="font-semibold tracking-[-0.02em] text-current">MOR Finance</p><p className="text-[9px] font-semibold uppercase tracking-[0.2em] text-slate-500">Finance, in motion.</p></div></div>
}
