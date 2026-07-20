import type { ComponentType } from "react"
import { ArrowDownRight, ArrowUpRight } from "lucide-react"

export function MetricCard({ label, value, note, icon: Icon, tone = "indigo", trend }: { label: string; value: string; note: string; icon: ComponentType<{ className?: string }>; tone?: "indigo" | "emerald" | "amber" | "slate"; trend?: "up" | "down" }) {
  const tones = {
    indigo: "bg-indigo-50 text-indigo-600",
    emerald: "bg-emerald-50 text-emerald-600",
    amber: "bg-amber-50 text-amber-600",
    slate: "bg-slate-100 text-slate-600",
  }
  const Trend = trend === "down" ? ArrowDownRight : ArrowUpRight
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,0.03)] transition hover:-translate-y-0.5 hover:shadow-lg hover:shadow-slate-200/40">
      <div className="flex items-start justify-between">
        <div className={`flex size-10 items-center justify-center rounded-xl ${tones[tone]}`}><Icon className="size-5" /></div>
        {trend && <Trend className={`size-4 ${trend === "down" ? "text-rose-500" : "text-emerald-500"}`} />}
      </div>
      <p className="mt-5 text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">{label}</p>
      <p className="mt-1 text-2xl font-semibold tracking-[-0.04em] text-slate-950">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{note}</p>
    </div>
  )
}
