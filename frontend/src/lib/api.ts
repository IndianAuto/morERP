import axios, {
  AxiosError,
  type InternalAxiosRequestConfig,
} from "axios"
import {
  clearAuth,
  getAccessToken,
  getActiveVerticalId,
  getRefreshToken,
  setAccessToken,
  setRefreshToken,
} from "@/lib/auth"

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "/api"
const ACTIVE_VERTICAL_HEADER = "X-Active-Vertical-Id"
const REFRESH_PATH = "/auth/token/refresh/"

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { "Content-Type": "application/json" },
})

// ── Request: attach Bearer token + active vertical header ──────────────────
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = getAccessToken()
  if (token) config.headers.set("Authorization", `Bearer ${token}`)

  const verticalId = getActiveVerticalId()
  if (verticalId) config.headers.set(ACTIVE_VERTICAL_HEADER, verticalId)

  return config
})

// ── Response: on 401, refresh once and replay; queue concurrent 401s ───────
let isRefreshing = false
let waiters: Array<{
  resolve: (token: string) => void
  reject: (err: unknown) => void
}> = []

function flushWaiters(error: unknown, token: string | null) {
  waiters.forEach((w) =>
    error || !token ? w.reject(error) : w.resolve(token),
  )
  waiters = []
}

async function refreshAccessToken(): Promise<string> {
  const refresh = getRefreshToken()
  if (!refresh) throw new Error("No refresh token")

  // Bare axios call so this request skips the interceptors above.
  const { data } = await axios.post(`${API_BASE_URL}${REFRESH_PATH}`, { refresh })
  setAccessToken(data.access)
  if (data.refresh) setRefreshToken(data.refresh) // ROTATE_REFRESH_TOKENS=True
  return data.access
}

function redirectToLogin() {
  // Session is dead; reload to root — the app renders the login screen when
  // no access token is present.
  if (typeof window !== "undefined") {
    window.location.assign("/")
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as
      | (InternalAxiosRequestConfig & { _retry?: boolean })
      | undefined

    if (!original || error.response?.status !== 401 || original._retry) {
      return Promise.reject(error)
    }

    // Auth endpoints (login / 2FA verify / setup) legitimately return 401 for
    // bad credentials or codes — never treat those as an expired session.
    if (original.url?.includes("/auth/")) {
      return Promise.reject(error)
    }

    original._retry = true

    // A refresh is already in flight — wait for it, then replay.
    if (isRefreshing) {
      return new Promise((resolve, reject) => {
        waiters.push({
          resolve: (token) => {
            original.headers.set("Authorization", `Bearer ${token}`)
            resolve(api(original))
          },
          reject,
        })
      })
    }

    isRefreshing = true
    try {
      const token = await refreshAccessToken()
      flushWaiters(null, token)
      original.headers.set("Authorization", `Bearer ${token}`)
      return api(original)
    } catch (refreshError) {
      flushWaiters(refreshError, null)
      clearAuth()
      redirectToLogin()
      return Promise.reject(refreshError)
    } finally {
      isRefreshing = false
    }
  },
)

export default api
