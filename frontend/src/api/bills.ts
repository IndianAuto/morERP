import api from "@/lib/api"

export type DocumentAttachment = { id: number; original_name: string; content_type: string; created_at: string }

export type Bill = {
  id: number
  document_number: string
  vendor_name: string
  reference?: string
  amount: string
  status: "draft" | "pending" | "approved" | "rejected" | "cancelled"
  bill_date: string
  due_date: string
  submitted_at?: string | null
  decided_at?: string | null
  created_at: string
  attachments: DocumentAttachment[]
}

export type NewBill = {
  vendor_name: string
  reference?: string
  amount: string
  bill_date: string
  due_date: string
}

export type ExtractedBill = {
  vendor_name: string
  amount: string
  reference: string
  bill_date: string
  due_date: string
  currency: string
  confidence: number
  warnings: string[]
}

export async function extractBill(document: File): Promise<ExtractedBill> {
  const payload = new FormData()
  payload.append("document", document)
  const { data } = await api.post("/bills/extract/", payload, {
    headers: { "Content-Type": "multipart/form-data" },
  })
  return data
}

export async function listBills(): Promise<Bill[]> {
  const { data } = await api.get("/bills/")
  return data
}

export async function createBill(payload: NewBill, attachments: File[] = []): Promise<Bill> {
  const body = attachments.length ? toMultipart(payload, attachments) : payload
  const { data } = await api.post("/bills/", body, attachments.length ? { headers: { "Content-Type": "multipart/form-data" } } : undefined)
  return data
}

export async function submitBill(id: number): Promise<Bill> {
  const { data } = await api.post(`/bills/${id}/submit/`, {})
  return data
}

export async function approveBill(id: number): Promise<Bill> {
  const { data } = await api.post(`/bills/${id}/approve/`, {})
  return data
}

export async function rejectBill(id: number, comment = ""): Promise<Bill> {
  const { data } = await api.post(`/bills/${id}/reject/`, { comment })
  return data
}

export async function viewBillAttachment(billId: number, attachment: DocumentAttachment) {
  const { data } = await api.get(`/bills/${billId}/attachments/${attachment.id}/`, { responseType: "blob" })
  openBlob(data, attachment.original_name)
}

function toMultipart(payload: NewBill, attachments: File[]) {
  const body = new FormData()
  Object.entries(payload).forEach(([key, value]) => body.append(key, value ?? ""))
  attachments.forEach((file) => body.append("attachments", file))
  return body
}

function openBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement("a")
  anchor.href = url; anchor.target = "_blank"; anchor.rel = "noopener"; anchor.title = filename
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
}
