# Camera Service

Local OpenCV webcam service with a FastAPI MJPEG stream and live YOLO PPE overlays for the React dashboard.

> Detection reuses the existing trained checkpoints from the sibling `AIPoweredKitchen` project. No model is trained or replaced here.

## Files

```text
camera-service/
├── main.py           # CLI entry point
├── app.py            # FastAPI routes and error handling
├── camera.py         # Threaded OpenCV capture + async detection
├── detector.py       # Existing YOLO ensemble, class mapping, drawing
├── tracker.py        # ByteTrack worker IDs, PPE ownership, violation events
├── stream.py         # MJPEG generator
├── config.py         # Camera, detection, tracking, and ingest configuration
├── ingest.py         # Background publisher to the Laravel API
├── errors.py         # Camera and detection exceptions
├── test_camera.py    # Webcam smoke test
├── test_tracker.py   # ByteTrack and violation-event unit tests
├── test_ingest.py    # Publisher unit tests
└── requirements.txt
```

## Existing models used

No single checkpoint covers all four required classes, so this service combines the same four purpose-trained weights files already used by `AIPoweredKitchen`:

| Weights file | Contributes |
| --- | --- |
| `person-yolo11n.pt` | `person` |
| `hairnet-gloves-v6.pt` | `gloves`, `hairnets`, `Bare Hand`, `Bare Hair` |
| `kitchen-safety.pt` | `masks`, `no-mask` |
| `ppe-detection-yolov8m.pt` | `gloves`, `masks`, `NO-Gloves`, `NO-Mask` |

The default weights directory is:

```text
../AIPoweredKitchen/ai-service/weights
```

Class names from each checkpoint are mapped to the dashboard classes `person`, `gloves`, `masks`, and `hairnets`. Absence classes are drawn as red violation boxes, for example `NO-Gloves`, `NO-Mask`, and `NO-Hairnet`.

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
python main.py --weights-dir "/d/AUST/uni fourth year/Proposal-Senior-Project/AIPoweredKitchen/ai-service/weights"
python main.py --confidence 0.5 --absence-confidence 0.4 --infer-fps 3
python main.py --ppe-image-size 320
python main.py --no-detection
```

### Camera source (laptop webcam or IP camera / RTSP)

The service supports both local webcams and network camera streams (RTSP/HTTP/file path) through `CAMERA_SOURCE`.

Local webcam (default):

```bash
export CAMERA_SOURCE=0
python main.py
```

IP camera / RTSP:

```bash
export CAMERA_SOURCE='rtsp://user:password@192.168.1.50:554/stream1'
python main.py
```

Notes:
- `CAMERA_SOURCE` takes precedence; `CAMERA_INDEX` still works for local webcams.
- RTSP uses OpenCV/FFmpeg; ensure the URL is reachable from the machine running the service.
- For unstable streams tune: `CAMERA_MAX_READ_FAILURES`, `CAMERA_RECONNECT_ATTEMPTS`, `CAMERA_RECONNECT_DELAY`.
- Detection, ByteTrack IDs/events, MJPEG streaming, and Laravel ingest behave the same for webcam and RTSP sources.

`--no-detection` streams the raw camera feed without YOLO overlays. `--no-parallel-inference` and `--no-spatial-filter` are available for debugging. `--no-tracking` disables worker IDs and events; `--confirm-frames N` and `--event-cooldown SECONDS` tune confirmation.

## Configuration

Environment variables are read at startup:

| Variable | Default | Description |
| --- | --- | --- |
| `YOLO_ENABLED` | `true` | Enable or disable YOLO overlays |
| `YOLO_WEIGHTS_DIR` | sibling `AIPoweredKitchen/ai-service/weights` | Directory containing the four existing `.pt` files |
| `YOLO_CONFIDENCE` | `0.5` | Minimum confidence for normal detections |
| `YOLO_ABSENCE_CONFIDENCE` | `0.4` | Minimum confidence for `NO-*` violation boxes |
| `YOLO_IOU` | `0.45` | Non-max suppression threshold |
| `YOLO_IMAGE_SIZE` | `640` | Image size for the cheap person/mask models |
| `YOLO_PPE_IMAGE_SIZE` | `320` | Image size for the slow hairnet/gloves model only; the construction PPE model stays at full resolution so `NO-Mask` is not lost |
| `YOLO_DEVICE` | `cpu` | Ultralytics device |
| `YOLO_INFER_FPS` | `3.0` | Detection update rate; capture/stream remain at camera FPS |
| `YOLO_PARALLEL_INFERENCE` | `true` | Run the four checkpoints concurrently |
| `YOLO_SPATIAL_FILTER` | `true` | Match PPE boxes to person head/face/hand regions |
| `TRACKING_ENABLED` | `true` | Enable ByteTrack IDs and violation events |
| `TRACK_TRACK_THRESH` | `0.25` | High-confidence threshold for person tracks |
| `TRACK_LOW_THRESH` | `0.10` | Low-confidence threshold for the second association stage |
| `TRACK_NEW_THRESH` | `0.25` | Minimum score to start a new worker track |
| `TRACK_MATCH_THRESH` | `0.80` | IoU-cost threshold for track/detection matching |
| `TRACK_BUFFER` | `15` | Inference frames a lost track is kept before removal |
| `TRACK_MIN_HITS` | `2` | Hits before a temporary worker ID is exposed |
| `TRACK_CONFIRM_FRAMES` | `2` | Consecutive frames required to emit an event |
| `TRACK_CLEAR_FRAMES` | `2` | Missing frames required to end a violation episode |
| `TRACK_REEMIT_COOLDOWN` | `30.0` | Minimum seconds between repeated events of the same type per worker |
| `TRACK_MAX_EVENTS` | `200` | Number of recent events kept in memory |
| `TRACK_FUSE_SCORE` | `true` | Fuse detection confidence into association cost |
| `LARAVEL_INGEST_ENABLED` | `false` | Forward confirmed events to Laravel |
| `LARAVEL_INGEST_URL` | `http://127.0.0.1:8001/api/v1/ingest/violation-events` | Laravel ingest endpoint |
| `LARAVEL_INGEST_API_KEY` | empty | Must match Laravel's `INGEST_API_KEY`; publisher will not start when empty |
| `LARAVEL_INGEST_TIMEOUT` | `5.0` | HTTP timeout in seconds |
| `LARAVEL_INGEST_INTERVAL` | `2.0` | Seconds between publish attempts |
| `LARAVEL_INGEST_BATCH_SIZE` | `50` | Maximum events per request |
| `LARAVEL_CAMERA_NAME` | `kitchen-camera-01` | Session name reported to Laravel |
| `LARAVEL_CAMERA_LOCATION` | `Main kitchen` | Session location reported to Laravel |

Camera settings such as `CAMERA_INDEX`, `CAMERA_WIDTH`, `CAMERA_HEIGHT`, `CAMERA_FPS`, and `CAMERA_CORS_ORIGINS` still work as before.

The service reads environment variables with `os.getenv`; it does not auto-load a `.env` file. Use `camera-service/.env.example` as a template and export the values in your shell (for example, `set -a; source .env; set +a` in Git Bash).

YOLO inference runs on its own background thread at `YOLO_INFER_FPS`. The four checkpoints run concurrently. Only the slow hairnet/gloves checkpoint uses `YOLO_PPE_IMAGE_SIZE=320`; the construction PPE checkpoint must stay at `640`, because at `320` it stops producing `NO-Mask` on a live webcam frame. This keeps a full detection pass around `0.6 s` instead of `1.45 s`, without changing any weights file.

Accuracy rules applied after inference:

- Missing-PPE classes use a separate threshold (`0.4`) so weaker real-world `NO-Mask` predictions are not discarded.
- PPE boxes are matched to a detected person; if the person model misses, the full frame is used as a loose fallback.
- `NO-Hairnet` is only accepted in the head region, so it is no longer drawn on the mouth.
- `NO-Mask` is only accepted in the face/mouth region.
- Overlapping duplicate boxes are suppressed, with `NO-Mask` preferred over `NO-Hairnet` when both land on the face.

## Worker tracking (ByteTrack) and violation events

`tracker.py` adds appearance-free ByteTrack tracking on top of the existing ensemble. It uses bounding-box IoU plus a constant-velocity Kalman filter in `(center x, center y, aspect, height)` space and the two-stage ByteTrack association (high-confidence detections first, then low-confidence detections for tracks that are still unmatched). No face embeddings, ReID, or person identification are used. The algorithm lives in `tracker.py` rather than `YOLO.track()` because the four-checkpoint ensemble runs on a sampled detection thread and Ultralytics' internal tracker API changes between 8.4.x releases; only NumPy is required.

- Every person box receives a **temporary** ID (`worker-001`, `worker-002`, ...), assigned from `1` on each camera session. IDs reset on Start/Stop; they are not real identities.
- PPE and `NO-*` boxes are matched to the tracked person whose box contains them, so `gloves`, `masks`, `hairnets`, and violations carry the same temporary worker ID as their owner.
- A new ID is only exposed after `min_hits` (default `2`) inference frames, so a single noisy detection cannot create a worker.
- A missing-PPE signal must be seen in `confirm_frames` (default `2`, about 0.7 s at `YOLO_INFER_FPS=3`) consecutive frames before it becomes an event.
- Once an event is emitted, the same worker/type is not emitted again while it persists, through brief dropouts, or during the cooldown window. It must clear for `clear_frames` frames and then reconfirm before a new event can be issued.

Event shape:

```json
{
  "event_id": 1,
  "worker_id": "worker-001",
  "track_id": 1,
  "violation_type": "NO-Mask",
  "timestamp": "2026-11-25T12:34:56.789+00:00",
  "confidence": 0.87,
  "frames_confirmed": 2,
  "box": {"x1": 120, "y1": 110, "x2": 180, "y2": 170}
}
```

`violation_type` is one of `NO-Gloves`, `NO-Mask`, or `NO-Hairnet`. `confidence` is the strongest detection confidence seen during the confirmation window. Events are also included in `last_detection.events` in `/api/camera/status`, and overlays show the temporary worker ID on each box.

## Forwarding events to Laravel

`ingest.py` runs a daemon thread that watches the in-memory event buffer and POSTs new events to Laravel in batches. It uses only the Python standard library (`urllib`), so detection never depends on Laravel being available.

- Failed batches stay queued and are retried in order with the next interval.
- Events already sent are skipped with a local seen-event set.
- HTTP requests include `X-Ingest-Key` from `LARAVEL_INGEST_API_KEY`.
- Laravel deduplicates by event content, so retries and worker/event IDs that reset on Start/Stop do not create duplicate rows.
- Laravel polls `/api/detection/events` as a catch-up path when the webhook was missed.

Example:

```bash
export LARAVEL_INGEST_ENABLED=true
export LARAVEL_INGEST_API_KEY=change-me
export LARAVEL_CAMERA_NAME=kitchen-camera-01
export LARAVEL_CAMERA_LOCATION="Main kitchen"
python main.py
```

Check `GET /api/ingest/status` for `enabled`, `pending`, `sent`, `failed`, `batches`, `last_error`, and `last_sent_at`.

## API

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Service and camera state |
| `GET` | `/api/camera/status` | Detailed camera status, including detection status |
| `GET` | `/api/detection/status` | Model state, weights path, classes, and detection/tracking settings |
| `GET` | `/api/detection/events` | Recorded structured PPE violation events |
| `POST` | `/api/camera/start` | Open camera and start capture + detection |
| `POST` | `/api/camera/stop` | Stop capture and release camera |
| `GET` | `/api/camera/snapshot` | Latest annotated JPEG frame |
| `GET` | `/api/camera/stream` | Annotated MJPEG stream |
| `GET` | `/api/ingest/status` | Laravel event-publisher counters |
| `GET` | `/docs` | Swagger UI |

Example `/api/detection/status`:

```json
{
  "state": "loaded",
  "enabled": true,
  "model_loaded": true,
  "weights_dir": "D:\\AUST\\uni fourth year\\Proposal-Senior-Project\\AIPoweredKitchen\\ai-service\\weights",
  "weights_available": true,
  "classes": ["person", "gloves", "masks", "hairnets"],
  "missing_ppe_supported": true,
  "confidence": 0.5,
  "absence_confidence": 0.4,
  "iou": 0.45,
  "image_size": 640,
  "ppe_image_size": 320,
  "device": "cpu",
  "infer_fps": 3.0,
  "parallel_inference": true,
  "spatial_filter": true,
  "last_error": null
}
```

`/api/camera/status` also includes `last_detection` with the latest class names, confidences, source classes, and box coordinates. This is useful for checking which boxes are being drawn.

Errors are returned as JSON:

- `409` — camera already running / camera not running
- `503` — camera unavailable, start timeout, missing weights, missing Ultralytics, or model load failure
- `500` — frame read, JPEG encoding, or inference failure

If detection is unavailable, the API still streams raw camera frames and reports the reason in `/api/detection/status` and `/api/camera/status`. It does not crash the camera service.

## React usage

After calling the start endpoint:

```jsx
<img src={`${API}/api/camera/stream?session=${streamKey}`} alt="Live camera feed" />
```

```js
const API = 'http://127.0.0.1:8000'

await fetch(`${API}/api/camera/start`, { method: 'POST' })
await fetch(`${API}/api/camera/stop`, { method: 'POST' })
```

The `session` query value is a browser cache-buster. The backend also uses its own session token, so old streams close when the camera stops.

CORS is enabled for common localhost React ports. Override with `CAMERA_CORS_ORIGINS` if needed.

## Unit tests

```bash
python test_tracker.py -v
python -m unittest test_ingest -v
```

The tracker suite checks Hungarian association, stable temporary IDs, low-confidence recovery, PPE ownership, confirmation, and event de-duplication without a camera or model weights. The ingest suite checks payload shape, batching, retry queueing, and status counters without network access.

## Test camera

```bash
python test_camera.py --frames 30
```

Add `--show` for an OpenCV window or `--save frame.jpg` to save the first frame. This is a raw webcam smoke test; it does not load YOLO.

## Troubleshooting

### `GET /v1/models 404 Not Found`

This is harmless. The OpenCode CLI probes local ports with `GET /health` followed by `GET /v1/models`. This service is not an OpenAI-compatible API, so `/v1/models` correctly returns `404`. Ignore those log lines.

### Camera closes automatically

Pressing `q` in the preview window, pressing `Ctrl+C`, or stopping the service intentionally stops the camera and releases webcam index `0`. This prevents the camera from staying locked after the app exits.

### Frozen image after Stop then Start

This was a stale MJPEG frame in the browser plus an old stream connection that could outlive a camera session. The frontend changes the stream URL on every start, and the backend closes streams whose session has ended.

### Detection status is `missing_weights` or `framework_unavailable`

Install `requirements.txt` and confirm `YOLO_WEIGHTS_DIR` points to the folder containing the four existing `.pt` files. The stream keeps working; only the overlays are unavailable.

### No boxes appear on the live stream

The models need to see a person or at least a face. If the camera is pointed at an empty area, the stream stays smooth but `last_detection` in `/api/camera/status` remains empty. Check `/api/camera/snapshot` to confirm the framing.

Verified on this machine:

- Camera index `0`: `640x480` at `30 fps`
- Full 4-model sample-image pass: `~1.45 s` before tuning → `~0.61 s` with `NO-Mask` preserved
- MJPEG stream with tuned overlays: `84` frames in `3 s`
- After Stop → Start: frame counter reset to `1`; stream delivered `56` frames in `2 s`
- `mask-detection-sample.jpg` now produces `masks` boxes and `NO-Mask` violations
- The false `NO-Hairnet` on a masked face is replaced by `NO-Mask` when both boxes overlap
