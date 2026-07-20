const ACCESS_KEY = "mor.access"
const REFRESH_KEY = "mor.refresh"
const VERTICAL_KEY = "mor.activeVerticalId"

export const getAccessToken = () => localStorage.getItem(ACCESS_KEY)
export const getRefreshToken = () => localStorage.getItem(REFRESH_KEY)
export const getActiveVerticalId = () => localStorage.getItem(VERTICAL_KEY)

export const setAccessToken = (t: string) => localStorage.setItem(ACCESS_KEY, t)
export const setRefreshToken = (t: string) => localStorage.setItem(REFRESH_KEY, t)
export const setActiveVerticalId = (id: string | number) =>
  localStorage.setItem(VERTICAL_KEY, String(id))

export type Session = {
  access: string
  refresh: string
  active_vertical_id: number | null
}

export type SessionProfile = {
  email: string
  name: string
  roles: string[]
  permissions: string[]
  active_vertical_id: number | null
  verticals: Array<{ id: number; name: string; code: string; business?: { id: number; name: string; code: string } }>
}

export function getSessionProfile(): SessionProfile {
  const fallback: SessionProfile = {
    email: "",
    name: "",
    roles: [],
    permissions: [],
    active_vertical_id: getActiveVerticalId() ? Number(getActiveVerticalId()) : null,
    verticals: [],
  }
  const token = getAccessToken()
  if (!token) return fallback
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")))
    return {
      email: payload.email ?? "",
      name: payload.name ?? "",
      roles: payload.roles ?? [],
      permissions: payload.permissions ?? [],
      active_vertical_id: payload.active_vertical_id ?? fallback.active_vertical_id,
      verticals: payload.verticals ?? [],
    }
  } catch {
    return fallback
  }
}

export function setSession({ access, refresh, active_vertical_id }: Session) {
  setAccessToken(access)
  setRefreshToken(refresh)
  if (active_vertical_id != null) setActiveVerticalId(active_vertical_id)
}

export function clearAuth() {
  localStorage.removeItem(ACCESS_KEY)
  localStorage.removeItem(REFRESH_KEY)
  localStorage.removeItem(VERTICAL_KEY)
}
