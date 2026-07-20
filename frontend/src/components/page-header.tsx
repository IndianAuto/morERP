import type { ReactNode } from "react"

export function PageHeader({ eyebrow, title, description, action }: { eyebrow?: string; title: string; description: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div className="max-w-2xl">
        {eyebrow && <p className="mb-2 text-[11px] font-bold uppercase tracking-[0.18em] text-indigo-600">{eyebrow}</p>}
        <h1 className="text-3xl font-semibold tracking-[-0.04em] text-slate-950 sm:text-4xl">{title}</h1>
        <p className="mt-2 max-w-xl text-sm leading-6 text-slate-500">{description}</p>
      </div>
      {action}
    </div>
  )
}
