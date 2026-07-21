import type { Bill } from "@/api/bills"
import type { Expense } from "@/api/expenses"
import { policyEdge } from "@/lib/approval-routing"
import { formatMoney } from "@/lib/format"

export type FinanceDocument = {
  key: string
  id: number
  kind: "expense" | "bill"
  title: string
  subtitle: string
  number: string
  amount: number
  status: Expense["status"]
  date: string
  dueDate?: string
}

export type RiskSignal = {
  score: number
  level: "low" | "medium" | "high"
  summary: string
  reasons: string[]
}

export function combineDocuments(expenses: Expense[], bills: Bill[]): FinanceDocument[] {
  return [
    ...expenses.map((row) => ({
      key: `expense-${row.id}`,
      id: row.id,
      kind: "expense" as const,
      title: row.title,
      subtitle: row.vendor || row.category || "Employee expense",
      number: row.document_number,
      amount: Number(row.amount),
      status: row.status,
      date: row.expense_date || row.created_at,
    })),
    ...bills.map((row) => ({
      key: `bill-${row.id}`,
      id: row.id,
      kind: "bill" as const,
      title: row.vendor_name,
      subtitle: row.reference || "Vendor bill",
      number: row.document_number,
      amount: Number(row.amount),
      status: row.status,
      date: row.bill_date || row.created_at,
      dueDate: row.due_date,
    })),
  ].sort((a, b) => +new Date(b.date) - +new Date(a.date))
}

export function assessRisk(document: FinanceDocument, all: FinanceDocument[], verticalCode?: string | null): RiskSignal {
  const reasons: string[] = []
  let score = 8

  if (document.amount >= 100000) { score += 48; reasons.push("Amount is above the ₹1 lakh review threshold") }
  else if (document.amount >= 25000) { score += 26; reasons.push("Amount is materially above routine spend") }
  else reasons.push("Amount is within the normal review range")

  const duplicate = all.some((candidate) => candidate.key !== document.key && candidate.amount === document.amount && candidate.title.toLowerCase() === document.title.toLowerCase())
  if (duplicate) { score += 38; reasons.push("Possible duplicate with the same counterparty and amount") }

  if (document.kind === "bill" && document.dueDate && new Date(document.dueDate) < new Date()) {
    score += 20
    reasons.push("Payment due date has passed")
  }
  if (!document.subtitle || document.subtitle === "Vendor bill" || document.subtitle === "Employee expense") {
    score += 12
    reasons.push("Supporting context is limited")
  }
  const edge = policyEdge(document.amount, verticalCode)
  if (edge) {
    score += 24
    reasons.unshift(`${formatMoney(edge.gap)} below the ${formatMoney(edge.threshold)} escalation threshold`)
  }

  score = Math.min(score, 98)
  const level = score >= 65 ? "high" : score >= 35 ? "medium" : "low"
  const summary = level === "high"
    ? "Pause for a closer review before deciding."
    : level === "medium"
      ? "A quick human check is recommended."
      : "No unusual signals were found in the available data."
  return { score, level, summary, reasons }
}

export type InsightAnswer = {
  eyebrow: string
  headline: string
  answer: string
  highlights: { label: string; value: string }[]
  followUps: string[]
}

export function answerFinanceQuestion(question: string, expenses: Expense[], bills: Bill[]): InsightAnswer {
  const query = question.toLowerCase()
  const expenseTotal = expenses.reduce((sum, row) => sum + Number(row.amount), 0)
  const billTotal = bills.reduce((sum, row) => sum + Number(row.amount), 0)
  const pending = [...expenses, ...bills].filter((row) => row.status === "pending")
  const overdue = bills.filter((row) => row.status !== "approved" && row.due_date && new Date(row.due_date) < new Date())
  const categories = expenses.reduce<Record<string, number>>((totals, row) => {
    const category = row.category || "Other"
    totals[category] = (totals[category] || 0) + Number(row.amount)
    return totals
  }, {})
  const topCategory = Object.entries(categories).sort((a, b) => b[1] - a[1])[0]

  if (query.includes("overdue") || query.includes("due")) {
    const exposure = overdue.reduce((sum, row) => sum + Number(row.amount), 0)
    return {
      eyebrow: "Payables insight",
      headline: overdue.length ? `${overdue.length} overdue bill${overdue.length === 1 ? "" : "s"}` : "No overdue bills",
      answer: overdue.length ? `${formatMoney(exposure)} is past its recorded due date and still needs resolution.` : "The current workspace has no unpaid vendor bills past their due date.",
      highlights: [{ label: "Overdue exposure", value: formatMoney(exposure) }, { label: "Open bills", value: String(bills.filter((row) => row.status !== "approved").length) }],
      followUps: ["What is waiting for approval?", "Show my total spend"],
    }
  }

  if (query.includes("categor") || query.includes("where") || query.includes("largest")) {
    return {
      eyebrow: "Spend analysis",
      headline: topCategory ? `${topCategory[0]} leads spend` : "Not enough category data yet",
      answer: topCategory ? `${formatMoney(topCategory[1])} has been recorded in ${topCategory[0]}, making it the largest expense category in this workspace.` : "Create categorized expenses and I’ll identify the largest drivers automatically.",
      highlights: Object.entries(categories).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([label, value]) => ({ label, value: formatMoney(value) })),
      followUps: ["What is waiting for approval?", "Are any bills overdue?"],
    }
  }

  if (query.includes("approval") || query.includes("waiting") || query.includes("pending")) {
    const amount = pending.reduce((sum, row) => sum + Number(row.amount), 0)
    return {
      eyebrow: "Decision queue",
      headline: `${pending.length} document${pending.length === 1 ? "" : "s"} waiting`,
      answer: pending.length ? `${formatMoney(amount)} is currently held in the approval workflow.` : "Nothing is waiting for approval in the active workspace.",
      highlights: [{ label: "Pending value", value: formatMoney(amount) }, { label: "Expenses", value: String(expenses.filter((row) => row.status === "pending").length) }, { label: "Bills", value: String(bills.filter((row) => row.status === "pending").length) }],
      followUps: ["Where is most of our money going?", "Are any bills overdue?"],
    }
  }

  return {
    eyebrow: "Workspace summary",
    headline: `${formatMoney(expenseTotal + billTotal)} recorded`,
    answer: `This workspace contains ${expenses.length} expense${expenses.length === 1 ? "" : "s"} and ${bills.length} vendor bill${bills.length === 1 ? "" : "s"}. ${pending.length} currently need a decision.`,
    highlights: [{ label: "Expenses", value: formatMoney(expenseTotal) }, { label: "Vendor bills", value: formatMoney(billTotal) }, { label: "Awaiting approval", value: String(pending.length) }],
    followUps: ["Where is most of our money going?", "What is waiting for approval?", "Are any bills overdue?"],
  }
}
