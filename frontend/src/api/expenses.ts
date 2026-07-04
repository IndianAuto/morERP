import api from "@/lib/api"

export type Expense = {
  id: number
  document_number: string
  title: string
  amount: string
  status: "draft" | "pending" | "approved" | "rejected" | "cancelled"
  category?: string
  vendor?: string
  expense_date: string
  created_at: string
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

export async function createExpense(payload: NewExpense): Promise<Expense> {
  const { data } = await api.post("/expenses/", payload)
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
