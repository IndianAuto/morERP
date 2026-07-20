import { useMemo, useState } from "react"
import { ArrowRight, Check, GitBranch, SlidersHorizontal } from "lucide-react"

import { approvalPolicy, approvalRoute } from "@/lib/approval-routing"
import { formatMoney } from "@/lib/format"

export function ApprovalRouteSimulator({ verticalCode }: { verticalCode?: string | null }) {
  const policy = approvalPolicy(verticalCode)
  const [amount, setAmount] = useState(Math.min(120_000, policy.max))
  const route = useMemo(() => approvalRoute(amount, policy.code), [amount, policy.code])
  const percent = Math.min(100, amount / policy.max * 100)

  return <section className="relative overflow-hidden rounded-2xl border border-indigo-100 bg-gradient-to-br from-white via-white to-indigo-50/70 p-5 shadow-sm sm:p-6">
    <div className="absolute -right-10 -top-12 size-36 rounded-full bg-indigo-100/60 blur-2xl" />
    <div className="relative flex items-start justify-between gap-4"><div><div className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-indigo-600"><SlidersHorizontal className="size-3.5" />Route simulator</div><h2 className="mt-2 text-lg font-semibold tracking-tight text-slate-900">Test an approval amount</h2><p className="mt-1 text-xs text-slate-500">Live {policy.label} policy preview</p></div><div className="rounded-xl border border-indigo-100 bg-white/80 px-3 py-2 text-right shadow-sm"><p className="text-[9px] font-bold uppercase tracking-wider text-slate-400">Amount</p><p className="text-lg font-semibold text-indigo-700">{formatMoney(amount)}</p></div></div>

    <div className="relative mt-7">
      <input aria-label="Approval amount" type="range" min="0" max={policy.max} step="5000" value={amount} onChange={(event) => setAmount(Number(event.target.value))} className="h-2 w-full cursor-pointer appearance-none rounded-full bg-slate-200 accent-indigo-600" style={{ background: `linear-gradient(90deg, #4f46e5 ${percent}%, #e2e8f0 ${percent}%)` }} />
      <div className="mt-2 flex justify-between text-[10px] font-medium text-slate-400"><span>{formatMoney(0)}</span><span>{formatMoney(policy.max)}</span></div>
    </div>

    <div className="mt-6 flex flex-wrap items-center gap-2">
      <div className="flex size-8 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600"><Check className="size-4" /></div>
      {route.map((stage, index) => <div key={stage.label} className="contents">{index > 0 && <ArrowRight className="size-3.5 text-slate-300" />}<div className="rounded-xl border border-slate-200 bg-white px-3 py-2 shadow-sm"><p className="text-xs font-semibold text-slate-800">{stage.label}</p><p className="mt-0.5 text-[10px] text-slate-400">{stage.detail}</p></div></div>)}
    </div>

    <div className="mt-5 flex items-center gap-2 rounded-xl bg-indigo-600 px-3 py-2.5 text-xs text-indigo-50"><GitBranch className="size-4 shrink-0" /><span><b>{route.length} stage{route.length === 1 ? "" : "s"}</b> triggered by the current amount.</span></div>
  </section>
}

