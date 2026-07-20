import { useEffect, useMemo, useState } from "react"
import { AlertTriangle, Check, Clock3, FileCheck2, ReceiptText, ShieldCheck, Sparkles, X } from "lucide-react"
import { toast } from "sonner"

import { approveBill, listBills, rejectBill, viewBillAttachment, type Bill, type DocumentAttachment } from "@/api/bills"
import { approveExpense, listExpenses, rejectExpense, viewExpenseAttachment, type Expense } from "@/api/expenses"
import { AttachmentList } from "@/components/attachment-list"
import { PageHeader } from "@/components/page-header"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Textarea } from "@/components/ui/textarea"
import { assessRisk, combineDocuments, type FinanceDocument } from "@/lib/finance-intelligence"
import { formatDate, formatMoney } from "@/lib/format"
import { getSessionProfile } from "@/lib/auth"

type ApprovalItem = { key: string; id: number; kind: "expense" | "bill"; title: string; subtitle: string; number: string; amount: string; submitted?: string | null; document: FinanceDocument; attachments: DocumentAttachment[] }

export function ApprovalsPage() {
  const [expenses, setExpenses] = useState<Expense[]>([])
  const [bills, setBills] = useState<Bill[]>([])
  const [loading, setLoading] = useState(true)
  const [selected, setSelected] = useState<ApprovalItem | null>(null)
  const [rejecting, setRejecting] = useState(false)
  const [comment, setComment] = useState("")
  const profile = getSessionProfile()
  const load = () => { setLoading(true); Promise.allSettled([listExpenses(), listBills()]).then(([e, b]) => { if (e.status === "fulfilled") setExpenses(e.value); if (b.status === "fulfilled") setBills(b.value) }).finally(() => setLoading(false)) }
  useEffect(load, [])

  const documents = useMemo(() => combineDocuments(expenses, bills), [expenses, bills])
  const items = useMemo<ApprovalItem[]>(() => [
    ...(profile.permissions.includes("expense.approve") ? expenses.filter((r) => r.status === "pending").map((r) => ({ key: `e-${r.id}`, id: r.id, kind: "expense" as const, title: r.title, subtitle: r.vendor || r.category || "Employee expense", number: r.document_number, amount: r.amount, submitted: r.submitted_at, document: documents.find((d) => d.key === `expense-${r.id}`)!, attachments: r.attachments })) : []),
    ...(profile.permissions.includes("bill.approve") ? bills.filter((r) => r.status === "pending").map((r) => ({ key: `b-${r.id}`, id: r.id, kind: "bill" as const, title: r.vendor_name, subtitle: r.reference || "Vendor bill", number: r.document_number, amount: r.amount, submitted: r.submitted_at, document: documents.find((d) => d.key === `bill-${r.id}`)!, attachments: r.attachments })) : []),
  ], [expenses, bills, documents, profile.permissions])

  async function approve(item: ApprovalItem) { try { if (item.kind === "expense") await approveExpense(item.id); else await approveBill(item.id); toast.success("Approved", { description: item.number }); setSelected(null); load() } catch { toast.error("Approval could not be completed") } }
  async function reject(item: ApprovalItem) { try { if (item.kind === "expense") await rejectExpense(item.id, comment); else await rejectBill(item.id, comment); toast.success("Document rejected"); setSelected(null); setRejecting(false); setComment(""); load() } catch { toast.error("Rejection could not be completed") } }

  return <div className="space-y-7">
    <PageHeader eyebrow="AI-assisted decisions" title="Approval centre" description="Every decision arrives with a concise, explainable risk brief. You remain in control." action={<div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-700"><span className="size-2 rounded-full bg-emerald-500" />Risk engine online</div>} />
    <div className="grid gap-3 sm:grid-cols-3"><QueueMetric label="Waiting on you" value={String(items.length).padStart(2, "0")} icon={<Clock3 />} /><QueueMetric label="Expense claims" value={String(items.filter((i) => i.kind === "expense").length).padStart(2, "0")} icon={<ReceiptText />} /><QueueMetric label="Vendor bills" value={String(items.filter((i) => i.kind === "bill").length).padStart(2, "0")} icon={<FileCheck2 />} /></div>
    {loading ? <div className="rounded-2xl border border-slate-200 bg-white p-16 text-center text-sm text-slate-400">Loading your queue…</div> : items.length === 0 ? <EmptyQueue /> : <div className="grid gap-4 lg:grid-cols-2">{items.map((item) => <ApprovalCard key={item.key} item={item} documents={documents} onClick={() => setSelected(item)} />)}</div>}
    <Dialog open={!!selected} onOpenChange={(open) => { if (!open) { setSelected(null); setRejecting(false) } }}><DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-lg">{selected && <><DialogHeader><DialogTitle>Review {selected.kind}</DialogTitle><DialogDescription>{selected.number} · submitted {formatDate(selected.submitted)}</DialogDescription></DialogHeader><div className="rounded-2xl border border-slate-200 bg-slate-50 p-5"><p className="text-sm font-semibold text-slate-900">{selected.title}</p><p className="mt-1 text-sm text-slate-500">{selected.subtitle}</p><p className="mt-5 text-3xl font-semibold tracking-tight">{formatMoney(selected.amount)}</p></div><AttachmentList attachments={selected.attachments} onOpen={(attachment) => selected.kind === "expense" ? viewExpenseAttachment(selected.id, attachment) : viewBillAttachment(selected.id, attachment)} /><RiskPanel item={selected} documents={documents} />{rejecting ? <div className="space-y-3"><Textarea value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Why are you rejecting this document?" /><div className="flex justify-end gap-2"><Button variant="ghost" onClick={() => setRejecting(false)}>Back</Button><Button variant="destructive" onClick={() => reject(selected)}><X />Reject document</Button></div></div> : <div className="grid grid-cols-2 gap-3"><Button variant="outline" className="h-11 rounded-xl text-rose-600 hover:bg-rose-50" onClick={() => setRejecting(true)}><X />Reject</Button><Button className="h-11 rounded-xl bg-emerald-600 hover:bg-emerald-700" onClick={() => approve(selected)}><Check />Approve</Button></div>}</>}</DialogContent></Dialog>
  </div>
}

function ApprovalCard({ item, documents, onClick }: { item: ApprovalItem; documents: FinanceDocument[]; onClick: () => void }) {
  const risk = assessRisk(item.document, documents)
  return <button onClick={onClick} className="group rounded-2xl border border-slate-200/80 bg-white p-5 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-xl hover:shadow-indigo-100/50"><div className="flex items-start justify-between gap-4"><div className={`flex size-11 items-center justify-center rounded-2xl ${item.kind === "expense" ? "bg-indigo-50 text-indigo-600" : "bg-violet-50 text-violet-600"}`}>{item.kind === "expense" ? <ReceiptText /> : <FileCheck2 />}</div><RiskBadge score={risk.score} level={risk.level} /></div><h3 className="mt-5 font-semibold text-slate-900">{item.title}</h3><p className="mt-1 text-xs text-slate-400">{item.number} · {item.subtitle}</p><div className="mt-4 flex items-start gap-2 rounded-xl bg-slate-50 p-3"><Sparkles className="mt-0.5 size-3.5 shrink-0 text-indigo-500" /><p className="text-[11px] leading-4 text-slate-500">{risk.summary} {risk.reasons[0]}.</p></div><div className="mt-5 flex items-end justify-between"><div><p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Submitted</p><p className="mt-1 text-xs text-slate-600">{formatDate(item.submitted)}</p></div><p className="text-xl font-semibold tracking-tight text-slate-950">{formatMoney(item.amount)}</p></div></button>
}

function RiskPanel({ item, documents }: { item: ApprovalItem; documents: FinanceDocument[] }) { const risk = assessRisk(item.document, documents); return <div className={`rounded-2xl border p-4 ${risk.level === "high" ? "border-rose-200 bg-rose-50" : "border-indigo-100 bg-indigo-50/70"}`}><div className="flex items-center justify-between"><div className="flex items-center gap-2 text-xs font-semibold text-slate-800">{risk.level === "high" ? <AlertTriangle className="size-4 text-rose-600" /> : <Sparkles className="size-4 text-indigo-600" />}MOR risk brief</div><RiskBadge score={risk.score} level={risk.level} /></div><p className="mt-2 text-xs text-slate-600">{risk.summary}</p><ul className="mt-3 space-y-1.5">{risk.reasons.map((reason) => <li key={reason} className="flex gap-2 text-[11px] text-slate-500"><span className="mt-1.5 size-1 shrink-0 rounded-full bg-slate-400" />{reason}</li>)}</ul></div> }
function RiskBadge({ score, level }: { score: number; level: "low" | "medium" | "high" }) { return <span className={`rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider ${level === "high" ? "bg-rose-50 text-rose-700" : level === "medium" ? "bg-amber-50 text-amber-700" : "bg-emerald-50 text-emerald-700"}`}>{score}% · {level} risk</span> }
function QueueMetric({ label, value, icon }: { label: string; value: string; icon: React.ReactNode }) { return <div className="flex items-center gap-4 rounded-2xl border border-slate-200/80 bg-white p-4"><div className="flex size-10 items-center justify-center rounded-xl bg-slate-100 text-slate-600 [&_svg]:size-[18px]">{icon}</div><div><p className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400">{label}</p><p className="mt-0.5 text-xl font-semibold">{value}</p></div></div> }
function EmptyQueue() { return <div className="flex min-h-[420px] flex-col items-center justify-center rounded-3xl border border-slate-200/80 bg-white px-6 text-center shadow-sm"><div className="relative flex size-20 items-center justify-center rounded-3xl bg-emerald-50 text-emerald-600"><ShieldCheck className="size-9" /><span className="absolute right-0 top-0 flex size-6 items-center justify-center rounded-full border-4 border-white bg-emerald-500 text-white"><Check className="size-3" /></span></div><h2 className="mt-6 text-xl font-semibold tracking-tight">You’re all caught up</h2><p className="mt-2 max-w-md text-sm leading-6 text-slate-500">There are no financial documents waiting for your approval in this vertical.</p></div> }
