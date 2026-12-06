import { LARAVEL_API_URL } from '../config'

const TOKEN_KEY = 'ailive.auth-token'

export class ApiError extends Error {
  constructor(message, status, errors = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.errors = errors
  }
}

export function getAuthToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function setAuthToken(token) {
  localStorage.setItem(TOKEN_KEY, token)
}

export function clearAuthToken() {
  localStorage.removeItem(TOKEN_KEY)
}

async function request(path, { auth = true, ...options } = {}) {
  const headers = { Accept: 'application/json', ...options.headers }

  if (options.body) headers['Content-Type'] = 'application/json'
  if (auth) {
    const token = getAuthToken()
    if (token) headers.Authorization = `Bearer ${token}`
  }

  let response
  try {
    response = await fetch(`${LARAVEL_API_URL}${path}`, { ...options, headers })
  } catch {
    throw new ApiError('Laravel API is unreachable. Is the backend running?', 0)
  }

  if (!response.ok) {
    let data = {}
    try {
      data = await response.json()
    } catch {
      // Keep the status-based message when the response is not JSON.
    }

    const firstError = Object.values(data.errors || {})[0]
    const message = firstError?.[0] || data.message || `${response.status} ${response.statusText}`
    throw new ApiError(message, response.status, data.errors || {})
  }

  return response.json()
}

export function login(credentials) {
  return request('/api/v1/auth/login', {
    auth: false,
    method: 'POST',
    body: JSON.stringify(credentials),
  })
}

export function logout() {
  return request('/api/v1/auth/logout', { method: 'POST' })
}

export function getCurrentUser() {
  return request('/api/v1/auth/me')
}

export function getMonitoringStats() {
  return request('/api/v1/monitoring/statistics')
}

export function getViolationHistory(filters = {}) {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) {
      params.set(key, String(value))
    }
  })

  const query = params.toString()
  return request(`/api/v1/violations${query ? `?${query}` : ''}`)
}

export async function getViolationEvidence(id) {
  let response
  try {
    response = await fetch(`${LARAVEL_API_URL}/api/v1/violations/${id}/evidence`, {
      headers: { Authorization: `Bearer ${getAuthToken() || ''}` },
    })
  } catch {
    throw new ApiError('Laravel API is unreachable. Is the backend running?', 0)
  }

  if (!response.ok) {
    let data = {}
    try {
      data = await response.json()
    } catch {
      // Keep the status-based message when the response is not JSON.
    }

    const message = data.message || `${response.status} ${response.statusText}`
    throw new ApiError(message, response.status, data.errors || {})
  }

  return response.blob()
}

export function getReports(page = 1) {
  return request(`/api/v1/reports?page=${page}&per_page=10`)
}

export function generateReport(payload = {}) {
  return request('/api/v1/reports', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function downloadReport(id) {
  let response
  try {
    response = await fetch(`${LARAVEL_API_URL}/api/v1/reports/${id}/download`, {
      headers: { Authorization: `Bearer ${getAuthToken() || ''}` },
    })
  } catch {
    throw new ApiError('Laravel API is unreachable. Is the backend running?', 0)
  }

  if (!response.ok) {
    let data = {}
    try {
      data = await response.json()
    } catch {
      // Keep the status-based message when the response is not JSON.
    }

    const message = data.message || `${response.status} ${response.statusText}`
    throw new ApiError(message, response.status, data.errors || {})
  }

  return response.blob()
}
