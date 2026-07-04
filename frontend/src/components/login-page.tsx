import { useState } from "react"
import type { AxiosError } from "axios"
import { KeyRound, Loader2, ShieldCheck } from "lucide-react"
import { toast } from "sonner"

import { beginSetup, confirmSetup, login, verifyOtp, type SetupInfo } from "@/api/auth"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useAuth } from "@/context/auth-context"

type Step = "credentials" | "otp" | "setup"

function errorMessage(e: unknown, fallback: string) {
  const ax = e as AxiosError<{ detail?: string }>
  return ax?.response?.data?.detail ?? fallback
}

export function LoginPage() {
  const { signIn } = useAuth()
  const [step, setStep] = useState<Step>("credentials")
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [otp, setOtp] = useState("")
  const [tempToken, setTempToken] = useState("")
  const [setupInfo, setSetupInfo] = useState<SetupInfo | null>(null)
  const [loading, setLoading] = useState(false)

  async function handleCredentials(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    try {
      const data = await login(email, password)
      if (data.access && data.refresh) {
        signIn({
          access: data.access,
          refresh: data.refresh,
          active_vertical_id: data.active_vertical_id ?? null,
        })
        return
      }
      setTempToken(data.temp_token!)
      if (data.requires_2fa_setup) {
        setSetupInfo(await beginSetup(data.temp_token!))
        setStep("setup")
      } else {
        setStep("otp")
      }
    } catch (e) {
      toast.error("Sign in failed", { description: errorMessage(e, "Check your credentials.") })
    } finally {
      setLoading(false)
    }
  }

  async function handleVerify(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    try {
      const data =
        step === "setup"
          ? await confirmSetup(tempToken, otp)
          : await verifyOtp(tempToken, otp)
      signIn({
        access: data.access,
        refresh: data.refresh,
        active_vertical_id: data.active_vertical_id ?? null,
      })
    } catch (e) {
      toast.error("Verification failed", {
        description: errorMessage(e, "Invalid or expired code."),
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-svh items-center justify-center bg-muted/30 p-4">
      <Card className="w-full max-w-sm">
        <CardHeader className="space-y-3">
          <div className="flex size-11 items-center justify-center rounded-xl bg-primary text-primary-foreground">
            {step === "credentials" ? (
              <KeyRound className="size-5" />
            ) : (
              <ShieldCheck className="size-5" />
            )}
          </div>
          <div>
            <CardTitle className="text-xl">
              {step === "credentials" && "Sign in to MoR ERP"}
              {step === "otp" && "Two-factor authentication"}
              {step === "setup" && "Set up two-factor auth"}
            </CardTitle>
            <CardDescription>
              {step === "credentials" && "Enter your email and password to continue."}
              {step === "otp" && "Enter the 6-digit code from your authenticator app."}
              {step === "setup" &&
                "Add this account to your authenticator app, then confirm with a code."}
            </CardDescription>
          </div>
        </CardHeader>

        <CardContent>
          {step === "credentials" ? (
            <form onSubmit={handleCredentials} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="username"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="password">Password</Label>
                <Input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>
              <Button type="submit" className="w-full" disabled={loading}>
                {loading && <Loader2 className="size-4 animate-spin" />}
                Continue
              </Button>
            </form>
          ) : (
            <form onSubmit={handleVerify} className="space-y-4">
              {step === "setup" && setupInfo && (
                <div className="space-y-1 rounded-lg border bg-muted/40 p-3 text-sm">
                  <p className="text-muted-foreground">Manual entry key:</p>
                  <code className="break-all font-mono text-xs">{setupInfo.secret}</code>
                </div>
              )}
              <div className="space-y-2">
                <Label htmlFor="otp">Authentication code</Label>
                <Input
                  id="otp"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  placeholder="123456"
                  className="text-center text-lg tracking-[0.5em]"
                  maxLength={8}
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                  required
                  autoFocus
                />
              </div>
              <Button type="submit" className="w-full" disabled={loading}>
                {loading && <Loader2 className="size-4 animate-spin" />}
                {step === "setup" ? "Confirm & sign in" : "Verify"}
              </Button>
              <Button
                type="button"
                variant="ghost"
                className="w-full"
                onClick={() => {
                  setStep("credentials")
                  setOtp("")
                }}
              >
                Back
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
