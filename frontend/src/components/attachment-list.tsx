import { Eye, FileImage, FileText } from "lucide-react"
import { toast } from "sonner"

import type { DocumentAttachment } from "@/api/bills"
import { Button } from "@/components/ui/button"

export function AttachmentList({
  attachments,
  onOpen,
}: {
  attachments: DocumentAttachment[]
  onOpen: (attachment: DocumentAttachment) => Promise<void>
}) {
  if (!attachments.length) return null

  return <div className="space-y-2">
    <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400">
      Source document{attachments.length === 1 ? "" : "s"}
    </p>
    <div className="space-y-2">
      {attachments.map((attachment) => {
        const isPdf = attachment.content_type === "application/pdf" || attachment.original_name.toLowerCase().endsWith(".pdf")
        return <div key={attachment.id} className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-3 py-2.5">
          <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
            {isPdf ? <FileText className="size-4" /> : <FileImage className="size-4" />}
          </div>
          <p className="min-w-0 flex-1 truncate text-xs font-medium text-slate-700">{attachment.original_name}</p>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="text-indigo-600"
            onClick={() => void onOpen(attachment).catch(() => toast.error("Could not open attachment"))}
          >
            <Eye />View
          </Button>
        </div>
      })}
    </div>
  </div>
}
