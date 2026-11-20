from fastapi.responses import StreamingResponse

from camera import CameraManager

BOUNDARY = 'frame'


def _mjpeg_packets(manager: CameraManager, session_id: int):
    last_id = 0

    while True:
        result = manager.wait_for_jpeg(
            after_id=last_id,
            session_id=session_id,
        )
        if result is None:
            break

        frame_id, jpeg = result
        last_id = frame_id
        yield (
            f'--{BOUNDARY}\r\n'
            'Content-Type: image/jpeg\r\n'
            f'Content-Length: {len(jpeg)}\r\n'
            '\r\n'
        ).encode('ascii') + jpeg + b'\r\n'


def mjpeg_response(manager: CameraManager, session_id: int) -> StreamingResponse:
    return StreamingResponse(
        _mjpeg_packets(manager, session_id),
        media_type=f'multipart/x-mixed-replace; boundary={BOUNDARY}',
        headers={
            'Cache-Control': 'no-cache, no-store, must-revalidate',
            'Pragma': 'no-cache',
            'X-Accel-Buffering': 'no',
        },
    )
