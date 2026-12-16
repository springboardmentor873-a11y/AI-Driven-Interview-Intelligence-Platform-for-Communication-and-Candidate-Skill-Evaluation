import axios from 'axios'

// The session lives in an httpOnly cookie set by the server, so no script on the page can read it.
// Every request carries X-Requested-With: the server refuses cookie-authenticated writes without it,
// which a cross-site form cannot add.
export const CSRF_HEADERS = { 'X-Requested-With': 'SmartHire' }

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '',
  withCredentials: true,
  headers: CSRF_HEADERS,
})

// Clears tokens older builds kept in localStorage.
try { localStorage.removeItem('smarthire_token') } catch { /* storage unavailable */ }

api.interceptors.response.use(
  (r) => r,
  (err) => {
    const url = err.config?.url || ''
    if (err.response?.status === 401 && !url.includes('/auth/login') && !url.endsWith('/auth/me')) {
      if (!location.pathname.startsWith('/login')) location.assign('/login')
    }
    return Promise.reject(err)
  },
)

export function errorText(err, fallback = 'Something went wrong. Try again.') {
  const d = err?.response?.data?.detail
  if (typeof d === 'string') return d
  if (Array.isArray(d)) return d.map((x) => `${x.loc?.slice(-1)[0] ?? ''}: ${x.msg}`).join('; ')
  if (err?.message === 'Network Error') return 'Cannot reach SmartHire. If it runs on this computer, double-click the SmartHire AI icon on your Desktop to start it, then try again.'
  return fallback
}

export async function downloadFile(url, filename) {
  const res = await api.get(url, { responseType: 'blob' })
  const href = URL.createObjectURL(res.data)
  const a = document.createElement('a')
  a.href = href
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(href), 2000)
}
