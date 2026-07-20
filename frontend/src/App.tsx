import { lazy, Suspense } from "react"
import { Navigate, Route, Routes } from "react-router-dom"

import { AppShell } from "@/components/app-shell"
import { LoginPage } from "@/components/login-page"
import { useAuth } from "@/context/auth-context"
const AdministrationPage = lazy(() => import("@/pages/administration-page").then((module) => ({ default: module.AdministrationPage })))
const AiInboxPage = lazy(() => import("@/pages/ai-inbox-page").then((module) => ({ default: module.AiInboxPage })))
const AskBusinessPage = lazy(() => import("@/pages/ask-business-page").then((module) => ({ default: module.AskBusinessPage })))
const ApprovalsPage = lazy(() => import("@/pages/approvals-page").then((module) => ({ default: module.ApprovalsPage })))
const BillsPage = lazy(() => import("@/pages/bills-page").then((module) => ({ default: module.BillsPage })))
const ExpensesPage = lazy(() => import("@/pages/expenses-page").then((module) => ({ default: module.ExpensesPage })))
const OverviewPage = lazy(() => import("@/pages/overview-page").then((module) => ({ default: module.OverviewPage })))
const ReportsPage = lazy(() => import("@/pages/reports-page").then((module) => ({ default: module.ReportsPage })))

function App() {
  const { isAuthenticated } = useAuth()
  if (!isAuthenticated) return <LoginPage />
  return (
    <Suspense fallback={<PageLoading />}><Routes>
      <Route element={<AppShell />}>
        <Route index element={<AiInboxPage />} />
        <Route path="overview" element={<OverviewPage />} />
        <Route path="ask" element={<AskBusinessPage />} />
        <Route path="expenses" element={<ExpensesPage />} />
        <Route path="bills" element={<BillsPage />} />
        <Route path="approvals" element={<ApprovalsPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="administration" element={<AdministrationPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes></Suspense>
  )
}

export default App

function PageLoading() {
  return <div className="flex min-h-svh items-center justify-center bg-[#f5f7fb]"><div className="size-7 animate-spin rounded-full border-2 border-indigo-200 border-t-indigo-600" /></div>
}
