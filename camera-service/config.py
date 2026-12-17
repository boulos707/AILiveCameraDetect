import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ('1', 'true', 'yes', 'on')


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


DEFAULT_WEIGHTS_DIR = (
    Path(__file__).resolve().parents[2]
    / 'AIPoweredKitchen'
    / 'ai-service'
    / 'weights'
)


def _env_source(name: str, default: int | str = 0) -> int | str:
    value = os.getenv(name)
    if value is None:
        return default
    value = value.strip()
    if value == '':
        return default
    # Allow local webcam indexes ("0", "1") and network URLs (rtsp://, http://, file path).
    if value.lstrip('-').isdigit():
        return int(value)
    return value


@dataclass(frozen=True)
class CameraConfig:
    camera_index: int = 0
    camera_source: int | str = 0
    width: int = 640
    height: int = 480
    fps: int = 30
    jpeg_quality: int = 82
    start_timeout: float = 10.0
    stop_timeout: float = 5.0
    frame_timeout: float = 5.0
    max_read_failures: int = 5
    reconnect_attempts: int = 5
    reconnect_delay: float = 1.0

    def __post_init__(self) -> None:
        if isinstance(self.camera_source, int) and self.camera_source < 0:
            raise ValueError('camera_source index must be 0 or greater')
        if isinstance(self.camera_source, str) and not self.camera_source.strip():
            raise ValueError('camera_source cannot be empty')
        if self.width < 0 or self.height < 0:
            raise ValueError('width and height cannot be negative')
        if self.fps <= 0:
            raise ValueError('fps must be greater than 0')
        if not 1 <= self.jpeg_quality <= 100:
            raise ValueError('jpeg_quality must be between 1 and 100')
        if self.max_read_failures < 1:
            raise ValueError('max_read_failures must be at least 1')
        if self.reconnect_attempts < 0:
            raise ValueError('reconnect_attempts cannot be negative')
        if self.reconnect_delay < 0:
            raise ValueError('reconnect_delay cannot be negative')

    @classmethod
    def from_env(cls) -> 'CameraConfig':
        source = _env_source('CAMERA_SOURCE', _env_int('CAMERA_INDEX', 0))
        index = source if isinstance(source, int) else 0
        return cls(
            camera_index=index,
            camera_source=source,
            width=_env_int('CAMERA_WIDTH', 640),
            height=_env_int('CAMERA_HEIGHT', 480),
            fps=_env_int('CAMERA_FPS', 30),
            jpeg_quality=_env_int('CAMERA_JPEG_QUALITY', 82),
            start_timeout=_env_float('CAMERA_START_TIMEOUT', 10.0),
            stop_timeout=_env_float('CAMERA_STOP_TIMEOUT', 5.0),
            frame_timeout=_env_float('CAMERA_FRAME_TIMEOUT', 5.0),
            max_read_failures=_env_int('CAMERA_MAX_READ_FAILURES', 5),
            reconnect_attempts=_env_int('CAMERA_RECONNECT_ATTEMPTS', 5),
            reconnect_delay=_env_float('CAMERA_RECONNECT_DELAY', 1.0),
        )


@dataclass(frozen=True)
class DetectionConfig:
    enabled: bool = True
    weights_dir: Path = DEFAULT_WEIGHTS_DIR
    confidence: float = 0.5
    absence_confidence: float = 0.40
    iou: float = 0.45
    image_size: int = 640
    ppe_image_size: int = 320
    device: str = 'cpu'
    infer_fps: float = 3.0
    parallel_inference: bool = True
    spatial_filter: bool = True

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError('confidence must be between 0 and 1')
        if not 0.0 <= self.absence_confidence <= 1.0:
            raise ValueError('absence_confidence must be between 0 and 1')
        if not 0.0 <= self.iou <= 1.0:
            raise ValueError('iou must be between 0 and 1')
        if self.image_size < 64:
            raise ValueError('image_size must be at least 64')
        if self.ppe_image_size < 64:
            raise ValueError('ppe_image_size must be at least 64')
        if self.infer_fps <= 0:
            raise ValueError('infer_fps must be greater than 0')

    @classmethod
    def from_env(cls) -> 'DetectionConfig':
        return cls(
            enabled=_env_bool('YOLO_ENABLED', True),
            weights_dir=Path(
                os.getenv('YOLO_WEIGHTS_DIR', str(DEFAULT_WEIGHTS_DIR))
            ).expanduser(),
            confidence=_env_float('YOLO_CONFIDENCE', 0.5),
            absence_confidence=_env_float('YOLO_ABSENCE_CONFIDENCE', 0.40),
            iou=_env_float('YOLO_IOU', 0.45),
            image_size=_env_int('YOLO_IMAGE_SIZE', 640),
            ppe_image_size=_env_int('YOLO_PPE_IMAGE_SIZE', 320),
            device=os.getenv('YOLO_DEVICE', 'cpu'),
            infer_fps=_env_float('YOLO_INFER_FPS', 3.0),
            parallel_inference=_env_bool('YOLO_PARALLEL_INFERENCE', True),
            spatial_filter=_env_bool('YOLO_SPATIAL_FILTER', True),
        )


@dataclass(frozen=True)
class TrackingConfig:
    """Settings for ByteTrack worker tracking and violation confirmation."""

    enabled: bool = True
    track_thresh: float = 0.25
    low_thresh: float = 0.10
    new_track_thresh: float = 0.25
    match_thresh: float = 0.80
    track_buffer: int = 15
    min_hits: int = 2
    confirm_frames: int = 2
    clear_frames: int = 2
    reemit_cooldown_seconds: float = 30.0
    max_events: int = 200
    fuse_score: bool = True

    def __post_init__(self) -> None:
        thresholds = (
            self.track_thresh,
            self.low_thresh,
            self.new_track_thresh,
            self.match_thresh,
        )
        if any(not 0.0 <= value <= 1.0 for value in thresholds):
            raise ValueError('tracking thresholds must be between 0 and 1')
        if self.low_thresh > self.track_thresh:
            raise ValueError('low_thresh cannot exceed track_thresh')
        if self.track_buffer < 0:
            raise ValueError('track_buffer cannot be negative')
        if self.min_hits < 1:
            raise ValueError('min_hits must be at least 1')
        if self.confirm_frames < 1:
            raise ValueError('confirm_frames must be at least 1')
        if self.clear_frames < 1:
            raise ValueError('clear_frames must be at least 1')
        if self.reemit_cooldown_seconds < 0:
            raise ValueError('reemit_cooldown_seconds cannot be negative')
        if self.max_events < 1:
            raise ValueError('max_events must be at least 1')

    @classmethod
    def from_env(cls) -> 'TrackingConfig':
        return cls(
            enabled=_env_bool('TRACKING_ENABLED', True),
            track_thresh=_env_float('TRACK_TRACK_THRESH', 0.25),
            low_thresh=_env_float('TRACK_LOW_THRESH', 0.10),
            new_track_thresh=_env_float('TRACK_NEW_THRESH', 0.25),
            match_thresh=_env_float('TRACK_MATCH_THRESH', 0.80),
            track_buffer=_env_int('TRACK_BUFFER', 15),
            min_hits=_env_int('TRACK_MIN_HITS', 2),
            confirm_frames=_env_int('TRACK_CONFIRM_FRAMES', 2),
            clear_frames=_env_int('TRACK_CLEAR_FRAMES', 2),
            reemit_cooldown_seconds=_env_float('TRACK_REEMIT_COOLDOWN', 30.0),
            max_events=_env_int('TRACK_MAX_EVENTS', 200),
            fuse_score=_env_bool('TRACK_FUSE_SCORE', True),
        )


@dataclass(frozen=True)
class IngestConfig:
    """HTTP forwarding of confirmed violation events to the Laravel API."""

    enabled: bool = False
    url: str = 'http://127.0.0.1:8001/api/v1/ingest/violation-events'
    api_key: str = ''
    timeout: float = 5.0
    interval: float = 2.0
    batch_size: int = 50
    camera_name: str = 'kitchen-camera-01'
    camera_location: str = 'Main kitchen'

    @property
    def auth_check_url(self) -> str:
        """Laravel endpoint that validates the dashboard's Sanctum token."""
        parsed = urlparse(self.url)
        return f'{parsed.scheme}://{parsed.netloc}/api/v1/auth/me'

    def __post_init__(self) -> None:
        if not self.url.startswith(('http://', 'https://')):
            raise ValueError('ingest url must start with http:// or https://')
        if self.timeout <= 0:
            raise ValueError('ingest timeout must be greater than 0')
        if self.interval <= 0:
            raise ValueError('ingest interval must be greater than 0')
        if self.batch_size < 1:
            raise ValueError('ingest batch_size must be at least 1')
        if not self.camera_name.strip():
            raise ValueError('ingest camera_name cannot be empty')

    @classmethod
    def from_env(cls) -> 'IngestConfig':
        return cls(
            enabled=_env_bool('LARAVEL_INGEST_ENABLED', False),
            url=os.getenv(
                'LARAVEL_INGEST_URL',
                'http://127.0.0.1:8001/api/v1/ingest/violation-events',
            ),
            api_key=os.getenv('LARAVEL_INGEST_API_KEY', ''),
            timeout=_env_float('LARAVEL_INGEST_TIMEOUT', 5.0),
            interval=_env_float('LARAVEL_INGEST_INTERVAL', 2.0),
            batch_size=_env_int('LARAVEL_INGEST_BATCH_SIZE', 50),
            camera_name=os.getenv('LARAVEL_CAMERA_NAME', 'kitchen-camera-01'),
            camera_location=os.getenv('LARAVEL_CAMERA_LOCATION', 'Main kitchen'),
        )


@dataclass(frozen=True)
class Settings:
    camera: CameraConfig
    detection: DetectionConfig
    tracking: TrackingConfig = field(default_factory=TrackingConfig)
    ingest: IngestConfig = field(default_factory=IngestConfig)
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
            detection=DetectionConfig.from_env(),
            tracking=TrackingConfig.from_env(),
            ingest=IngestConfig.from_env(),
            host=os.getenv('CAMERA_HOST', '127.0.0.1'),
            port=_env_int('CAMERA_PORT', 8000),
            cors_origins=cors_origins,
        )
