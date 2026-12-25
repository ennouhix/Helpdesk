export const API_BASE = '/api/v1'

let accessToken: string | null = localStorage.getItem('access')
let refreshToken: string | null = localStorage.getItem('refresh')

export function setTokens(access?: string | null, refresh?: string | null) {
  accessToken = access ?? null
  refreshToken = refresh ?? null
  if (access) localStorage.setItem('access', access)
  else localStorage.removeItem('access')
  if (refresh) localStorage.setItem('refresh', refresh)
  else localStorage.removeItem('refresh')
}

export function clearTokens() {
  setTokens(null, null)
  localStorage.removeItem('user')
}

export function getAccessToken() {
  return accessToken
}

export class ApiError extends Error {
  status: number
  data: any
  constructor(status: number, data: any) {
    super(extractMessage(data))
    this.status = status
    this.data = data
  }
}

export function extractMessage(data: any): string {
  if (!data) return 'Une erreur est survenue.'
  if (typeof data === 'string') return data
  if (data.detail) return String(data.detail)
  if (data.errors && typeof data.errors === 'object') {
    const first = Object.entries(data.errors)[0]
    if (first) {
      const [field, msgs] = first
      const text = Array.isArray(msgs) ? msgs.join(' ') : String(msgs)
      return field === 'detail' ? text : `${field} : ${text}`
    }
  }
  return 'Requête invalide.'
}

type Params = Record<string, string | number | boolean | null | undefined>

export function buildUrl(path: string, params?: Params) {
  const url = path.startsWith('http') ? path : `${API_BASE}${path}`
  if (!params) return url
  const sp = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') sp.append(k, String(v))
  })
  const qs = sp.toString()
  return qs ? `${url}${url.includes('?') ? '&' : '?'}${qs}` : url
}

type Options = {
  method?: string
  body?: any
  params?: Params
  form?: FormData
  blob?: boolean
}

async function doRefresh(): Promise<boolean> {
  if (!refreshToken) return false
  try {
    const res = await fetch(`${API_BASE}/auth/refresh/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh: refreshToken }),
    })
    if (!res.ok) return false
    const data = await res.json()
    setTokens(data.access, data.refresh)
    return true
  } catch {
    return false
  }
}

export async function api<T = any>(path: string, opts: Options = {}): Promise<T> {
  const { method = 'GET', body, params, form, blob } = opts
  const url = buildUrl(path, params)
  const send = async (): Promise<Response> => {
    const headers: Record<string, string> = {}
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`
    if (form) {
      return fetch(url, { method, headers, body: form })
    }
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    return fetch(url, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined })
  }
  let res = await send()
  if (res.status === 401 && refreshToken && !path.startsWith('/auth/login') && !path.startsWith('/auth/refresh')) {
    const ok = await doRefresh()
    if (ok) res = await send()
  }
  if (res.status === 401 && !path.startsWith('/auth/login')) {
    clearTokens()
    window.dispatchEvent(new Event('auth:logout'))
  }
  if (!res.ok) {
    let data: any = null
    try {
      data = await res.json()
    } catch {
      data = null
    }
    throw new ApiError(res.status, data)
  }
  if (res.status === 204) return undefined as T
  if (blob) return (await res.blob()) as T
  return (await res.json()) as T
}

export async function downloadFile(path: string, params?: Params, filename = 'export') {
  const url = buildUrl(path, params)
  const res = await fetch(url, { headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {} })
  if (!res.ok) {
    let data: any = null
    try { data = await res.json() } catch { /* ignore */ }
    throw new ApiError(res.status, data)
  }
  const blob = await res.blob()
  const disp = res.headers.get('Content-Disposition') || ''
  const match = /filename="?([^"]+)"?/.exec(disp)
  const name = match ? match[1] : filename
  const href = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = href
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(href)
}
