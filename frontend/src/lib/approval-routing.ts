export type ApprovalStage = {
  label: string
  detail: string
}

export type ApprovalPolicy = {
  code: string
  label: string
  manager: string
  lowLimit: number
  standardLimit: number
  max: number
}

export type PolicyEdge = {
  threshold: number
  gap: number
  proximity: number
}

const policies: Record<string, ApprovalPolicy> = {
  CON: { code: "CON", label: "Construction", manager: "Project Manager", lowLimit: 25_000, standardLimit: 500_000, max: 1_000_000 },
  RTY: { code: "RTY", label: "Realty", manager: "Property Manager", lowLimit: 50_000, standardLimit: 250_000, max: 600_000 },
}

export function approvalPolicy(code?: string | null) {
  return policies[code || ""] || policies.CON
}

export function approvalRoute(amount: number, code?: string | null): ApprovalStage[] {
  const policy = approvalPolicy(code)
  const stages: ApprovalStage[] = [
    { label: policy.manager, detail: "Operational review" },
  ]
  if (amount >= policy.lowLimit) stages.push({ label: "Finance Approver", detail: "Budget and policy" })
  if (amount >= policy.standardLimit) stages.push({ label: "CFO", detail: "Executive approval" })
  return stages
}

export function policyEdge(amount: number, code?: string | null, window = 0.05): PolicyEdge | null {
  const policy = approvalPolicy(code)
  const thresholds = [policy.lowLimit, policy.standardLimit]
  const threshold = thresholds.find((value) => amount < value && amount >= value * (1 - window))
  if (!threshold) return null
  return {
    threshold,
    gap: threshold - amount,
    proximity: amount / threshold,
  }
}
