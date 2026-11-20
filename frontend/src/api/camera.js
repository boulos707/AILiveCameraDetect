import { CAMERA_API_URL } from '../config'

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
    throw error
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
