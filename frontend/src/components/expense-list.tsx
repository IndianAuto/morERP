import { useEffect, useState } from "react"
import { Loader2 } from "lucide-react"

import { listExpenses, type Expense } from "@/api/expenses"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { cn } from "@/lib/utils"

const STATUS_STYLES: Record<Expense["status"], string> = {
  draft: "bg-muted text-muted-foreground",
  pending: "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-400",
  approved: "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-400",
  rejected: "bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-400",
  cancelled: "bg-muted text-muted-foreground",
}

function StatusBadge({ status }: { status: Expense["status"] }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium capitalize",
        STATUS_STYLES[status],
      )}
    >
      {status}
    </span>
  )
}

export function ExpenseList({ refreshKey }: { refreshKey: number }) {
  const [items, setItems] = useState<Expense[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    setLoading(true)
    listExpenses()
      .then((data) => active && setItems(data))
      .catch(() => active && setItems([]))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [refreshKey])

  return (
    <Card className="w-full max-w-2xl">
      <CardHeader>
        <CardTitle>Recent expenses</CardTitle>
        <CardDescription>Everything in your active vertical.</CardDescription>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="flex items-center justify-center py-10 text-muted-foreground">
            <Loader2 className="size-5 animate-spin" />
          </div>
        ) : items.length === 0 ? (
          <p className="py-10 text-center text-sm text-muted-foreground">
            No expenses yet — create one to get started.
          </p>
        ) : (
          <ul className="divide-y">
            {items.map((exp) => (
              <li key={exp.id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="truncate font-medium">{exp.title}</p>
                  <p className="text-xs text-muted-foreground">
                    {exp.document_number || "— draft —"} · {exp.expense_date}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-mono text-sm">
                    ₹{Number(exp.amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                  </span>
                  <StatusBadge status={exp.status} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
