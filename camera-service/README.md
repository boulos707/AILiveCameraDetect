# Camera Service

Local OpenCV webcam service with a FastAPI MJPEG stream for the React dashboard.

> Raw camera streaming only. No YOLO or AI detection yet.

## Files

```text
camera-service/
├── main.py           # CLI entry point
├── app.py            # FastAPI routes and error handling
├── camera.py         # Threaded OpenCV camera manager
├── stream.py         # MJPEG generator
├── config.py         # Configuration
├── errors.py         # Camera exceptions
├── test_camera.py    # Webcam smoke test
└── requirements.txt
```

## Install

```bash
python -m pip install -r requirements.txt
```

### MINGW64 / Git Bash note

If `python -m pip` fails with `No module named pip`, use the Windows Python explicitly:

```bash
alias py311='/c/Users/boulo/AppData/Local/Programs/Python/Python311/python.exe'
py311 -m pip install -r requirements.txt
```

## Run

Start the API without opening the camera automatically. The React **Start Monitoring** button will open it:

```bash
python main.py
```

Start the API with a local OpenCV preview window and open camera index `0` immediately:

```bash
python main.py --preview
```

Press `q` in the preview window to stop the camera and shut down the service cleanly. Pressing `Ctrl+C` in the terminal does the same.

Useful overrides:

```bash
python main.py --camera-index 0 --width 640 --height 480 --fps 30
python main.py --host 127.0.0.1 --port 8000
```

## API

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Service and camera state |
| `GET` | `/api/camera/status` | Detailed camera status |
| `POST` | `/api/camera/start` | Open camera and start capture |
| `POST` | `/api/camera/stop` | Stop capture and release camera |
| `GET` | `/api/camera/snapshot` | Latest JPEG frame |
| `GET` | `/api/camera/stream` | MJPEG stream |
| `GET` | `/docs` | Swagger UI |

Errors are returned as JSON:

- `409` — camera already running / camera not running
- `503` — camera unavailable or start timeout
- `500` — frame read or JPEG encoding failure

## React usage

After calling the start endpoint:

```jsx
<img src="http://127.0.0.1:8000/api/camera/stream" alt="Live camera feed" />
```

```js
const API = 'http://127.0.0.1:8000'

await fetch(`${API}/api/camera/start`, { method: 'POST' })
await fetch(`${API}/api/camera/stop`, { method: 'POST' })
```

CORS is enabled for common localhost React ports. Override with `CAMERA_CORS_ORIGINS` if needed.

### Fresh stream on every restart

Each successful `POST /api/camera/start` creates a new internal session. The MJPEG generator is tied to that session, so an old stream closes when the camera stops instead of continuing to paint the last frame. The React app also changes the image URL on each start:

```jsx
<img src={`${API}/api/camera/stream?session=${streamKey}`} alt="Live camera feed" />
```

The `session` query value is only a browser cache-buster; the backend uses its own session token to close stale streams.

## Test camera

```bash
python test_camera.py --frames 30
```

Add `--show` for an OpenCV window or `--save frame.jpg` to save the first frame.

## Troubleshooting

### `GET /v1/models 404 Not Found`

This is harmless. The OpenCode CLI probes local ports with `GET /health` followed by `GET /v1/models`. This service is not an OpenAI-compatible API, so `/v1/models` correctly returns `404`. Ignore those log lines.

### Camera closes automatically

Pressing `q` in the preview window, pressing `Ctrl+C`, or stopping the service intentionally stops the camera and releases webcam index `0`. This prevents the camera from staying locked after the app exits.

### Frozen image after Stop then Start

This was a stale MJPEG frame in the browser plus an old stream connection that could outlive a camera session. The frontend now changes the stream URL on every start, and the backend closes streams whose session has ended.

The full flow was verified: start → stream → stop → start → stream, with frame counts reset to `1` on each start and no stream continuing after stop.

Verified on this machine:

- Camera index `0`: `640x480` at `30 fps`
- 30 frames captured in ~0.94 s
- MJPEG endpoint delivered ~90 frames in 3 s
- Invalid camera index returned a `503` JSON error
