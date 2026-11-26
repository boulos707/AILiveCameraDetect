# Kitchen Safety Monitoring

React manager dashboard, Python live-camera detector, and Laravel + PostgreSQL event store.

The Python detector stays a separate service: it streams annotated video and pushes confirmed PPE violations over HTTP. Laravel persists them; the React dashboard reads statistics and history through a token-protected API.

## Project structure

```text
AILiveCameraDetect/
├── frontend/          # React + Vite dashboard
├── camera-service/    # Python + OpenCV webcam service
└── backend/           # Laravel 13 + PostgreSQL API
```

See `frontend/README.md`, `camera-service/README.md`, and `backend/README.md` for details.

## Architecture

```text
webcam → Python camera service → MJPEG stream → React dashboard
                 │
                 ├── POST /api/v1/ingest/violation-events (X-Ingest-Key)
                 └── GET  /api/detection/events (Laravel poll, recovery)

React → Laravel API (Sanctum bearer token) → PostgreSQL
```

Laravel fetches `GET /api/camera/snapshot` when an event has no evidence path and stores the JPEG under `storage/app/evidence`.

## Quick start

### 1. Start PostgreSQL and Laravel

```bash
cd backend
composer install
cp .env.example .env
php artisan key:generate
```

Create the database and set credentials in `backend/.env`:

```bash
psql -U postgres -c "CREATE DATABASE ailive_camera_detect;"
```

```bash
php artisan migrate
php artisan db:seed   # optional: seeded login test@example.com / password
php artisan serve --port=8001
```

Keep this terminal running.

### 2. Start the camera service

In a second terminal:

```bash
cd camera-service
python -m pip install -r requirements.txt
python main.py
```

To enable event forwarding, export the ingest settings before starting it:

```bash
export LARAVEL_INGEST_ENABLED=true
export LARAVEL_INGEST_API_KEY=change-me   # must match backend/.env
export LARAVEL_CAMERA_NAME=kitchen-camera-01
python main.py
```

`camera-service/.env.example` documents all variables. The Python service does not load `.env` by itself; source it first or set variables in your shell.

Live detection reuses the trained checkpoints in `../AIPoweredKitchen/ai-service/weights` by default. Detection defaults are tuned for speed and fewer false alarms: `YOLO_INFER_FPS=3`, `YOLO_PPE_IMAGE_SIZE=320`, `YOLO_ABSENCE_CONFIDENCE=0.4`, with head/face/hand region filtering. Set `YOLO_WEIGHTS_DIR` if that folder is elsewhere, or pass `--no-detection` to stream raw video only.

### 3. Start the frontend

In a third terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL and sign in with a Laravel user in the sidebar (**Connect to backend**). After signing in, the dashboard statistics and violation list come from PostgreSQL. Click **Start Monitoring** to show the live webcam feed; confirmed PPE events are pushed to Laravel automatically.

If you start the Python service with `--preview`, the camera is already running; the UI will still show the live stream.

### Optional: polling recovery

Start Laravel's scheduler so events missed while the API was offline are caught up:

```bash
cd backend
php artisan schedule:work
```

You can also run `php artisan camera:sync-events` manually.

## Default URLs

| Service | URL |
| --- | --- |
| React (Vite) | `http://127.0.0.1:5173` |
| Python camera API | `http://127.0.0.1:8000` |
| Laravel API | `http://127.0.0.1:8001` |

Override the frontend URLs with `frontend/.env.local` (see `frontend/.env.example`).

## Tests

```bash
cd backend && php artisan test --compact
cd camera-service && python -m unittest test_ingest -v
cd frontend && npm run build
```

## Using MINGW64 / Git Bash

If `python -m pip` fails with `No module named pip`, use Windows Python explicitly:

```bash
alias py311='/c/Users/boulo/AppData/Local/Programs/Python/Python311/python.exe'

py311 -m pip install -r requirements.txt
py311 main.py
```

The `/c/...` prefix is required because Git Bash maps Windows `C:\` to `/c/`.
