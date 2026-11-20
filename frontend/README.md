# Frontend

React + Vite Live Monitoring dashboard for the Kitchen Safety Monitoring System.

## Run

```bash
npm install
npm run dev
```

The **Start Monitoring** button calls the Python camera service and displays its MJPEG stream in the camera panel. **Stop Monitoring** stops the camera and releases it.

The stream URL changes on every start (for example, `?session=1`, `?session=2`) so the browser opens a fresh MJPEG connection instead of showing a cached/frozen frame after a restart.

Make sure the camera service is running first:

```bash
cd ../camera-service
python main.py
```

## API URL

By default the frontend uses:

```text
http://127.0.0.1:8000
```

Override it by creating `frontend/.env.local`:

```env
VITE_CAMERA_API_URL=http://127.0.0.1:8000
```

## Build

```bash
npm run build
```

PPE/YOLO detection is not implemented yet; statistics and violations are still sample data.
