import { useEffect, useMemo, useState } from "react"
import { ArrowRight, Clock3, FileCheck2, IndianRupee, ReceiptText, ShieldCheck, Sparkles, WalletCards } from "lucide-react"
import { Link } from "react-router-dom"

import { listBills, type Bill } from "@/api/bills"
import { listExpenses, type Expense } from "@/api/expenses"
import { MetricCard } from "@/components/metric-card"
import { PageHeader } from "@/components/page-header"
import { StatusPill } from "@/components/status-pill"
import { Button } from "@/components/ui/button"
import { formatDate, formatMoney } from "@/lib/format"

type FeedItem = { id: string; type: "Expense" | "Bill"; title: string; number: string; amount: string; status: Expense["status"]; date: string }

export function OverviewPage() {
  const [expenses, setExpenses] = useState<Expense[]>([])
  const [bills, setBills] = useState<Bill[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.allSettled([listExpenses(), listBills()]).then(([expenseResult, billResult]) => {
      if (expenseResult.status === "fulfilled") setExpenses(expenseResult.value)
      if (billResult.status === "fulfilled") setBills(billResult.value)
    }).finally(() => setLoading(false))
  }, [])

  const data = useMemo(() => {
    const expenseTotal = expenses.reduce((sum, row) => sum + Number(row.amount), 0)
    const billTotal = bills.reduce((sum, row) => sum + Number(row.amount), 0)
    const pending = expenses.filter((row) => row.status === "pending").length + bills.filter((row) => row.status === "pending").length
    const approved = expenses.filter((row) => row.status === "approved").length + bills.filter((row) => row.status === "approved").length
    const feed: FeedItem[] = [
      ...expenses.map((row) => ({ id: `e-${row.id}`, type: "Expense" as const, title: row.title, number: row.document_number, amount: row.amount, status: row.status, date: row.created_at })),
      ...bills.map((row) => ({ id: `b-${row.id}`, type: "Bill" as const, title: row.vendor_name, number: row.document_number, amount: row.amount, status: row.status, date: row.created_at })),
    ].sort((a, b) => +new Date(b.date) - +new Date(a.date)).slice(0, 6)
    return { expenseTotal, billTotal, pending, approved, feed }
  }, [expenses, bills])

  const categories = useMemo(() => {
    const totals = new Map<string, number>()
    expenses.forEach((row) => totals.set(row.category || "Other", (totals.get(row.category || "Other") || 0) + Number(row.amount)))
    const rows = [...totals.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5)
    const max = Math.max(...rows.map(([, value]) => value), 1)
    return rows.map(([name, value]) => ({ name, value, width: `${Math.max(12, (value / max) * 100)}%` }))
  }, [expenses])

  return (
    <div className="space-y-8">
      <PageHeader eyebrow="Monday · Finance pulse" title="Good morning, Finance" description="One calm view of spend, bills and decisions across your active business vertical." action={<Button asChild className="h-11 rounded-xl bg-indigo-600 px-5 shadow-lg shadow-indigo-200 hover:bg-indigo-700"><Link to="/expenses"><ReceiptText />New expense</Link></Button>} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Total spend" value={loading ? "—" : formatMoney(data.expenseTotal + data.billTotal)} note="Expenses and vendor bills" icon={IndianRupee} tone="indigo" trend="up" />
        <MetricCard label="Awaiting approval" value={loading ? "—" : String(data.pending).padStart(2, "0")} note="Documents needing attention" icon={Clock3} tone="amber" />
        <MetricCard label="Approved" value={loading ? "—" : String(data.approved).padStart(2, "0")} note="Completed decisions" icon={ShieldCheck} tone="emerald" />
        <MetricCard label="Open bills" value={loading ? "—" : formatMoney(data.billTotal)} note={`${bills.length} vendor bill${bills.length === 1 ? "" : "s"}`} icon={WalletCards} tone="slate" />
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.45fr_0.9fr]">
        <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4 sm:px-6"><div><h2 className="font-semibold tracking-tight text-slate-900">Recent activity</h2><p className="mt-0.5 text-xs text-slate-400">Latest financial documents in this workspace</p></div><Button asChild variant="ghost" size="sm" className="text-indigo-600"><Link to="/expenses">View all<ArrowRight /></Link></Button></div>
          {loading ? <RowsSkeleton /> : data.feed.length === 0 ? <EmptyDashboard /> : <div className="divide-y divide-slate-100">{data.feed.map((item) => <div key={item.id} className="grid grid-cols-[auto_1fr_auto] items-center gap-3 px-5 py-4 transition hover:bg-slate-50/70 sm:gap-4 sm:px-6"><div className={`flex size-10 items-center justify-center rounded-xl ${item.type === "Expense" ? "bg-indigo-50 text-indigo-600" : "bg-violet-50 text-violet-600"}`}>{item.type === "Expense" ? <ReceiptText className="size-[18px]" /> : <FileCheck2 className="size-[18px]" />}</div><div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-800">{item.title}</p><p className="mt-0.5 text-xs text-slate-400">{item.number || `${item.type} draft`} · {formatDate(item.date)}</p></div><div className="text-right"><p className="mb-1.5 text-sm font-semibold text-slate-900">{formatMoney(item.amount)}</p><StatusPill status={item.status} /></div></div>)}</div>}
        </section>

        <section className="rounded-2xl bg-[#141b2d] p-5 text-white shadow-xl shadow-slate-300/40 sm:p-6">
          <div className="flex items-start justify-between"><div><p className="text-[10px] font-bold uppercase tracking-[0.18em] text-indigo-300">Spend signal</p><h2 className="mt-2 text-xl font-semibold tracking-tight">By expense category</h2></div><Sparkles className="size-5 text-indigo-300" /></div>
          <div className="mt-7 space-y-5">{categories.length ? categories.map((row, index) => <div key={row.name}><div className="mb-2 flex items-center justify-between text-xs"><span className="capitalize text-slate-300">{row.name}</span><span className="font-semibold text-slate-100">{formatMoney(row.value)}</span></div><div className="h-2 rounded-full bg-white/5"><div className={`h-2 rounded-full ${["bg-indigo-400", "bg-violet-400", "bg-cyan-400", "bg-emerald-400", "bg-amber-400"][index]}`} style={{ width: row.width }} /></div></div>) : <div className="flex min-h-48 flex-col items-center justify-center text-center"><Sparkles className="size-7 text-indigo-300" /><p className="mt-3 text-sm text-slate-300">Create expenses to reveal spend patterns.</p></div>}</div>
          <div className="mt-7 rounded-xl border border-white/5 bg-white/[0.035] p-3 text-xs leading-5 text-slate-400">Figures reflect the active vertical and update whenever documents change.</div>
        </section>
      </div>
    </div>
  )
}

function RowsSkeleton() { return <div className="divide-y divide-slate-100">{[1,2,3,4].map((row) => <div key={row} className="flex items-center gap-4 px-6 py-4"><div className="size-10 animate-pulse rounded-xl bg-slate-100" /><div className="flex-1"><div className="h-3 w-40 animate-pulse rounded bg-slate-100" /><div className="mt-2 h-2.5 w-24 animate-pulse rounded bg-slate-100" /></div><div className="h-7 w-20 animate-pulse rounded-full bg-slate-100" /></div>)}</div> }
function EmptyDashboard() { return <div className="flex min-h-72 flex-col items-center justify-center px-6 text-center"><div className="flex size-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600"><ReceiptText /></div><h3 className="mt-4 font-semibold">Your workspace is ready</h3><p className="mt-1 max-w-sm text-sm text-slate-500">Create the first expense or bill to bring this dashboard to life.</p></div> }
