# Frontend

React + Vite Live Monitoring dashboard for the Kitchen Safety Monitoring System. It shows the Python MJPEG stream and reads statistics/history from the Laravel API.

## Run

```bash
npm install
npm run dev
```

Make sure both services are running first:

```bash
cd ../backend && php artisan serve --port=8001
cd ../camera-service && python main.py
```

The **Start Monitoring** button calls the Python camera service and displays its MJPEG stream in the camera panel. The stream includes live YOLO boxes, labels, and confidence scores from the existing trained models. **Stop Monitoring** stops the camera and releases it.

The stream URL changes on every start (for example, `?session=1`, `?session=2`) so the browser opens a fresh MJPEG connection instead of showing a cached/frozen frame after a restart.

## API URLs

Create `frontend/.env.local` to override defaults:

```env
VITE_CAMERA_API_URL=http://127.0.0.1:8000
VITE_LARAVEL_API_URL=http://127.0.0.1:8001
```

Defaults are `http://127.0.0.1:8000` for the camera service and `http://127.0.0.1:8001` for Laravel. See `.env.example`.

## Backend connection

Use the **Connect to backend** form in the sidebar to sign in with a Laravel user. The token is stored in `localStorage` under `ailive.auth-token` and sent as a Sanctum bearer token on API requests.

After signing in, the dashboard shows:

- Violation events today and all-time totals
- Distinct temporary worker IDs
- Average detection confidence and last event time
- Latest confirmed events from PostgreSQL
- A filterable violation history with paginated evidence screenshots

Statistics and history refresh every 15 seconds. If the token expires or Laravel is unreachable, the UI shows an error instead of sample data.

Use `backend/README.md` for database setup and seeded credentials.

## Evidence screenshots

When Python does not supply `evidence_path`, Laravel captures `/api/camera/snapshot` and stores the JPEG. The **Evidence** button in violation history fetches it through the authenticated API and opens it in a new tab.

## Build

```bash
npm run build
```

PPE/YOLO detection is drawn directly on the video stream. All dashboard numbers and violation rows come from the Laravel API.
