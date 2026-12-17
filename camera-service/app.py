import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse

from auth import bearer_token, verify_dashboard_token
from camera import CameraManager
from config import Settings
from detector import Detection, PPEDetector, annotate_frame
from errors import (
    AuthenticationError,
    AuthenticationUnavailableError,
    CameraAlreadyRunningError,
    CameraNotRunningError,
    CameraReadError,
    CameraServiceError,
    CameraUnavailableError,
    DetectionError,
    ImageProcessingError,
    InvalidImageError,
    ModelFrameworkUnavailableError,
    ModelLoadError,
    ModelWeightsMissingError,
)
from image import MAX_UPLOAD_BYTES, annotated_image_data_url, decode_uploaded_image
from ingest import EventPublisher
from stream import mjpeg_response

logger = logging.getLogger(__name__)

ERROR_STATUS_CODES = {
    AuthenticationError: 401,
    AuthenticationUnavailableError: 503,
    CameraAlreadyRunningError: 409,
    CameraNotRunningError: 409,
    CameraUnavailableError: 503,
    CameraReadError: 500,
    ModelWeightsMissingError: 503,
    ModelFrameworkUnavailableError: 503,
    ModelLoadError: 503,
    DetectionError: 503,
    InvalidImageError: 400,
    ImageProcessingError: 500,
}


def _status_code_for(error: Exception) -> int:
    for error_type, status_code in ERROR_STATUS_CODES.items():
        if isinstance(error, error_type):
            return status_code
    return 500


def _detection_items(items: tuple[Detection, ...]) -> list[dict]:
    return [
        {
            'label': item.class_name,
            'confidence': item.confidence,
            'source': item.source_class,
            'box': {
                'x1': item.box.x1,
                'y1': item.box.y1,
                'x2': item.box.x2,
                'y2': item.box.y2,
            },
        }
        for item in items
    ]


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
            'image_check': '/api/detection/image',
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

    @app.post('/api/detection/image')
    async def detect_image(request: Request) -> dict:
        token = bearer_token(request.headers.get('Authorization'))
        verify_dashboard_token(
            token,
            settings.ingest.auth_check_url,
            settings.ingest.timeout,
        )

        content_length = request.headers.get('content-length')
        if (
            content_length
            and content_length.isdigit()
            and int(content_length) > MAX_UPLOAD_BYTES
        ):
            raise InvalidImageError('Image is larger than the 10 MB limit.')

        frame = decode_uploaded_image(await request.body())
        if not detector.enabled:
            raise DetectionError(
                'YOLO detection is disabled. Start the camera service with detection enabled.'
            )

        # track=False keeps worker IDs, events, and live statistics untouched.
        result = detector.predict(frame, track=False)
        annotated = annotate_frame(frame, result)
        height, width = frame.shape[:2]

        return {
            'source': 'uploaded_image',
            'image_size': {'width': width, 'height': height},
            'detections': _detection_items(result.detections),
            'violations': _detection_items(result.violations),
            'missing_ppe': sorted({item.class_name for item in result.violations}),
            'missing_ppe_counts': {
                label: sum(1 for item in result.violations if item.class_name == label)
                for label in {item.class_name for item in result.violations}
            },
            'tracked_workers': 0,
            'annotated_image': annotated_image_data_url(annotated),
        }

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
