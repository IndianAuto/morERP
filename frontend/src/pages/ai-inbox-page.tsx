import { useCallback, useEffect, useMemo, useState } from "react"
import axios from "axios"
import { AlertTriangle, ArrowRight, Bot, Check, FileScan, FileText, IndianRupee, LoaderCircle, ScanLine, Sparkles, UploadCloud, WandSparkles } from "lucide-react"
import { useDropzone } from "react-dropzone"
import { Link } from "react-router-dom"
import { toast } from "sonner"

import { createBill, extractBill, listBills, type Bill } from "@/api/bills"
import { createExpense, listExpenses, type Expense } from "@/api/expenses"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { getSessionProfile } from "@/lib/auth"
import { assessRisk, combineDocuments, type FinanceDocument } from "@/lib/finance-intelligence"
import { formatDate, formatMoney } from "@/lib/format"
import { cn } from "@/lib/utils"

type QueueMode = "attention" | "risk" | "overdue"
type ExtractedDraft = {
  file: File
  kind: "bill" | "expense"
  vendor: string
  amount: string
  reference: string
  billDate: string
  dueDate: string
  currency: string
  confidence: number
  warnings: string[]
}

export function AiInboxPage() {
  const [expenses, setExpenses] = useState<Expense[]>([])
  const [bills, setBills] = useState<Bill[]>([])
  const [loading, setLoading] = useState(true)
  const [processing, setProcessing] = useState(false)
  const [draft, setDraft] = useState<ExtractedDraft | null>(null)
  const [saving, setSaving] = useState(false)
  const [queueMode, setQueueMode] = useState<QueueMode>("attention")
  const profile = getSessionProfile()
  const activeVertical = profile.verticals.find((vertical) => vertical.id === profile.active_vertical_id)

  const load = useCallback(() => {
    setLoading(true)
    Promise.allSettled([listExpenses(), listBills()]).then(([expenseResult, billResult]) => {
      if (expenseResult.status === "fulfilled") setExpenses(expenseResult.value)
      if (billResult.status === "fulfilled") setBills(billResult.value)
    }).finally(() => setLoading(false))
  }, [])
  useEffect(load, [load])

  const documents = useMemo(() => combineDocuments(expenses, bills), [expenses, bills])
  const attention = useMemo(() => documents.filter((row) => row.status === "pending" || row.status === "draft"), [documents])
  const flagged = useMemo(() => documents.filter((row) => assessRisk(row, documents, activeVertical?.code).level !== "low"), [documents, activeVertical?.code])
  const overdueDocuments = useMemo(() => documents.filter((row) => row.kind === "bill" && row.status !== "approved" && row.dueDate && new Date(row.dueDate) < new Date()), [documents])
  const visibleDocuments = (queueMode === "risk" ? flagged : queueMode === "overdue" ? overdueDocuments : attention).slice(0, 6)

  const onDrop = useCallback(async (accepted: File[]) => {
    const file = accepted[0]
    if (!file) return
    setProcessing(true)
    try {
      const extracted = await extractBill(file)
      const today = new Date()
      const due = new Date(today); due.setDate(due.getDate() + 30)
      setDraft({
        file,
        kind: file.type.startsWith("image/") ? "expense" : "bill",
        vendor: extracted.vendor_name,
        amount: extracted.amount,
        reference: extracted.reference,
        billDate: extracted.bill_date || isoDate(today),
        dueDate: extracted.due_date || isoDate(due),
        currency: extracted.currency,
        confidence: extracted.confidence,
        warnings: extracted.warnings,
      })
      toast.success("Document ready for review", { description: `${Math.round(extracted.confidence * 100)}% of key fields found.` })
    } catch (error) {
      const detail = axios.isAxiosError(error) ? readableApiError(error.response?.data) : undefined
      toast.error("The document could not be read", { description: detail || "Try a supported receipt file under 10 MB." })
    } finally { setProcessing(false) }
  }, [])
  const onDropRejected = useCallback(() => toast.error("That file is not supported", { description: "Use PDF, PNG, JPG, WebP, HEIC/HEIF, or TIFF under 10 MB." }), [])
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    onDropRejected,
    accept: { "application/pdf": [".pdf"], "image/*": [".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif", ".tif", ".tiff"] },
    maxFiles: 1,
    maxSize: 10 * 1024 * 1024,
  })

  const draftReady = !!draft && !!draft.vendor.trim() && Number(draft.amount) > 0 && !!draft.billDate && (draft.kind === "expense" || !!draft.dueDate)
  async function saveDraft() {
    if (!draftReady || !draft) return
    setSaving(true)
    try {
      const currencySuffix = draft.currency !== "INR" ? ` - ${draft.currency}` : ""
      if (draft.kind === "bill") {
        await createBill({ vendor_name: draft.vendor, amount: draft.amount, reference: `${draft.reference}${currencySuffix}`.slice(0, 128), bill_date: draft.billDate, due_date: draft.dueDate }, [draft.file])
      } else {
        await createExpense({ title: draft.vendor || "Uploaded receipt", vendor: draft.vendor, amount: draft.amount, expense_date: draft.billDate, category: "other", description: `${draft.reference}${currencySuffix}`.slice(0, 500) }, [draft.file])
      }
      toast.success(`${draft.kind === "bill" ? "Bill" : "Expense"} draft created`, { description: "The source document is attached for the uploader and approvers." })
      setDraft(null); load()
    } catch (error) {
      const detail = axios.isAxiosError(error) ? readableApiError(error.response?.data) : undefined
      toast.error("The draft could not be created", { description: detail || "Check the fields and try again." })
    } finally { setSaving(false) }
  }

  const queueTitle = queueMode === "risk" ? "Flagged for review" : queueMode === "overdue" ? "Past due" : "What needs attention"
  const emptyCopy = queueMode === "risk" ? "No medium or high-risk documents were found." : queueMode === "overdue" ? "No unpaid bills are past due." : "There are no draft or pending documents right now."

  return <div className="space-y-6">
    <section className="relative overflow-hidden rounded-[30px] bg-[#101827] px-5 py-8 text-white shadow-2xl shadow-slate-300/50 sm:px-8 lg:px-10">
      <div className="absolute -right-16 -top-24 size-72 rounded-full bg-indigo-500/25 blur-3xl" /><div className="absolute bottom-0 right-1/3 size-48 rounded-full bg-violet-500/10 blur-3xl" />
      <div className="relative grid items-center gap-8 lg:grid-cols-[1fr_0.85fr]"><div><div className="inline-flex items-center gap-2 rounded-full border border-indigo-300/15 bg-indigo-400/10 px-3 py-1.5 text-[10px] font-bold uppercase tracking-[0.16em] text-indigo-200"><Sparkles className="size-3.5" />AI finance inbox</div><h1 className="mt-5 max-w-2xl text-3xl font-semibold tracking-[-0.035em] sm:text-4xl">Drop it here.<br /><span className="text-slate-400">The paperwork starts itself.</span></h1><p className="mt-4 max-w-xl text-sm leading-6 text-slate-400">Upload bills or receipt images. MOR keeps the source, extracts what it can, and routes the draft for human review.</p><div className="mt-6 flex flex-wrap gap-2"><Button asChild className="h-11 rounded-xl bg-indigo-500 px-5 hover:bg-indigo-400"><Link to="/ask"><Bot />Ask your business</Link></Button><Button asChild variant="outline" className="h-11 rounded-xl border-white/10 bg-white/5 px-5 text-white hover:bg-white/10 hover:text-white"><Link to="/approvals">Open decisions<ArrowRight /></Link></Button></div></div>
        <div {...getRootProps()} className={cn("group cursor-pointer rounded-[24px] border border-dashed p-4 transition sm:p-5", isDragActive ? "border-indigo-300 bg-indigo-400/15" : "border-white/15 bg-white/[0.055] hover:border-indigo-300/50 hover:bg-white/[0.08]")}><input {...getInputProps()} /><div className="flex min-h-48 flex-col items-center justify-center rounded-2xl border border-white/[0.06] bg-[#0d1422]/60 px-5 text-center">{processing ? <><LoaderCircle className="size-8 animate-spin text-indigo-300" /><p className="mt-4 text-sm font-semibold">Reading document…</p><p className="mt-1 text-xs text-slate-500">Preparing a reviewable draft</p></> : <><div className="relative flex size-14 items-center justify-center rounded-2xl bg-indigo-400/10 text-indigo-300"><UploadCloud className="size-6" /><ScanLine className="absolute -right-1 -top-1 size-4 text-violet-300" /></div><p className="mt-4 text-sm font-semibold">Drop a bill or receipt</p><p className="mt-1 text-xs text-slate-500">PDF or common receipt image · up to 10 MB</p><span className="mt-4 rounded-lg bg-white/5 px-3 py-1.5 text-[10px] font-semibold text-slate-400">or click to browse</span></>}</div></div>
      </div>
    </section>

    <div className="grid gap-4 sm:grid-cols-3"><SignalCard active={queueMode === "attention"} onClick={() => setQueueMode("attention")} icon={<WandSparkles />} label="Documents in motion" value={loading ? "—" : String(attention.length).padStart(2, "0")} note="Draft or pending" tone="indigo" /><SignalCard active={queueMode === "risk"} onClick={() => setQueueMode("risk")} icon={<AlertTriangle />} label="Risk flags" value={loading ? "—" : String(flagged.length).padStart(2, "0")} note="Click to inspect" tone="amber" /><SignalCard active={queueMode === "overdue"} onClick={() => setQueueMode("overdue")} icon={<IndianRupee />} label="Overdue bills" value={loading ? "—" : String(overdueDocuments.length).padStart(2, "0")} note="Click to inspect" tone="rose" /></div>

    <div className="grid gap-5 xl:grid-cols-[1.4fr_0.8fr]">
      <section className="overflow-hidden rounded-[24px] border border-slate-200/80 bg-white shadow-sm"><div className="flex items-center justify-between border-b border-slate-100 px-5 py-4 sm:px-6"><div><p className="text-[10px] font-bold uppercase tracking-[0.16em] text-indigo-500">Smart queue</p><h2 className="mt-1 font-semibold tracking-tight text-slate-900">{queueTitle}</h2></div>{queueMode === "attention" && <Button asChild variant="ghost" size="sm" className="text-indigo-600"><Link to="/approvals">View approvals<ArrowRight /></Link></Button>}</div>
        {loading ? <div className="h-72 animate-pulse bg-slate-50" /> : visibleDocuments.length === 0 ? <div className="flex min-h-72 flex-col items-center justify-center px-6 text-center"><div className="flex size-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600"><Check /></div><h3 className="mt-4 font-semibold">Nothing to review</h3><p className="mt-1 text-sm text-slate-500">{emptyCopy}</p></div> : <div className="divide-y divide-slate-100">{visibleDocuments.map((item) => <DocumentRow key={item.key} item={item} documents={documents} verticalCode={activeVertical?.code} />)}</div>}
      </section>
      <RiskWatch documents={documents} flagged={flagged.slice(0, 3)} verticalCode={activeVertical?.code} onShowAll={() => setQueueMode("risk")} />
    </div>

    <Dialog open={!!draft} onOpenChange={(open) => { if (!open) setDraft(null) }}><DialogContent className="sm:max-w-xl">{draft && <><DialogHeader><DialogTitle className="flex items-center gap-2"><Sparkles className="size-5 text-indigo-600" />Review uploaded document</DialogTitle><DialogDescription>{draft.file.name} · {Math.round(draft.confidence * 100)}% of key fields found. The original file will be attached.</DialogDescription></DialogHeader><div className="grid grid-cols-2 gap-2 rounded-xl bg-slate-100 p-1"><button onClick={() => setDraft({ ...draft, kind: "bill" })} className={cn("rounded-lg px-3 py-2 text-xs font-semibold transition", draft.kind === "bill" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-500")}>Vendor bill</button><button onClick={() => setDraft({ ...draft, kind: "expense" })} className={cn("rounded-lg px-3 py-2 text-xs font-semibold transition", draft.kind === "expense" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-500")}>Expense / receipt</button></div>{draft.warnings.length > 0 && <div className="space-y-1 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-800">{draft.warnings.map((warning) => <p key={warning}>• {warning}</p>)}</div>}<div className="grid gap-4 sm:grid-cols-2"><Field label="Vendor" value={draft.vendor} onChange={(vendor) => setDraft({ ...draft, vendor })} error={!draft.vendor.trim() ? "Enter the vendor name" : undefined} /><Field label={`Amount (${draft.currency})`} type="number" value={draft.amount} onChange={(amount) => setDraft({ ...draft, amount })} error={Number(draft.amount) <= 0 ? "Enter the total to continue" : undefined} /><Field label="Reference" value={draft.reference} onChange={(reference) => setDraft({ ...draft, reference })} /><Field label={draft.kind === "bill" ? "Bill date" : "Expense date"} type="date" value={draft.billDate} onChange={(billDate) => setDraft({ ...draft, billDate })} />{draft.kind === "bill" && <Field label="Due date" type="date" value={draft.dueDate} onChange={(dueDate) => setDraft({ ...draft, dueDate })} />}</div><Button onClick={saveDraft} disabled={saving || !draftReady} className="h-11 w-full rounded-xl bg-indigo-600 hover:bg-indigo-700">{saving ? <LoaderCircle className="animate-spin" /> : draftReady ? <Check /> : <AlertTriangle />}{saving ? "Creating draft…" : draftReady ? `Create ${draft.kind} draft with attachment` : "Complete required fields"}</Button></>}</DialogContent></Dialog>
  </div>
}

function DocumentRow({ item, documents, verticalCode }: { item: FinanceDocument; documents: FinanceDocument[]; verticalCode?: string }) { const risk = assessRisk(item, documents, verticalCode); return <Link to={item.status === "pending" ? "/approvals" : item.kind === "bill" ? "/bills" : "/expenses"} className="grid grid-cols-[auto_1fr_auto] items-center gap-3 px-5 py-4 transition hover:bg-slate-50 sm:gap-4 sm:px-6"><div className={cn("flex size-11 items-center justify-center rounded-2xl", item.kind === "bill" ? "bg-violet-50 text-violet-600" : "bg-indigo-50 text-indigo-600")}>{item.kind === "bill" ? <FileText className="size-5" /> : <FileScan className="size-5" />}</div><div className="min-w-0"><div className="flex items-center gap-2"><p className="truncate text-sm font-semibold text-slate-800">{item.title}</p><RiskBadge level={risk.level} /></div><p className="mt-1 truncate text-xs text-slate-400">{item.number || "New draft"} · {risk.reasons.join(" · ")}</p></div><div className="text-right"><p className="text-sm font-semibold text-slate-900">{formatMoney(item.amount)}</p><p className="mt-1 text-[10px] text-slate-400">{formatDate(item.date)}</p></div></Link> }
function RiskWatch({ documents, flagged, verticalCode, onShowAll }: { documents: FinanceDocument[]; flagged: FinanceDocument[]; verticalCode?: string; onShowAll: () => void }) { return <aside className="rounded-[24px] border border-slate-200/80 bg-white p-5 shadow-sm sm:p-6"><div className="flex items-center justify-between"><div><p className="text-[10px] font-bold uppercase tracking-[0.16em] text-amber-600">Live risk watch</p><h2 className="mt-1 text-lg font-semibold tracking-tight">Why documents are flagged</h2></div><AlertTriangle className="size-5 text-amber-500" /></div>{flagged.length ? <div className="mt-5 space-y-3">{flagged.map((item) => { const risk = assessRisk(item, documents, verticalCode); return <Link key={item.key} to={item.status === "pending" ? "/approvals" : item.kind === "bill" ? "/bills" : "/expenses"} className="block rounded-2xl border border-slate-100 bg-slate-50 p-3 transition hover:border-amber-200 hover:bg-amber-50/50"><div className="flex items-center justify-between gap-3"><p className="truncate text-xs font-semibold text-slate-800">{item.title}</p><span className="text-[10px] font-bold text-amber-700">{risk.score}%</span></div><p className="mt-1.5 text-[11px] leading-4 text-slate-500">{risk.reasons[0]}</p></Link> })}<Button variant="ghost" size="sm" onClick={onShowAll} className="w-full text-amber-700">Inspect all flags<ArrowRight /></Button></div> : <div className="flex min-h-52 flex-col items-center justify-center text-center"><Check className="size-7 text-emerald-500" /><p className="mt-3 text-sm font-medium text-slate-700">No active risk flags</p><p className="mt-1 text-xs text-slate-400">New signals will appear here with a reason.</p></div>}</aside> }
function isoDate(date: Date) { return date.toISOString().slice(0, 10) }
function RiskBadge({ level }: { level: "low" | "medium" | "high" }) { return <span className={cn("rounded-full px-2 py-0.5 text-[9px] font-bold uppercase tracking-wide", level === "high" ? "bg-rose-50 text-rose-600" : level === "medium" ? "bg-amber-50 text-amber-700" : "bg-emerald-50 text-emerald-600")}>{level} risk</span> }
function SignalCard({ icon, label, value, note, tone, active, onClick }: { icon: React.ReactNode; label: string; value: string; note: string; tone: "indigo" | "amber" | "rose"; active: boolean; onClick: () => void }) { const tones = { indigo: "bg-indigo-50 text-indigo-600", amber: "bg-amber-50 text-amber-600", rose: "bg-rose-50 text-rose-600" }; return <button onClick={onClick} className={cn("flex items-center gap-4 rounded-2xl border bg-white p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-md", active ? "border-indigo-300 ring-2 ring-indigo-100" : "border-slate-200/80")}><div className={cn("flex size-11 items-center justify-center rounded-2xl [&_svg]:size-5", tones[tone])}>{icon}</div><div><p className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400">{label}</p><div className="mt-0.5 flex items-baseline gap-2"><p className="text-xl font-semibold">{value}</p><span className="text-[10px] text-slate-400">{note}</span></div></div></button> }
function Field({ label, value, onChange, type = "text", error }: { label: string; value: string; onChange: (value: string) => void; type?: string; error?: string }) { return <label className="space-y-1.5 text-xs font-semibold text-slate-600"><span>{label}</span><Input type={type} value={value} onChange={(event) => onChange(event.target.value)} aria-invalid={!!error} className="h-10 rounded-xl" />{error && <span className="block text-[10px] font-medium text-amber-700">{error}</span>}</label> }
function readableApiError(data: unknown) { if (typeof data === "string") return data; if (!data || typeof data !== "object") return undefined; const first = Object.values(data as Record<string, unknown>)[0]; return Array.isArray(first) ? String(first[0]) : typeof first === "string" ? first : undefined }
