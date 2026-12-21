const API = 'http://127.0.0.1:8000/api/v1'
let handlingUnauthorized = false

export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers)
  const token = window.localStorage.getItem('lexora_access_token')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(`${API}${path}`, { ...init, headers })
  if (response.status === 401 && path !== '/auth/login') {
    if (!handlingUnauthorized) {
      handlingUnauthorized = true
      window.localStorage.removeItem('lexora_access_token')
      window.dispatchEvent(new Event('lexora:session-expired'))
      window.setTimeout(() => { handlingUnauthorized = false }, 1000)
    }
  }
  return response
}

export function apiUrl(path: string) { return `${API}${path}` }
