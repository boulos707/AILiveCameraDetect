export const CAMERA_API_URL =
  import.meta.env.VITE_CAMERA_API_URL || 'http://127.0.0.1:8000'

export const CAMERA_STREAM_URL = `${CAMERA_API_URL}/api/camera/stream`
