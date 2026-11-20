import os
from dataclasses import dataclass


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class CameraConfig:
    camera_index: int = 0
    width: int = 640
    height: int = 480
    fps: int = 30
    jpeg_quality: int = 82
    start_timeout: float = 10.0
    stop_timeout: float = 5.0
    frame_timeout: float = 5.0
    max_read_failures: int = 5

    def __post_init__(self) -> None:
        if self.camera_index < 0:
            raise ValueError('camera_index must be 0 or greater')
        if self.width < 0 or self.height < 0:
            raise ValueError('width and height cannot be negative')
        if self.fps <= 0:
            raise ValueError('fps must be greater than 0')
        if not 1 <= self.jpeg_quality <= 100:
            raise ValueError('jpeg_quality must be between 1 and 100')
        if self.max_read_failures < 1:
            raise ValueError('max_read_failures must be at least 1')

    @classmethod
    def from_env(cls) -> 'CameraConfig':
        return cls(
            camera_index=_env_int('CAMERA_INDEX', 0),
            width=_env_int('CAMERA_WIDTH', 640),
            height=_env_int('CAMERA_HEIGHT', 480),
            fps=_env_int('CAMERA_FPS', 30),
            jpeg_quality=_env_int('CAMERA_JPEG_QUALITY', 82),
            start_timeout=_env_float('CAMERA_START_TIMEOUT', 10.0),
            stop_timeout=_env_float('CAMERA_STOP_TIMEOUT', 5.0),
            frame_timeout=_env_float('CAMERA_FRAME_TIMEOUT', 5.0),
            max_read_failures=_env_int('CAMERA_MAX_READ_FAILURES', 5),
        )


@dataclass(frozen=True)
class Settings:
    camera: CameraConfig
    host: str = '127.0.0.1'
    port: int = 8000
    cors_origins: tuple[str, ...] = (
        'http://localhost:5173',
        'http://127.0.0.1:5173',
        'http://localhost:3000',
        'http://127.0.0.1:3000',
    )

    @classmethod
    def from_env(cls) -> 'Settings':
        origins = os.getenv('CAMERA_CORS_ORIGINS')
        cors_origins = (
            tuple(origin.strip() for origin in origins.split(',') if origin.strip())
            if origins
            else cls.cors_origins
        )
        return cls(
            camera=CameraConfig.from_env(),
            host=os.getenv('CAMERA_HOST', '127.0.0.1'),
            port=_env_int('CAMERA_PORT', 8000),
            cors_origins=cors_origins,
        )
