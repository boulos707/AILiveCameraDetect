import argparse
import logging
import threading
import time
from dataclasses import replace
from pathlib import Path

import cv2
import uvicorn

from app import create_app
from config import Settings
from errors import CameraServiceError

logger = logging.getLogger(__name__)
PREVIEW_WINDOW = 'Camera Preview'


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description='OpenCV webcam service with an MJPEG streaming endpoint.',
    )
    parser.add_argument('--host', help='Host to bind (default: 127.0.0.1)')
    parser.add_argument('--port', type=int, help='Port to bind (default: 8000)')
    parser.add_argument('--camera-index', type=int, help='Camera index (default: 0)')
    parser.add_argument('--width', type=int, help='Requested frame width')
    parser.add_argument('--height', type=int, help='Requested frame height')
    parser.add_argument('--fps', type=int, help='Requested frame rate')
    parser.add_argument(
        '--no-detection',
        action='store_true',
        help='Stream the raw camera feed without YOLO detection',
    )
    parser.add_argument('--weights-dir', help='Directory containing the existing YOLO .pt files')
    parser.add_argument('--confidence', type=float, help='Presence confidence threshold')
    parser.add_argument('--absence-confidence', type=float, help='Missing-PPE confidence threshold')
    parser.add_argument('--infer-fps', type=float, help='YOLO inference rate (default: 3)')
    parser.add_argument('--ppe-image-size', type=int, help='Image size for the two slower PPE models')
    parser.add_argument(
        '--no-parallel-inference',
        action='store_true',
        help='Run the four models sequentially instead of in parallel',
    )
    parser.add_argument(
        '--no-spatial-filter',
        action='store_true',
        help='Draw boxes even when they cannot be matched to a person region',
    )
    parser.add_argument(
        '--no-tracking',
        action='store_true',
        help='Disable ByteTrack worker IDs and violation events',
    )
    parser.add_argument(
        '--confirm-frames',
        type=int,
        help='Consecutive frames a missing-PPE signal must persist before an event',
    )
    parser.add_argument(
        '--event-cooldown',
        type=float,
        help='Minimum seconds between repeated events of the same type per worker',
    )
    parser.add_argument(
        '--preview',
        action='store_true',
        help='Open a local OpenCV window and start the camera automatically',
    )
    parser.add_argument(
        '--auto-start',
        action='store_true',
        help='Start the camera automatically without a local preview window',
    )
    return parser.parse_args()


def build_settings(args: argparse.Namespace) -> Settings:
    settings = Settings.from_env()
    camera_updates = {
        key: value
        for key, value in {
            'camera_index': args.camera_index,
            'camera_source': args.camera_index,
            'width': args.width,
            'height': args.height,
            'fps': args.fps,
        }.items()
        if value is not None
    }

    detection_updates = {}
    if args.no_detection:
        detection_updates['enabled'] = False
    if args.weights_dir:
        detection_updates['weights_dir'] = Path(args.weights_dir).expanduser()
    if args.confidence is not None:
        detection_updates['confidence'] = args.confidence
    if args.absence_confidence is not None:
        detection_updates['absence_confidence'] = args.absence_confidence
    if args.infer_fps is not None:
        detection_updates['infer_fps'] = args.infer_fps
    if args.ppe_image_size is not None:
        detection_updates['ppe_image_size'] = args.ppe_image_size
    if args.no_parallel_inference:
        detection_updates['parallel_inference'] = False
    if args.no_spatial_filter:
        detection_updates['spatial_filter'] = False

    tracking_updates = {}
    if args.no_tracking:
        tracking_updates['enabled'] = False
    if args.confirm_frames is not None:
        tracking_updates['confirm_frames'] = args.confirm_frames
    if args.event_cooldown is not None:
        tracking_updates['reemit_cooldown_seconds'] = args.event_cooldown

    if camera_updates:
        settings = replace(settings, camera=replace(settings.camera, **camera_updates))
    if detection_updates:
        settings = replace(
            settings,
            detection=replace(settings.detection, **detection_updates),
        )
    if tracking_updates:
        settings = replace(
            settings,
            tracking=replace(settings.tracking, **tracking_updates),
        )
    if args.host:
        settings = replace(settings, host=args.host)
    if args.port is not None:
        settings = replace(settings, port=args.port)

    return settings


def stop_camera(camera) -> None:
    try:
        if camera.state in ('starting', 'running'):
            camera.stop()
    except CameraServiceError:
        pass


def preview_loop(camera, server: uvicorn.Server) -> None:
    try:
        cv2.namedWindow(PREVIEW_WINDOW, cv2.WINDOW_NORMAL)

        while not server.should_exit:
            frame = camera.latest_frame
            if frame is not None:
                cv2.imshow(PREVIEW_WINDOW, frame)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

            if cv2.getWindowProperty(PREVIEW_WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break

            time.sleep(0.01)
    except cv2.error as exc:
        logger.warning('Preview window closed: %s', exc)
    finally:
        cv2.destroyAllWindows()
        stop_camera(camera)
        server.should_exit = True


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s %(name)s: %(message)s',
    )
    args = parse_args()
    settings = build_settings(args)
    app = create_app(settings)
    camera = app.state.camera

    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host=settings.host,
            port=settings.port,
            log_level='info',
        )
    )
    server_thread = threading.Thread(
        target=server.run,
        name='camera-api',
        daemon=True,
    )
    server_started = False

    try:
        if args.preview or args.auto_start:
            camera.start()
            logger.info('Camera started on index %s', settings.camera.camera_index)

        server_thread.start()
        server_started = True
        print(f'Camera service running at http://{settings.host}:{settings.port}')

        if args.preview:
            print('Local preview window opened. Press "q" in the window to stop the camera.')
            preview_loop(camera, server)
        else:
            while server_thread.is_alive() and not server.should_exit:
                time.sleep(0.25)

    except KeyboardInterrupt:
        logger.info('Shutting down camera service')
        server.should_exit = True
    except CameraServiceError as exc:
        logger.error('Camera error: %s', exc)
        server.should_exit = True
    finally:
        server.should_exit = True
        if server_started:
            server_thread.join(timeout=5)
        stop_camera(camera)


if __name__ == '__main__':
    main()
