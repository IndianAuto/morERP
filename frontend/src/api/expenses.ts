import api from "@/lib/api"
import type { DocumentAttachment } from "@/api/bills"

export type Expense = {
  id: number
  document_number: string
  title: string
  amount: string
  status: "draft" | "pending" | "approved" | "rejected" | "cancelled"
  category?: string
  vendor?: string
  expense_date: string
  description?: string
  submitted_at?: string | null
  decided_at?: string | null
  created_at: string
  attachments: DocumentAttachment[]
}

export type NewExpense = {
  title: string
  amount: string
  category?: string
  vendor?: string
  expense_date: string
  description?: string
}

export async function listExpenses(): Promise<Expense[]> {
  const { data } = await api.get("/expenses/")
  return data
}

export async function createExpense(payload: NewExpense, attachments: File[] = []): Promise<Expense> {
  const body = attachments.length ? toMultipart(payload, attachments) : payload
  const { data } = await api.post("/expenses/", body, attachments.length ? { headers: { "Content-Type": "multipart/form-data" } } : undefined)
  return data
}

export async function submitExpense(id: number): Promise<Expense> {
  const { data } = await api.post(`/expenses/${id}/submit/`, {})
  return data
}

export async function approveExpense(id: number): Promise<Expense> {
  const { data } = await api.post(`/expenses/${id}/approve/`, {})
  return data
}

export async function rejectExpense(id: number, comment = ""): Promise<Expense> {
  const { data } = await api.post(`/expenses/${id}/reject/`, { comment })
  return data
}

export async function viewExpenseAttachment(expenseId: number, attachment: DocumentAttachment) {
  const { data } = await api.get(`/expenses/${expenseId}/attachments/${attachment.id}/`, { responseType: "blob" })
  const url = URL.createObjectURL(data)
  const anchor = document.createElement("a")
  anchor.href = url; anchor.target = "_blank"; anchor.rel = "noopener"; anchor.title = attachment.original_name
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

function toMultipart(payload: NewExpense, attachments: File[]) {
  const body = new FormData()
  Object.entries(payload).forEach(([key, value]) => body.append(key, value ?? ""))
  attachments.forEach((file) => body.append("attachments", file))
  return body
}
