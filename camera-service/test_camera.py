import argparse
import time
from dataclasses import replace

import cv2
import numpy as np

from camera import CameraManager
from config import CameraConfig
from errors import CameraServiceError


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Test the laptop webcam through CameraManager.')
    parser.add_argument('--camera-index', type=int, default=0)
    parser.add_argument('--frames', type=int, default=30)
    parser.add_argument('--width', type=int, default=None)
    parser.add_argument('--height', type=int, default=None)
    parser.add_argument('--fps', type=int, default=None)
    parser.add_argument('--show', action='store_true', help='Show frames in an OpenCV window')
    parser.add_argument('--save', help='Save the first captured frame to this path')
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = CameraConfig.from_env()
    config = replace(
        config,
        camera_index=args.camera_index,
        **{
            key: value
            for key, value in {
                'width': args.width,
                'height': args.height,
                'fps': args.fps,
            }.items()
            if value is not None
        },
    )

    manager = CameraManager(config)
    print(f'Opening camera index {config.camera_index}...')

    try:
        status = manager.start()
        print(f'Camera opened: {status["resolution"]["width"]}x{status["resolution"]["height"]} '
              f'@ {status["fps"]} fps')

        last_id = 0
        started = time.monotonic()
        for index in range(args.frames):
            result = manager.wait_for_jpeg(after_id=last_id, timeout=5.0)
            if result is None:
                raise CameraServiceError('Camera stopped while waiting for a frame')

            frame_id, jpeg = result
            last_id = frame_id
            frame = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                raise CameraServiceError('Could not decode the captured frame')

            if index == 0:
                print(f'Frame shape: {frame.shape[1]}x{frame.shape[0]}x{frame.shape[2]}')
                if args.save:
                    cv2.imwrite(args.save, frame)
                    print(f'Saved first frame to {args.save}')

            if args.show:
                cv2.imshow('Camera Test', frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

        elapsed = time.monotonic() - started
        actual_fps = args.frames / elapsed if elapsed > 0 else 0
        print(f'Captured {args.frames} frames in {elapsed:.2f}s (~{actual_fps:.1f} fps)')
        print(f'Final status: {manager.status()}')
        print('Camera test passed.')

    except CameraServiceError as exc:
        print(f'Camera test failed: {exc}')
        raise SystemExit(1)
    finally:
        try:
            if manager.state in ('starting', 'running'):
                manager.stop()
        except CameraServiceError:
            pass
        cv2.destroyAllWindows()


if __name__ == '__main__':
    main()
