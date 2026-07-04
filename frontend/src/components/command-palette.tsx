import { useEffect } from "react"
import {
  Calculator,
  FileText,
  PlusCircle,
  Receipt,
  Search,
  Settings,
  ShieldCheck,
  Users,
} from "lucide-react"
import { toast } from "sonner"

import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
  CommandShortcut,
} from "@/components/ui/command"

type Command = {
  icon: React.ComponentType<{ className?: string }>
  label: string
  shortcut?: string
  run: () => void
}

/**
 * Global command palette (⌘K / Ctrl+K).
 *
 * Options are hardcoded skeletons for now — each `run` just fires a toast so
 * the interaction is visible. Wire these to the router / API in a later pass.
 */
export function CommandPalette({
  open,
  onOpenChange,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        onOpenChange(!open)
      }
    }
    document.addEventListener("keydown", onKeyDown)
    return () => document.removeEventListener("keydown", onKeyDown)
  }, [open, onOpenChange])

  // Close the palette, then run the action on the next tick.
  const act = (fn: () => void) => {
    onOpenChange(false)
    queueMicrotask(fn)
  }

  const navigation: Command[] = [
    { icon: Receipt, label: "Go to Expenses", run: () => toast("Navigate → Expenses") },
    { icon: FileText, label: "Go to Bills", run: () => toast("Navigate → Bills") },
    { icon: Calculator, label: "Search Invoices", run: () => toast("Navigate → Invoices") },
    { icon: ShieldCheck, label: "Go to Approvals", run: () => toast("Navigate → Approvals") },
    { icon: Users, label: "Go to Customers", run: () => toast("Navigate → Customers") },
  ]

  const actions: Command[] = [
    {
      icon: PlusCircle,
      label: "Create Expense",
      shortcut: "E",
      run: () => toast.success("New expense form"),
    },
    {
      icon: PlusCircle,
      label: "Create Bill",
      shortcut: "B",
      run: () => toast.success("New bill form"),
    },
    { icon: Settings, label: "Open Settings", run: () => toast("Settings") },
  ]

  return (
    <CommandDialog open={open} onOpenChange={onOpenChange}>
      <CommandInput placeholder="Type a command or search…" />
      <CommandList>
        <CommandEmpty>No results found.</CommandEmpty>

        <CommandGroup heading="Navigation">
          {navigation.map((cmd) => (
            <CommandItem key={cmd.label} onSelect={() => act(cmd.run)}>
              <cmd.icon className="text-muted-foreground" />
              <span>{cmd.label}</span>
            </CommandItem>
          ))}
        </CommandGroup>

        <CommandSeparator />

        <CommandGroup heading="Actions">
          {actions.map((cmd) => (
            <CommandItem key={cmd.label} onSelect={() => act(cmd.run)}>
              <cmd.icon className="text-muted-foreground" />
              <span>{cmd.label}</span>
              {cmd.shortcut ? <CommandShortcut>⌘{cmd.shortcut}</CommandShortcut> : null}
            </CommandItem>
          ))}
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  )
}

/** Small, clickable hint that mirrors the ⌘K affordance. */
export function CommandPaletteTrigger({ onClick }: { onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="inline-flex h-9 w-full max-w-xs items-center gap-2 rounded-lg border border-input bg-background px-3 text-sm text-muted-foreground shadow-xs transition-colors hover:bg-accent hover:text-accent-foreground sm:w-64"
    >
      <Search className="size-4" />
      <span className="flex-1 text-left">Search…</span>
      <kbd className="pointer-events-none inline-flex h-5 items-center gap-1 rounded border bg-muted px-1.5 font-mono text-[10px] font-medium">
        ⌘K
      </kbd>
    </button>
  )
}
