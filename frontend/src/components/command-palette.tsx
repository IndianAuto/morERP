import { useEffect } from "react"
import { BarChart3, Bot, FileCheck2, Gauge, Inbox, ReceiptText, Search, ShieldCheck } from "lucide-react"
import { useNavigate } from "react-router-dom"

import { CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator, CommandShortcut } from "@/components/ui/command"

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const navigate = useNavigate()
  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() === "k" && (event.metaKey || event.ctrlKey)) {
        event.preventDefault()
        onOpenChange(!open)
      }
    }
    document.addEventListener("keydown", handler)
    return () => document.removeEventListener("keydown", handler)
  }, [open, onOpenChange])

  const go = (path: string) => {
    onOpenChange(false)
    navigate(path)
  }

  return (
    <CommandDialog open={open} onOpenChange={onOpenChange}>
      <CommandInput placeholder="Search pages and actions…" />
      <CommandList>
        <CommandEmpty>No matching destination.</CommandEmpty>
        <CommandGroup heading="Workspace">
          <CommandItem onSelect={() => go("/")}><Inbox />AI Inbox</CommandItem>
          <CommandItem onSelect={() => go("/ask")}><Bot />Ask your business</CommandItem>
          <CommandItem onSelect={() => go("/overview")}><Gauge />Overview</CommandItem>
          <CommandItem onSelect={() => go("/expenses")}><ReceiptText />Expenses<CommandShortcut>E</CommandShortcut></CommandItem>
          <CommandItem onSelect={() => go("/bills")}><FileCheck2 />Bills<CommandShortcut>B</CommandShortcut></CommandItem>
          <CommandItem onSelect={() => go("/approvals")}><ShieldCheck />Approval centre<CommandShortcut>A</CommandShortcut></CommandItem>
        </CommandGroup>
        <CommandSeparator />
        <CommandGroup heading="Insights">
          <CommandItem onSelect={() => go("/reports")}><BarChart3 />Reports</CommandItem>
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  )
}

export function CommandPaletteTrigger({ onClick, compact = false }: { onClick: () => void; compact?: boolean }) {
  return (
    <button type="button" onClick={onClick} className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-sm text-slate-500 shadow-sm transition hover:border-slate-300 hover:text-slate-800">
      <Search className="size-4" />
      {!compact && <span className="hidden sm:inline">Search workspace</span>}
      <kbd className="ml-2 hidden rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-400 lg:inline">⌘K</kbd>
    </button>
  )
}
