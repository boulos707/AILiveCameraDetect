class CameraServiceError(Exception):
    """Base exception for camera service errors."""


class CameraUnavailableError(CameraServiceError):
    """The camera device could not be opened."""


class CameraReadError(CameraServiceError):
    """The camera opened but frames could not be read."""


class CameraAlreadyRunningError(CameraServiceError):
    """A camera session is already active."""


class CameraNotRunningError(CameraServiceError):
    """No camera session is active."""


class DetectionError(CameraServiceError):
    """Base exception for YOLO detection errors."""


class ModelWeightsMissingError(DetectionError):
    """The configured existing YOLO weights are not available."""


class ModelFrameworkUnavailableError(DetectionError):
    """The Ultralytics inference framework is not installed."""


class ModelLoadError(DetectionError):
    """Existing YOLO weights could not be loaded."""
