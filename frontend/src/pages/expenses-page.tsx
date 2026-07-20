import { useEffect, useMemo, useState } from "react"
import { ArrowUpRight, Filter, Paperclip, Plus, ReceiptText, Search } from "lucide-react"

import { listExpenses, submitExpense, viewExpenseAttachment, type Expense } from "@/api/expenses"
import { AttachmentList } from "@/components/attachment-list"
import { ExpenseForm } from "@/components/expense-form"
import { PageHeader } from "@/components/page-header"
import { StatusPill } from "@/components/status-pill"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { formatDate, formatMoney } from "@/lib/format"
import { toast } from "sonner"

export function ExpensesPage() {
  const [rows, setRows] = useState<Expense[]>([])
  const [loading, setLoading] = useState(true)
  const [query, setQuery] = useState("")
  const [status, setStatus] = useState("all")
  const [createOpen, setCreateOpen] = useState(false)
  const [attachmentExpense, setAttachmentExpense] = useState<Expense | null>(null)

  const load = () => { setLoading(true); listExpenses().then(setRows).catch(() => toast.error("Could not load expenses")).finally(() => setLoading(false)) }
  useEffect(load, [])
  const filtered = useMemo(() => rows.filter((row) => (status === "all" || row.status === status) && `${row.title} ${row.vendor} ${row.document_number}`.toLowerCase().includes(query.toLowerCase())), [rows, query, status])
  const total = filtered.reduce((sum, row) => sum + Number(row.amount), 0)

  async function submitDraft(row: Expense) {
    try { await submitExpense(row.id); toast.success("Expense submitted", { description: row.title }); load() } catch { toast.error("Could not submit expense") }
  }

  return <div className="space-y-7">
    <PageHeader eyebrow="Spend management" title="Expenses" description="Capture employee spend, keep receipts together and move every claim through the right approval path." action={<Button onClick={() => setCreateOpen(true)} className="h-11 rounded-xl bg-indigo-600 px-5 shadow-lg shadow-indigo-200 hover:bg-indigo-700"><Plus />New expense</Button>} />
    <div className="grid gap-3 sm:grid-cols-3"><Mini label="Visible spend" value={formatMoney(total)} /><Mini label="Documents" value={String(filtered.length).padStart(2,"0")} /><Mini label="Awaiting approval" value={String(rows.filter((r) => r.status === "pending").length).padStart(2,"0")} accent /></div>
    <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
      <div className="flex flex-col gap-3 border-b border-slate-100 p-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
        <div className="relative w-full sm:max-w-sm"><Search className="absolute left-3 top-2.5 size-4 text-slate-400" /><Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search title, vendor or number" className="h-10 rounded-xl border-slate-200 bg-slate-50 pl-9 shadow-none" /></div>
        <div className="flex items-center gap-2"><Filter className="size-4 text-slate-400" /><select value={status} onChange={(e) => setStatus(e.target.value)} className="h-10 rounded-xl border border-slate-200 bg-white px-3 text-sm text-slate-600 outline-none"><option value="all">All statuses</option><option value="draft">Draft</option><option value="pending">Awaiting approval</option><option value="approved">Approved</option><option value="rejected">Rejected</option></select></div>
      </div>
      <div className="hidden grid-cols-[1.5fr_1fr_0.8fr_0.9fr_auto] gap-4 border-b border-slate-100 bg-slate-50/70 px-5 py-3 text-[10px] font-bold uppercase tracking-[0.12em] text-slate-400 md:grid"><span>Expense</span><span>Vendor</span><span>Date</span><span>Amount</span><span>Status</span></div>
      {loading ? <TableSkeleton /> : filtered.length === 0 ? <Empty onCreate={() => setCreateOpen(true)} /> : <div className="divide-y divide-slate-100">{filtered.map((row) => <div key={row.id} className="grid gap-3 px-5 py-4 transition hover:bg-slate-50/60 md:grid-cols-[1.5fr_1fr_0.8fr_0.9fr_auto] md:items-center md:gap-4"><div className="flex min-w-0 items-center gap-3"><div className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600"><ReceiptText className="size-[18px]" /></div><div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-800">{row.title}</p><p className="mt-0.5 text-xs text-slate-400">{row.document_number || `Draft #${row.id}`} · <span className="capitalize">{row.category || "Uncategorised"}</span></p></div></div><p className="text-sm text-slate-500">{row.vendor || "—"}</p><p className="text-sm text-slate-500">{formatDate(row.expense_date)}</p><p className="text-sm font-semibold text-slate-900">{formatMoney(row.amount)}</p><div className="flex items-center justify-between gap-2 md:justify-end"><StatusPill status={row.status} />{row.attachments.length > 0 && <Button variant="ghost" size="icon-sm" title={`View ${row.attachments.length} attachment(s)`} onClick={() => setAttachmentExpense(row)}><Paperclip /></Button>}{row.status === "draft" && <Button variant="ghost" size="icon-sm" title="Submit expense" onClick={() => submitDraft(row)}><ArrowUpRight /></Button>}</div></div>)}</div>}
    </section>
    <Dialog open={createOpen} onOpenChange={setCreateOpen}><DialogContent className="max-h-[92svh] overflow-y-auto p-0 sm:max-w-2xl"><DialogHeader className="sr-only"><DialogTitle>New expense</DialogTitle><DialogDescription>Create a new expense claim</DialogDescription></DialogHeader><ExpenseForm onChanged={() => { setCreateOpen(false); load() }} /></DialogContent></Dialog>
    <Dialog open={!!attachmentExpense} onOpenChange={(open) => { if (!open) setAttachmentExpense(null) }}><DialogContent className="sm:max-w-lg"><DialogHeader><DialogTitle>Expense attachments</DialogTitle><DialogDescription>{attachmentExpense?.title}</DialogDescription></DialogHeader>{attachmentExpense && <AttachmentList attachments={attachmentExpense.attachments} onOpen={(attachment) => viewExpenseAttachment(attachmentExpense.id, attachment)} />}</DialogContent></Dialog>
  </div>
}

function Mini({ label, value, accent=false }: { label:string; value:string; accent?:boolean }) { return <div className={`rounded-2xl border p-4 ${accent ? "border-amber-200 bg-amber-50/70" : "border-slate-200/80 bg-white"}`}><p className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400">{label}</p><p className={`mt-1 text-xl font-semibold tracking-tight ${accent ? "text-amber-800" : "text-slate-900"}`}>{value}</p></div> }
function TableSkeleton(){return <div className="divide-y divide-slate-100">{[1,2,3,4].map(i=><div key={i} className="flex items-center gap-4 px-5 py-5"><div className="size-10 animate-pulse rounded-xl bg-slate-100"/><div className="flex-1"><div className="h-3 w-40 animate-pulse rounded bg-slate-100"/><div className="mt-2 h-2 w-24 animate-pulse rounded bg-slate-100"/></div><div className="h-7 w-24 animate-pulse rounded-full bg-slate-100"/></div>)}</div>}
function Empty({onCreate}:{onCreate:()=>void}){return <div className="flex min-h-72 flex-col items-center justify-center px-6 text-center"><div className="flex size-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600"><ReceiptText /></div><h3 className="mt-4 font-semibold text-slate-900">No expenses found</h3><p className="mt-1 max-w-sm text-sm text-slate-500">Create a claim or adjust your filters.</p><Button onClick={onCreate} variant="outline" className="mt-5 rounded-xl"><Plus />New expense</Button></div>}
