from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse

from camera import CameraManager
from config import Settings
from errors import (
    CameraAlreadyRunningError,
    CameraNotRunningError,
    CameraReadError,
    CameraServiceError,
    CameraUnavailableError,
)
from stream import mjpeg_response

ERROR_STATUS_CODES = {
    CameraAlreadyRunningError: 409,
    CameraNotRunningError: 409,
    CameraUnavailableError: 503,
    CameraReadError: 500,
}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    camera = CameraManager(settings.camera)

    app = FastAPI(
        title='Kitchen Safety Camera Service',
        description='OpenCV webcam capture and MJPEG streaming API. UI preview only; no AI detection.',
        version='0.1.0',
    )
    app.state.settings = settings
    app.state.camera = camera

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )

    @app.exception_handler(CameraServiceError)
    async def camera_error_handler(_: Request, exc: CameraServiceError) -> JSONResponse:
        status_code = ERROR_STATUS_CODES.get(type(exc), 500)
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
        }

    @app.get('/health')
    def health() -> dict:
        return {'status': 'ok', 'camera': camera.state}

    @app.get('/api/camera/status')
    def camera_status() -> dict:
        return camera.status()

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


app = create_app()
