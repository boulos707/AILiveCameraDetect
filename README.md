# Kitchen Safety Monitoring

React manager dashboard plus a local OpenCV camera service.

> Current phase: UI + live webcam streaming with existing YOLO PPE overlays. Dashboard statistics and violation list are still sample data.

## Project structure

```text
AILiveCameraDetect/
├── frontend/          # React + Vite dashboard
└── camera-service/    # Python + OpenCV webcam service
```

See `frontend/README.md` and `camera-service/README.md` for details.

## Quick start

### 1. Start the camera service

```bash
cd camera-service
python -m pip install -r requirements.txt
python main.py
```

Leave this terminal running.

Live detection reuses the existing trained checkpoints in `../AIPoweredKitchen/ai-service/weights` by default. Detection defaults are tuned for speed and fewer false alarms: `YOLO_INFER_FPS=3`, `YOLO_PPE_IMAGE_SIZE=320`, `YOLO_ABSENCE_CONFIDENCE=0.4`, with head/face/hand region filtering. Set `YOLO_WEIGHTS_DIR` if that folder is elsewhere, or pass `--no-detection` to stream raw video only.

### 2. Start the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL, then click **Start Monitoring**. The webcam feed will appear in the camera panel. **Stop Monitoring** releases the webcam.

If you start the Python service with `--preview`, the camera is already running; the UI will still show the live stream.

### Using MINGW64 / Git Bash

If `python -m pip` fails with `No module named pip`, use Windows Python explicitly:

```bash
alias py311='/c/Users/boulo/AppData/Local/Programs/Python/Python311/python.exe'

py311 -m pip install -r requirements.txt
py311 main.py
```

The `/c/...` prefix is required because Git Bash maps Windows `C:\` to `/c/`.
