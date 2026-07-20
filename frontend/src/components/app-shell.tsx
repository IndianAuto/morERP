import { useState } from "react"
import { BarChart3, Bot, ChevronDown, FileCheck2, Gauge, Inbox, LogOut, Menu, ReceiptText, Settings, ShieldCheck, Sparkles, X } from "lucide-react"
import { NavLink, Outlet, useLocation } from "react-router-dom"
import { toast } from "sonner"

import { switchVertical } from "@/api/auth"
import { BrandLockup } from "@/components/brand-mark"
import { CommandPalette, CommandPaletteTrigger } from "@/components/command-palette"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/context/auth-context"
import { getSessionProfile } from "@/lib/auth"
import { initials } from "@/lib/format"
import { cn } from "@/lib/utils"

const primary = [
  { label: "AI Inbox", path: "/", icon: Inbox },
  { label: "Ask your business", path: "/ask", icon: Bot },
  { label: "Overview", path: "/overview", icon: Gauge },
  { label: "Expenses", path: "/expenses", icon: ReceiptText },
  { label: "Bills", path: "/bills", icon: FileCheck2 },
  { label: "Approvals", path: "/approvals", icon: ShieldCheck },
]
const secondary = [
  { label: "Reports", path: "/reports", icon: BarChart3 },
  { label: "Administration", path: "/administration", icon: Settings },
]

export function AppShell() {
  const { signOut, signIn } = useAuth()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [paletteOpen, setPaletteOpen] = useState(false)
  const location = useLocation()
  const profile = getSessionProfile()
  const activeVertical = profile.verticals.find((vertical) => vertical.id === profile.active_vertical_id)

  async function changeVertical(id: number) {
    try {
      const session = await switchVertical(id)
      signIn(session)
      toast.success("Workspace switched")
      window.location.assign("/")
    } catch {
      toast.error("Could not switch workspace")
    }
  }

  const nav = (items: typeof primary) => items.map(({ label, path, icon: Icon }) => (
    <NavLink key={path} to={path} end={path === "/"} onClick={() => setMobileOpen(false)} className={({ isActive }) => cn("group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition", isActive ? "bg-white/10 text-white shadow-inner shadow-white/5" : "text-slate-400 hover:bg-white/5 hover:text-slate-100") }>
      {({ isActive }) => <><Icon className={cn("size-[18px]", isActive ? "text-indigo-300" : "text-slate-500 group-hover:text-slate-300")} /><span>{label}</span>{label === "Approvals" && <span className="ml-auto rounded-full bg-amber-400/15 px-2 py-0.5 text-[10px] font-bold text-amber-300">LIVE</span>}</>}
    </NavLink>
  ))

  return (
    <div className="min-h-svh bg-[#f5f7fb] text-slate-950">
      {mobileOpen && <button aria-label="Close navigation" className="fixed inset-0 z-40 bg-slate-950/40 backdrop-blur-sm lg:hidden" onClick={() => setMobileOpen(false)} />}
      <aside className={cn("fixed inset-y-0 left-0 z-50 flex w-[260px] flex-col bg-[#111827] px-3 py-4 transition-transform duration-300 lg:translate-x-0", mobileOpen ? "translate-x-0" : "-translate-x-full")}>
        <div className="flex h-12 items-center gap-3 px-2 text-white">
          <BrandLockup compact />
          <button className="ml-auto text-slate-500 lg:hidden" onClick={() => setMobileOpen(false)}><X className="size-5" /></button>
        </div>

        <div className="mt-5 rounded-2xl border border-white/5 bg-white/[0.035] p-2.5">
          <p className="px-2 pb-2 text-[9px] font-bold uppercase tracking-[0.18em] text-slate-600">Active workspace{activeVertical?.business?.name ? ` · ${activeVertical.business.name}` : ""}</p>
          {profile.verticals.length > 1 ? (
            <div className="relative"><select value={profile.active_vertical_id ?? ""} onChange={(e) => changeVertical(Number(e.target.value))} className="h-10 w-full appearance-none rounded-xl border border-white/5 bg-white/5 px-3 pr-8 text-sm font-medium text-slate-200 outline-none"><option value="">Select vertical</option>{profile.verticals.map((v) => <option key={v.id} value={v.id}>{v.business ? `${v.business.code} / ` : ""}{v.name}</option>)}</select><ChevronDown className="pointer-events-none absolute right-3 top-3 size-4 text-slate-500" /></div>
          ) : (
            <div className="flex items-center gap-2 px-2 py-1"><span className="flex size-8 items-center justify-center rounded-lg bg-emerald-400/10 text-xs font-bold text-emerald-300">{activeVertical?.code ?? "CON"}</span><div><p className="text-sm font-medium text-slate-200">{activeVertical?.name ?? "Construction"}</p><p className="text-[10px] text-emerald-400">Active</p></div></div>
          )}
        </div>

        <nav className="mt-5 space-y-1">{nav(primary)}</nav>
        <div className="my-4 h-px bg-white/5" />
        <p className="mb-2 px-3 text-[9px] font-bold uppercase tracking-[0.18em] text-slate-600">Manage</p>
        <nav className="space-y-1">{nav(secondary)}</nav>

        <div className="mt-auto rounded-2xl border border-indigo-400/10 bg-gradient-to-br from-indigo-500/10 to-violet-500/5 p-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-indigo-200"><Sparkles className="size-4 text-indigo-300" />MOR intelligence</div>
          <p className="mt-1.5 text-[11px] leading-4 text-slate-500">AI-assisted intake, explainable risk and live finance answers are ready to explore.</p>
        </div>
      </aside>

      <div className="lg:pl-[260px]">
        <header className="sticky top-0 z-30 flex h-16 items-center border-b border-slate-200/70 bg-[#f5f7fb]/90 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
          <Button variant="ghost" size="icon" className="mr-2 lg:hidden" onClick={() => setMobileOpen(true)}><Menu /></Button>
          <div className="hidden text-sm text-slate-400 sm:block">Finance workspace <span className="px-1.5 text-slate-300">/</span> <span className="font-medium text-slate-700">{primary.concat(secondary).find((item) => item.path === location.pathname)?.label ?? "Overview"}</span></div>
          <div className="ml-auto flex items-center gap-2 sm:gap-3">
            <CommandPaletteTrigger onClick={() => setPaletteOpen(true)} compact />
            <div className="hidden h-6 w-px bg-slate-200 sm:block" />
            <div className="hidden text-right sm:block"><p className="text-xs font-semibold text-slate-800">{profile.name || profile.email || "Finance team"}</p><p className="text-[10px] text-slate-400">{profile.roles.join(" · ") || "Workspace member"}</p></div>
            <div className="flex size-9 items-center justify-center rounded-xl bg-slate-900 text-xs font-bold text-white shadow-sm">{initials(profile.name || profile.email)}</div>
            <Button variant="ghost" size="icon-sm" onClick={signOut} aria-label="Sign out" className="text-slate-400 hover:text-rose-600"><LogOut /></Button>
          </div>
        </header>
        <main className="mx-auto max-w-[1500px] p-4 sm:p-6 lg:p-8"><Outlet /></main>
      </div>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
    </div>
  )
}
