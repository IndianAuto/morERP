import { useState } from "react"
import { LogOut } from "lucide-react"

import { CommandPalette, CommandPaletteTrigger } from "@/components/command-palette"
import { ExpenseForm } from "@/components/expense-form"
import { ExpenseList } from "@/components/expense-list"
import { LoginPage } from "@/components/login-page"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"

function Dashboard() {
  const { signOut } = useAuth()
  const [paletteOpen, setPaletteOpen] = useState(false)
  const [refreshKey, setRefreshKey] = useState(0)

  return (
    <div className="min-h-svh bg-muted/20">
      <header className="sticky top-0 z-10 border-b bg-background/80 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between gap-4 px-4">
          <div className="flex items-center gap-2 font-semibold">
            <span className="flex size-7 items-center justify-center rounded-md bg-primary text-primary-foreground">
              M
            </span>
            MoR ERP
          </div>
          <div className="flex items-center gap-2">
            <CommandPaletteTrigger onClick={() => setPaletteOpen(true)} />
            <Button variant="ghost" size="icon" onClick={signOut} aria-label="Sign out">
              <LogOut className="size-4" />
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-10">
        <div className="mb-8 space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight">Expenses</h1>
          <p className="text-muted-foreground">
            Press{" "}
            <kbd className="rounded border bg-muted px-1.5 py-0.5 font-mono text-xs">⌘K</kbd>{" "}
            anywhere to open the command palette.
          </p>
        </div>

        <div className="grid gap-8 lg:grid-cols-2">
          <ExpenseForm onChanged={() => setRefreshKey((k) => k + 1)} />
          <ExpenseList refreshKey={refreshKey} />
        </div>
      </main>

      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
    </div>
  )
}

function App() {
  const { isAuthenticated } = useAuth()
  return isAuthenticated ? <Dashboard /> : <LoginPage />
}

export default App
