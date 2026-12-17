import { CAMERA_API_URL } from '../config'
import { getAuthToken } from './laravel'

async function readError(response) {
  let detail = `${response.status} ${response.statusText}`
  let code = ''

  try {
    const data = await response.json()
    detail = data.detail || data.error || detail
    code = data.error || ''
  } catch {
    // Response was not JSON; keep the status-based message.
  }

  const error = new Error(detail)
  error.status = response.status
  error.code = code
  return error
}

async function request(path, options = {}) {
  let response

  try {
    response = await fetch(`${CAMERA_API_URL}${path}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    })
  } catch {
    throw new Error('Camera service is unreachable. Is the Python service running?')
  }

  if (!response.ok) {
    throw await readError(response)
  }

  return response.json()
}

export function startCamera() {
  return request('/api/camera/start', { method: 'POST' })
}

export function stopCamera() {
  return request('/api/camera/stop', { method: 'POST' })
}

export function getCameraStatus() {
  return request('/api/camera/status')
}

export async function checkImage(file) {
  const token = getAuthToken()
  if (!token) {
    const error = new Error('Sign in from the sidebar to check an image.')
    error.status = 401
    throw error
  }

  let response
  try {
    response = await fetch(`${CAMERA_API_URL}/api/detection/image`, {
      method: 'POST',
      headers: {
        'Content-Type': file.type === 'image/png' ? 'image/png' : 'image/jpeg',
        Authorization: `Bearer ${token}`,
      },
      body: await file.arrayBuffer(),
    })
  } catch {
    throw new Error('Camera service is unreachable. Is the Python service running?')
  }

  if (!response.ok) {
    throw await readError(response)
  }

  return response.json()
}
