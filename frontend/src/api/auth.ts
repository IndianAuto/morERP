import api from "@/lib/api"

export type LoginResult = {
  requires_2fa: boolean
  requires_2fa_setup?: boolean
  temp_token?: string
  // present only when 2FA is not required for the user
  access?: string
  refresh?: string
  active_vertical_id?: number | null
}

export type TokenPair = {
  access: string
  refresh: string
  active_vertical_id: number | null
}

export type SetupInfo = { provisioning_uri: string; secret: string }

export async function login(email: string, password: string): Promise<LoginResult> {
  const { data } = await api.post("/auth/login/", { email, password })
  return data
}

export async function verifyOtp(
  temp_token: string,
  otp_code: string,
  vertical_id?: number,
): Promise<TokenPair> {
  const { data } = await api.post("/auth/2fa/verify/", {
    temp_token,
    otp_code,
    vertical_id,
  })
  return data
}

export async function beginSetup(temp_token: string): Promise<SetupInfo> {
  const { data } = await api.post("/auth/2fa/setup/", { temp_token })
  return data
}

export async function confirmSetup(
  temp_token: string,
  otp_code: string,
  vertical_id?: number,
): Promise<TokenPair> {
  const { data } = await api.post("/auth/2fa/setup/confirm/", {
    temp_token,
    otp_code,
    vertical_id,
  })
  return data
}

export async function switchVertical(vertical_id: number): Promise<TokenPair> {
  const { data } = await api.post("/auth/switch-vertical/", { vertical_id })
  return data
}
