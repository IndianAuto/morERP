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
