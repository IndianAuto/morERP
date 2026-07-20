import { CheckCircle2, Clock3, FileEdit, XCircle } from "lucide-react"

import { cn } from "@/lib/utils"

const config = {
  draft: { icon: FileEdit, label: "Draft", className: "bg-slate-100 text-slate-600" },
  pending: { icon: Clock3, label: "Awaiting approval", className: "bg-amber-50 text-amber-700 ring-amber-200" },
  approved: { icon: CheckCircle2, label: "Approved", className: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  rejected: { icon: XCircle, label: "Rejected", className: "bg-rose-50 text-rose-700 ring-rose-200" },
  cancelled: { icon: XCircle, label: "Cancelled", className: "bg-slate-100 text-slate-500" },
} as const

export function StatusPill({ status }: { status: keyof typeof config }) {
  const item = config[status]
  const Icon = item.icon
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset", item.className)}>
      <Icon className="size-3.5" />
      {item.label}
    </span>
  )
}
