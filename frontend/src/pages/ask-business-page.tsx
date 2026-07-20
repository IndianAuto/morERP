import { useEffect, useState } from "react"
import { ArrowRight, Bot, CircleDollarSign, Clock3, Send, Sparkles, WandSparkles } from "lucide-react"

import { listBills, type Bill } from "@/api/bills"
import { listExpenses, type Expense } from "@/api/expenses"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { answerFinanceQuestion, type InsightAnswer } from "@/lib/finance-intelligence"

const prompts = [
  "Where is most of our money going?",
  "What is waiting for approval?",
  "Are any bills overdue?",
]

export function AskBusinessPage() {
  const [expenses, setExpenses] = useState<Expense[]>([])
  const [bills, setBills] = useState<Bill[]>([])
  const [question, setQuestion] = useState("")
  const [asked, setAsked] = useState("Give me a finance summary")
  const [answer, setAnswer] = useState<InsightAnswer | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.allSettled([listExpenses(), listBills()]).then(([expenseResult, billResult]) => {
      const nextExpenses = expenseResult.status === "fulfilled" ? expenseResult.value : []
      const nextBills = billResult.status === "fulfilled" ? billResult.value : []
      setExpenses(nextExpenses)
      setBills(nextBills)
      setAnswer(answerFinanceQuestion("summary", nextExpenses, nextBills))
    }).finally(() => setLoading(false))
  }, [])

  function ask(value = question) {
    const clean = value.trim()
    if (!clean) return
    setAsked(clean)
    setAnswer(answerFinanceQuestion(clean, expenses, bills))
    setQuestion("")
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <section className="relative overflow-hidden rounded-[28px] bg-[#101827] px-5 py-8 text-white shadow-2xl shadow-slate-300/50 sm:px-8 sm:py-10 lg:px-12">
        <div className="absolute -right-24 -top-24 size-72 rounded-full bg-indigo-500/20 blur-3xl" />
        <div className="absolute bottom-0 left-1/3 size-56 rounded-full bg-violet-500/10 blur-3xl" />
        <div className="relative max-w-3xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-[11px] font-semibold text-indigo-200"><Sparkles className="size-3.5" />LIVE WORKSPACE INTELLIGENCE</div>
          <h1 className="mt-5 text-3xl font-semibold tracking-[-0.035em] sm:text-4xl">Ask your business anything.</h1>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-400 sm:text-base">Get instant, explainable answers from expenses, bills, approvals and payment dates in the active workspace.</p>
          <form className="mt-7 flex flex-col gap-2 rounded-2xl border border-white/10 bg-white/[0.07] p-2 backdrop-blur sm:flex-row" onSubmit={(event) => { event.preventDefault(); ask() }}>
            <Input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask about spend, approvals or overdue bills…" className="h-12 flex-1 border-0 bg-transparent px-4 text-white shadow-none placeholder:text-slate-500 focus-visible:ring-0" />
            <Button type="submit" className="h-12 rounded-xl bg-indigo-500 px-5 hover:bg-indigo-400"><Send />Ask MOR</Button>
          </form>
          <div className="mt-3 flex flex-wrap gap-2">{prompts.map((prompt) => <button key={prompt} onClick={() => ask(prompt)} className="rounded-full border border-white/10 px-3 py-1.5 text-[11px] text-slate-400 transition hover:border-indigo-400/50 hover:text-white">{prompt}</button>)}</div>
        </div>
      </section>

      <div className="grid gap-5 lg:grid-cols-[1.45fr_0.75fr]">
        <section className="rounded-[24px] border border-slate-200/80 bg-white p-5 shadow-sm sm:p-7">
          <div className="flex gap-3"><div className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600"><Bot className="size-5" /></div><div><p className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-400">You asked</p><p className="mt-1 text-sm font-medium text-slate-700">“{asked}”</p></div></div>
          {loading || !answer ? <div className="mt-8 h-52 animate-pulse rounded-2xl bg-slate-50" /> : <div className="mt-7 border-t border-slate-100 pt-7">
            <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-indigo-500">{answer.eyebrow}</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">{answer.headline}</h2>
            <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-500">{answer.answer}</p>
            <div className="mt-6 grid gap-3 sm:grid-cols-3">{answer.highlights.map((item) => <div key={item.label} className="rounded-2xl bg-slate-50 p-4"><p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">{item.label}</p><p className="mt-2 text-lg font-semibold text-slate-900">{item.value}</p></div>)}</div>
            <div className="mt-6"><p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Continue exploring</p><div className="mt-2 space-y-1">{answer.followUps.map((prompt) => <button key={prompt} onClick={() => ask(prompt)} className="flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left text-sm text-slate-600 transition hover:bg-indigo-50 hover:text-indigo-700"><span>{prompt}</span><ArrowRight className="size-4" /></button>)}</div></div>
          </div>}
        </section>

        <aside className="space-y-4">
          <div className="rounded-[24px] border border-emerald-200/70 bg-emerald-50/70 p-5"><div className="flex size-10 items-center justify-center rounded-xl bg-white text-emerald-600 shadow-sm"><WandSparkles className="size-5" /></div><h3 className="mt-4 font-semibold text-emerald-950">Explainable by design</h3><p className="mt-2 text-xs leading-5 text-emerald-800/70">Every answer is calculated from records you can inspect. No fabricated benchmarks or hidden company data.</p></div>
          <div className="rounded-[24px] border border-slate-200 bg-white p-5"><p className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-400">Connected context</p><div className="mt-4 space-y-3"><ContextRow icon={<CircleDollarSign />} label="Expenses and bills" value={`${expenses.length + bills.length} records`} /><ContextRow icon={<Clock3 />} label="Payment dates" value="Monitored" /><ContextRow icon={<Sparkles />} label="Approval state" value="Live" /></div></div>
        </aside>
      </div>
    </div>
  )
}

function ContextRow({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return <div className="flex items-center gap-3"><div className="flex size-9 items-center justify-center rounded-xl bg-slate-100 text-slate-500 [&_svg]:size-4">{icon}</div><div className="min-w-0 flex-1"><p className="text-xs font-medium text-slate-700">{label}</p><p className="text-[10px] text-slate-400">{value}</p></div><span className="size-2 rounded-full bg-emerald-400" /></div>
}
