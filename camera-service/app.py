import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse

from camera import CameraManager
from config import Settings
from detector import PPEDetector
from errors import (
    CameraAlreadyRunningError,
    CameraNotRunningError,
    CameraReadError,
    CameraServiceError,
    CameraUnavailableError,
    DetectionError,
    ModelFrameworkUnavailableError,
    ModelLoadError,
    ModelWeightsMissingError,
)
from ingest import EventPublisher
from stream import mjpeg_response

logger = logging.getLogger(__name__)

ERROR_STATUS_CODES = {
    CameraAlreadyRunningError: 409,
    CameraNotRunningError: 409,
    CameraUnavailableError: 503,
    CameraReadError: 500,
    ModelWeightsMissingError: 503,
    ModelFrameworkUnavailableError: 503,
    ModelLoadError: 503,
    DetectionError: 503,
}


def _status_code_for(error: Exception) -> int:
    for error_type, status_code in ERROR_STATUS_CODES.items():
        if isinstance(error, error_type):
            return status_code
    return 500


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    detector = PPEDetector(settings.detection, settings.tracking)

    try:
        detector.load()
    except DetectionError as exc:
        logger.warning('YOLO detection is unavailable: %s', exc)

    camera = CameraManager(settings.camera, detector)
    publisher = EventPublisher(settings.ingest, detector)
    publisher.start()

    app = FastAPI(
        title='Kitchen Safety Camera Service',
        description='OpenCV webcam capture and live YOLO PPE detection with MJPEG streaming.',
        version='0.2.0',
    )
    app.state.settings = settings
    app.state.detector = detector
    app.state.camera = camera
    app.state.ingest = publisher

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )

    @app.exception_handler(CameraServiceError)
    async def camera_error_handler(_: Request, exc: CameraServiceError) -> JSONResponse:
        status_code = _status_code_for(exc)
        return JSONResponse(
            status_code=status_code,
            content={
                'error': type(exc).__name__,
                'detail': str(exc),
            },
        )

    @app.get('/')
    def root() -> dict:
        return {
            'service': 'Kitchen Safety Camera Service',
            'docs': '/docs',
            'stream': '/api/camera/stream',
            'ingest_status': '/api/ingest/status',
        }

    @app.get('/health')
    def health() -> dict:
        return {'status': 'ok', 'camera': camera.state}

    @app.get('/api/camera/status')
    def camera_status() -> dict:
        return camera.status()

    @app.get('/api/detection/status')
    def detection_status() -> dict:
        return detector.status()

    @app.get('/api/detection/events')
    def detection_events() -> dict:
        events = [event.as_dict() for event in detector.events]
        return {'count': len(events), 'events': events}

    @app.get('/api/ingest/status')
    def ingest_status() -> dict:
        return publisher.status().as_dict()

    @app.post('/api/camera/start')
    def start_camera() -> dict:
        return camera.start()

    @app.post('/api/camera/stop')
    def stop_camera() -> dict:
        return camera.stop()

    @app.get('/api/camera/snapshot')
    def snapshot() -> Response:
        jpeg = camera.latest_jpeg
        if jpeg is None:
            raise CameraNotRunningError('No camera frame is available')
        return Response(content=jpeg, media_type='image/jpeg')

    @app.get('/api/camera/stream')
    def stream() -> StreamingResponse:
        if not camera.is_running:
            raise CameraNotRunningError('Start the camera before opening the stream')
        return mjpeg_response(camera, camera.session_id)

    return app
