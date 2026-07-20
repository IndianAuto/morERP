import { useCallback, useEffect, useState } from "react"
import { useDropzone } from "react-dropzone"
import type { AxiosError } from "axios"
import { ImagePlus, Loader2, Trash2, UploadCloud } from "lucide-react"
import { toast } from "sonner"

import { createExpense, submitExpense, type NewExpense } from "@/api/expenses"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "@/lib/utils"

type Receipt = { file: File; preview: string }

const CATEGORIES = ["Travel", "Meals", "Software", "Office", "Utilities", "Other"]

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function errorMessage(e: unknown, fallback: string) {
  const ax = e as AxiosError<Record<string, unknown>>
  const data = ax?.response?.data
  if (data && typeof data === "object") {
    if (typeof data.detail === "string") return data.detail
    return Object.entries(data)
      .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : v}`)
      .join(" · ")
  }
  return fallback
}

export function ExpenseForm({ onChanged }: { onChanged?: () => void }) {
  const [receipts, setReceipts] = useState<Receipt[]>([])
  const [category, setCategory] = useState("")
  const [submitting, setSubmitting] = useState(false)

  const onDrop = useCallback((accepted: File[], rejected: unknown[]) => {
    if (rejected.length) {
      toast.error("Some files were rejected", {
        description: "Use PDF or common receipt images up to 10 MB.",
      })
    }
    setReceipts((prev) => [
      ...prev,
      ...accepted.map((file) => ({ file, preview: URL.createObjectURL(file) })),
    ])
  }, [])

  const { getRootProps, getInputProps, isDragActive, open } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"], "image/*": [".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif", ".tif", ".tiff"] },
    maxSize: 10 * 1024 * 1024,
    noClick: true,
  })

  useEffect(() => {
    return () => receipts.forEach((r) => URL.revokeObjectURL(r.preview))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const removeReceipt = (index: number) => {
    setReceipts((prev) => {
      URL.revokeObjectURL(prev[index].preview)
      return prev.filter((_, i) => i !== index)
    })
  }

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>, thenSubmit: boolean) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    const payload: NewExpense = {
      title: String(fd.get("title") ?? ""),
      amount: String(fd.get("amount") ?? ""),
      category,
      vendor: String(fd.get("vendor") ?? ""),
      expense_date: String(fd.get("expense_date") ?? ""),
      description: String(fd.get("description") ?? ""),
    }

    setSubmitting(true)
    try {
      const created = await createExpense(payload, receipts.map((receipt) => receipt.file))
      if (thenSubmit) {
        const submitted = await submitExpense(created.id)
        toast.success("Expense submitted for approval", {
          description: `${submitted.document_number} · ${submitted.status}`,
        })
      } else {
        toast.success("Expense saved as draft", {
          description: receipts.length > 0 ? `${receipts.length} receipt(s) securely attached.` : "Draft created.",
        })
      }
      onChanged?.()
    } catch (err) {
      toast.error("Could not save expense", { description: errorMessage(err, "Please try again.") })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Card className="w-full max-w-2xl border-0 shadow-none">
      <CardHeader>
        <CardTitle>New Expense</CardTitle>
        <CardDescription>
          Capture the details and drop your receipts — we&apos;ll route it for approval.
        </CardDescription>
      </CardHeader>

      <form onSubmit={(e) => handleSubmit(e, true)}>
        <CardContent className="space-y-6">
          <div className="grid gap-6 sm:grid-cols-2">
            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="title">Title</Label>
              <Input id="title" name="title" placeholder="e.g. Client dinner" required />
            </div>

            <div className="space-y-2">
              <Label htmlFor="amount">Amount</Label>
              <div className="relative">
                <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm text-muted-foreground">
                  ₹
                </span>
                <Input
                  id="amount"
                  name="amount"
                  type="number"
                  inputMode="decimal"
                  step="0.01"
                  min="0"
                  placeholder="0.00"
                  className="pl-7"
                  required
                />
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="category">Category</Label>
              <Select name="category" value={category} onValueChange={setCategory}>
                <SelectTrigger id="category" className="w-full">
                  <SelectValue placeholder="Select a category" />
                </SelectTrigger>
                <SelectContent>
                  {CATEGORIES.map((c) => (
                    <SelectItem key={c} value={c.toLowerCase()}>
                      {c}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="vendor">Vendor</Label>
              <Input id="vendor" name="vendor" placeholder="Who was paid?" />
            </div>

            <div className="space-y-2">
              <Label htmlFor="expense_date">Date</Label>
              <Input id="expense_date" name="expense_date" type="date" required />
            </div>

            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="description">Notes</Label>
              <Textarea
                id="description"
                name="description"
                placeholder="Optional context for the approver…"
                rows={3}
              />
            </div>
          </div>

          {/* Receipts drag-and-drop */}
          <div className="space-y-3">
            <Label>Receipts</Label>
            <div
              {...getRootProps()}
              className={cn(
                "flex flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors",
                isDragActive
                  ? "border-primary bg-primary/5"
                  : "border-input bg-muted/30 hover:bg-muted/50",
              )}
            >
              <input {...getInputProps()} />
              <div className="flex size-11 items-center justify-center rounded-full bg-background shadow-xs">
                <UploadCloud
                  className={cn(
                    "size-5",
                    isDragActive ? "text-primary" : "text-muted-foreground",
                  )}
                />
              </div>
              <div className="text-sm">
                <span className="font-medium">
                  {isDragActive ? "Drop the receipts here" : "Drag & drop receipts"}
                </span>
                <p className="text-muted-foreground">PDF, PNG, JPG, WebP, HEIC or TIFF up to 10 MB</p>
              </div>
              <Button type="button" variant="outline" size="sm" onClick={open} className="mt-1">
                <ImagePlus className="size-4" />
                Browse files
              </Button>
            </div>

            {receipts.length > 0 && (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                {receipts.map((receipt, index) => (
                  <div
                    key={receipt.preview}
                    className="group relative overflow-hidden rounded-lg border bg-muted"
                  >
                    {receipt.file.type === "application/pdf" ? <div className="flex aspect-video items-center justify-center bg-rose-50 text-xs font-bold text-rose-600">PDF receipt</div> : <img src={receipt.preview} alt={receipt.file.name} className="aspect-video w-full object-cover" />}
                    <button
                      type="button"
                      onClick={() => removeReceipt(index)}
                      className="absolute right-1.5 top-1.5 rounded-md bg-background/80 p-1.5 text-destructive opacity-0 shadow-xs backdrop-blur transition-opacity group-hover:opacity-100"
                      aria-label={`Remove ${receipt.file.name}`}
                    >
                      <Trash2 className="size-4" />
                    </button>
                    <div className="truncate px-2 py-1.5 text-xs text-muted-foreground">
                      {receipt.file.name} · {formatBytes(receipt.file.size)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </CardContent>

        <CardFooter className="justify-end gap-2">
          <Button
            type="submit"
            variant="outline"
            disabled={submitting}
            onClick={(e) => {
              // Save as draft: same form, but skip the submit step.
              const form = (e.currentTarget as HTMLButtonElement).form
              if (form)
                handleSubmit(
                  { preventDefault: () => {}, currentTarget: form } as unknown as React.FormEvent<HTMLFormElement>,
                  false,
                )
              e.preventDefault()
            }}
          >
            Save draft
          </Button>
          <Button type="submit" disabled={submitting}>
            {submitting && <Loader2 className="size-4 animate-spin" />}
            Save &amp; submit
          </Button>
        </CardFooter>
      </form>
    </Card>
  )
}
